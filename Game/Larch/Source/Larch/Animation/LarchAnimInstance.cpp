#include "Animation/LarchAnimInstance.h"
#include "Animation/AnimNodeBase.h"
#include "Animation/AnimSequence.h"
#include "AnimationRuntime.h"
#include "BoneContainer.h"
#include "BonePose.h"
#include "Character/LarchCharacter.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Larch.h"
#include "World/LarchAssets.h"

// ------------------------------------------------------------------------------------------------
// Worker thread: from clips and weights to a pose
// ------------------------------------------------------------------------------------------------

void FLarchAnimInstanceProxy::PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds)
{
	FAnimInstanceProxy::PreUpdate(InAnimInstance, DeltaSeconds);
	Frame = CastChecked<ULarchAnimInstance>(InAnimInstance)->GetFrame();
}

void FLarchAnimInstanceProxy::Extract(const FLarchClipShare& Share, FPoseContext& Output)
{
	FAnimationPoseData Data(Output);
	Share.Clip->GetAnimationPose(Data, FAnimExtractContext(static_cast<double>(Share.Time), false, FDeltaTimeRecord(), Share.bLoop));
}

bool FLarchAnimInstanceProxy::Evaluate(FPoseContext& Output)
{
	Output.ResetToRefPose();

	// The walk: every clip is folded into what is there already, by its share of the total so far.
	float Total = 0.f;
	for (const FLarchClipShare& Share : Frame.Base)
	{
		if (!Share.Clip || Share.Weight <= 0.001f)
		{
			continue;
		}
		if (Total <= 0.f)
		{
			Extract(Share, Output);
		}
		else
		{
			FPoseContext Other(Output);
			Extract(Share, Other);
			FAnimationPoseData Into(Output);
			const FAnimationPoseData From(Other);
			FAnimationRuntime::BlendTwoPosesTogetherInPlace(Into, From, Total / (Total + Share.Weight));
		}
		Total += Share.Weight;
	}

	// The acts, one over the other.
	for (const FLarchClipShare& Share : Frame.Acts)
	{
		if (!Share.Clip || Share.Weight <= 0.001f)
		{
			continue;
		}
		FPoseContext Act(Output);
		Extract(Share, Act);
		if (Share.bUpperBody)
		{
			TArray<float> Weights;
			MakeUpperBodyMask(Output.Pose, Share.Weight, Weights);
			FPoseContext Mixed(Output);
			const FAnimationPoseData Below(Output);
			const FAnimationPoseData Above(Act);
			FAnimationPoseData Result(Mixed);
			FAnimationRuntime::BlendTwoPosesTogetherPerBone(Below, Above, Weights, Result);
			Output = Mixed;
		}
		else
		{
			FAnimationPoseData Into(Output);
			const FAnimationPoseData From(Act);
			FAnimationRuntime::BlendTwoPosesTogetherInPlace(Into, From, 1.f - Share.Weight);
		}
	}

	BendSpine(Output.Pose, Frame.AimPitch);
	Output.Pose.NormalizeRotations();
	return true;
}

void FLarchAnimInstanceProxy::MakeUpperBodyMask(const FCompactPose& Pose, float Weight, TArray<float>& OutWeights)
{
	// The lowest spine bone follows the legs for the most part, the next one less, everything above not at all.
	static const FName Spine1(TEXT("spine_01")), Spine2(TEXT("spine_02")), Spine3(TEXT("spine_03"));
	const FBoneContainer& Bones = Pose.GetBoneContainer();
	const FReferenceSkeleton& Skeleton = Bones.GetReferenceSkeleton();
	OutWeights.SetNumZeroed(Pose.GetNumBones());
	for (const FCompactPoseBoneIndex Index : Pose.ForEachBoneIndex())
	{
		const FName Name = Skeleton.GetBoneName(Bones.MakeMeshPoseIndex(Index).GetInt());
		const FCompactPoseBoneIndex Parent = Bones.GetParentBoneIndex(Index);
		OutWeights[Index.GetInt()] = Name == Spine1 ? 0.35f * Weight : Name == Spine2 ? 0.7f * Weight : Name == Spine3 ? Weight : Parent.GetInt() >= 0 ? OutWeights[Parent.GetInt()] : 0.f;
	}
}

void FLarchAnimInstanceProxy::BendSpine(FCompactPose& Pose, float Pitch)
{
	if (FMath::Abs(Pitch) < 0.5f)
	{
		return;
	}
	const FBoneContainer& Bones = Pose.GetBoneContainer();
	for (const TCHAR* Name : { TEXT("spine_01"), TEXT("spine_02"), TEXT("spine_03") })
	{
		const int32 MeshIndex = Bones.GetPoseBoneIndexForBoneName(FName(Name));
		if (MeshIndex == INDEX_NONE)
		{
			continue;
		}
		const FCompactPoseBoneIndex Index = Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(MeshIndex));
		if (Index.GetInt() < 0)
		{
			continue;
		}
		// How the parent stands in the mesh's own space.
		FQuat ParentTurn = FQuat::Identity;
		for (FCompactPoseBoneIndex Up = Bones.GetParentBoneIndex(Index); Up.GetInt() >= 0; Up = Bones.GetParentBoneIndex(Up))
		{
			ParentTurn = Pose[Up].GetRotation() * ParentTurn;
		}
		// The mesh faces +Y with Z up, so looking up is a turn about +X.
		const FQuat Bend(FVector::XAxisVector, FMath::DegreesToRadians(Pitch / 3.f));
		Pose[Index].SetRotation((ParentTurn.Inverse() * Bend * ParentTurn * Pose[Index].GetRotation()).GetNormalized());
	}
}

// ------------------------------------------------------------------------------------------------
// Game thread: which clips, and how much of each
// ------------------------------------------------------------------------------------------------

void ULarchAnimInstance::NativeInitializeAnimation()
{
	Super::NativeInitializeAnimation();
	Playing.Reset();
	Current = ELarchAct::None;
	if (Clips.Num() > 0)
	{
		return;
	}
	static const TCHAR* Names[] = {
		TEXT("Idle"), TEXT("MenuIdle"), TEXT("RunF"), TEXT("RunFR"), TEXT("RunR"), TEXT("RunBR"), TEXT("RunB"), TEXT("RunBL"), TEXT("RunL"), TEXT("RunFL"),
		TEXT("JumpStart"), TEXT("JumpAir"), TEXT("JumpDouble"), TEXT("Land"), TEXT("DashF"), TEXT("DashB"), TEXT("DashL"), TEXT("DashR"),
		TEXT("Flick1"), TEXT("Flick2"), TEXT("Flick3"), TEXT("Throw"), TEXT("CallStart"), TEXT("CallLoop"), TEXT("CallEnd"), TEXT("Go"),
		TEXT("GuardStart"), TEXT("GuardLoop"), TEXT("GuardHit"), TEXT("GuardBreak"), TEXT("Shove"), TEXT("Point"), TEXT("Line"), TEXT("Triangle"),
		TEXT("HitF"), TEXT("HitB"), TEXT("HitL"), TEXT("HitR"), TEXT("HitHeavy"), TEXT("Knockout"), TEXT("Win"), TEXT("Lose") };
	for (const TCHAR* Name : Names)
	{
		if (UAnimSequence* Found = LarchAssets::FighterClip(FString(TEXT("A_Fighter_")) + Name))
		{
			Clips.Add(Name, Found);
		}
	}
	if (Clips.Num() < static_cast<int32>(UE_ARRAY_COUNT(Names)))
	{
		UE_LOG(LogLarch, Warning, TEXT("Fighter: %d of %d animation clips found. Import the art with tools/larch."), Clips.Num(), static_cast<int32>(UE_ARRAY_COUNT(Names)));
	}

	// Something to show in the very first picture, which is made before the first update.
	if (const UAnimSequence* Stand = Clip(TEXT("Idle")))
	{
		FLarchClipShare& Share = Frame.Base.AddDefaulted_GetRef();
		Share.Clip = Stand;
		Share.Weight = 1.f;
		Share.bLoop = true;
	}
}

const UAnimSequence* ULarchAnimInstance::Clip(const TCHAR* Name) const
{
	const TObjectPtr<UAnimSequence>* Found = Clips.Find(Name);
	return Found ? Found->Get() : nullptr;
}

void ULarchAnimInstance::EndCurrent(float BlendOut)
{
	for (FPlaying& One : Playing)
	{
		if (!One.bEnding)
		{
			One.bEnding = true;
			One.BlendOut = BlendOut;
		}
	}
}

void ULarchAnimInstance::Start(const TCHAR* Name, float BlendIn, float BlendOut, bool bMayWalk, const TCHAR* NextLoop, bool bHold)
{
	EndCurrent(FMath::Max(BlendIn, 0.05f));
	FPlaying New;
	New.Clip = Clip(Name);
	New.Next = NextLoop ? Clip(NextLoop) : nullptr;
	New.bNextLoops = NextLoop != nullptr;
	New.BlendIn = BlendIn;
	New.BlendOut = BlendOut;
	New.bMayWalk = bMayWalk;
	New.bHold = bHold;
	if (New.Clip)
	{
		Playing.Add(New);
	}
}

void ULarchAnimInstance::Play(ELarchAct Act, uint8 Variant)
{
	static const TCHAR* Dashes[] = { TEXT("DashF"), TEXT("DashB"), TEXT("DashL"), TEXT("DashR") };
	static const TCHAR* Flinches[] = { TEXT("HitF"), TEXT("HitB"), TEXT("HitL"), TEXT("HitR") };
	static const TCHAR* Flicks[] = { TEXT("Flick1"), TEXT("Flick2"), TEXT("Flick3") };

	const bool bStillGuarding = Current == ELarchAct::Guard || Current == ELarchAct::GuardHit;
	if (Current == ELarchAct::Knockout && Act != ELarchAct::None && Act != ELarchAct::Win && Act != ELarchAct::Lose)
	{
		return; // whoever lies there stays there until the next round, or the end of the match
	}
	Current = Act;
	switch (Act)
	{
	case ELarchAct::None: EndCurrent(0.14f); break;
	case ELarchAct::Flick: Start(Flicks[Variant % 3], 0.04f, 0.14f, true); break;
	case ELarchAct::Throw: Start(TEXT("Throw"), 0.08f, 0.2f, true); break;
	case ELarchAct::Call: Start(TEXT("CallStart"), 0.06f, 0.2f, false, TEXT("CallLoop")); break;
	case ELarchAct::CallEnd: Start(TEXT("CallEnd"), 0.06f, 0.15f, false); break;
	case ELarchAct::Go: Start(TEXT("Go"), 0.05f, 0.18f, false); break;
	case ELarchAct::Guard: Start(TEXT("GuardStart"), 0.05f, 0.14f, true, TEXT("GuardLoop")); break;
	case ELarchAct::GuardHit: Start(TEXT("GuardHit"), 0.03f, 0.12f, true, bStillGuarding ? TEXT("GuardLoop") : nullptr); break;
	case ELarchAct::GuardBreak: Start(TEXT("GuardBreak"), 0.04f, 0.2f, false); break;
	case ELarchAct::Shove: Start(TEXT("Shove"), 0.05f, 0.18f, true); break;
	case ELarchAct::Dash: Start(Dashes[Variant % 4], 0.04f, 0.16f, false); break;
	case ELarchAct::Point: Start(TEXT("Point"), 0.07f, 0.2f, true); break;
	case ELarchAct::Line: Start(TEXT("Line"), 0.07f, 0.2f, true); break;
	case ELarchAct::Triangle: Start(TEXT("Triangle"), 0.1f, 0.25f, false); break;
	case ELarchAct::HitLight: Start(Flinches[Variant % 4], 0.03f, 0.14f, true); break;
	case ELarchAct::HitHeavy: Start(TEXT("HitHeavy"), 0.03f, 0.2f, false); break;
	case ELarchAct::Knockout: Start(TEXT("Knockout"), 0.06f, 0.2f, false, nullptr, true); break;
	case ELarchAct::JumpDouble: Start(TEXT("JumpDouble"), 0.04f, 0.16f, false); break;
	case ELarchAct::Win: Start(TEXT("Win"), 0.25f, 0.3f, false, nullptr, true); break;
	case ELarchAct::Lose: Start(TEXT("Lose"), 0.25f, 0.3f, false, nullptr, true); break;
	}
}

void ULarchAnimInstance::UpdateWalk(float DeltaSeconds, const ACharacter* Fighter)
{
	const UCharacterMovementComponent* Movement = Fighter->GetCharacterMovement();
	const bool bFalling = Movement && Movement->IsFalling();
	const FVector Local = Fighter->GetActorRotation().UnrotateVector(Fighter->GetVelocity());

	// The walk follows the velocity with a short delay, so that a change of direction is a step and not a switch.
	Walk = FMath::Vector2DInterpTo(Walk, FVector2D(Local.X, Local.Y) / 620.0, DeltaSeconds, 14.f);
	AirWeight = FMath::FInterpConstantTo(AirWeight, bFalling ? 1.f : 0.f, DeltaSeconds, bFalling ? 9.f : 11.f);
	if (bFalling && !bWasFalling && Fighter->GetVelocity().Z > 100.0 && Current == ELarchAct::None)
	{
		Start(TEXT("JumpStart"), 0.04f, 0.12f, false);
	}
	else if (!bFalling && bWasFalling && Current == ELarchAct::None)
	{
		Start(TEXT("Land"), 0.04f, 0.14f, true);
	}
	bWasFalling = bFalling;

	const float Speed = Walk.Size();
	const float RunWeight = FMath::Clamp(Speed / 0.35f, 0.f, 1.f);
	IdleTime += DeltaSeconds;
	AirTime += DeltaSeconds;

	// All running clips have the same length and the same foot down at the start, so one phase drives them all.
	static const TCHAR* Runs[] = { TEXT("RunF"), TEXT("RunFR"), TEXT("RunR"), TEXT("RunBR"), TEXT("RunB"), TEXT("RunBL"), TEXT("RunL"), TEXT("RunFL") };
	const UAnimSequence* RunForward = Clip(TEXT("RunF"));
	const float RunLength = RunForward ? FMath::Max(RunForward->GetPlayLength(), 0.1f) : 0.66f;
	Phase = FMath::Frac(Phase + DeltaSeconds / RunLength * FMath::Clamp(Speed, 0.45f, 1.6f));

	auto AddBase = [this](const UAnimSequence* Sequence, float Time, float Weight)
	{
		if (Sequence && Weight > 0.001f)
		{
			FLarchClipShare& Share = Frame.Base.AddDefaulted_GetRef();
			Share.Clip = Sequence;
			Share.Time = FMath::Fmod(Time, FMath::Max(Sequence->GetPlayLength(), 0.01f));
			Share.Weight = Weight;
			Share.bLoop = true;
		}
	};
	const float Ground = 1.f - AirWeight;
	AddBase(Clip(bRelaxed ? TEXT("MenuIdle") : TEXT("Idle")), IdleTime, FMath::Max(Ground * (1.f - RunWeight), 0.002f));
	if (RunWeight > 0.f)
	{
		// Between the two nearest of eight directions, clockwise from straight ahead.
		const float Turn = FMath::Frac(FMath::Atan2(Walk.Y, Walk.X) / (2.f * PI) + 1.f) * 8.f;
		const int32 First = FMath::FloorToInt32(Turn) % 8;
		const float Between = Turn - FMath::FloorToFloat(Turn);
		AddBase(Clip(Runs[First]), Phase * RunLength, Ground * RunWeight * (1.f - Between));
		AddBase(Clip(Runs[(First + 1) % 8]), Phase * RunLength, Ground * RunWeight * Between);
	}
	AddBase(Clip(TEXT("JumpAir")), AirTime, AirWeight);
}

void ULarchAnimInstance::NativeUpdateAnimation(float DeltaSeconds)
{
	Super::NativeUpdateAnimation(DeltaSeconds);

	if (StopLeft > 0.f)
	{
		StopLeft -= DeltaSeconds;
		return; // the last frame stands
	}
	Frame.Base.Reset();
	Frame.Acts.Reset();
	const ACharacter* Fighter = Cast<ACharacter>(TryGetPawnOwner());
	if (!Fighter)
	{
		const UAnimSequence* Stand = Clip(TEXT("MenuIdle"));
		if (Stand)
		{
			IdleTime += DeltaSeconds;
			FLarchClipShare& Share = Frame.Base.AddDefaulted_GetRef();
			Share.Clip = Stand;
			Share.Time = FMath::Fmod(IdleTime, FMath::Max(Stand->GetPlayLength(), 0.01f));
			Share.Weight = 1.f;
			Share.bLoop = true;
		}
		return;
	}

	UpdateWalk(DeltaSeconds, Fighter);

	const bool bWalking = Walk.SizeSquared() > 0.02 || AirWeight > 0.3f;
	for (int32 Index = 0; Index < Playing.Num();)
	{
		FPlaying& One = Playing[Index];
		One.Time += DeltaSeconds;
		const float Length = One.Clip->GetPlayLength();
		if (One.bLoop)
		{
			One.Time = FMath::Fmod(One.Time, FMath::Max(Length, 0.01f));
		}
		else if (One.Next && One.Time >= Length)
		{
			One.Time -= Length;
			One.Clip = One.Next;
			One.bLoop = One.bNextLoops;
			One.Next = nullptr;
		}
		else if (!One.bHold && One.Time >= Length - One.BlendOut)
		{
			if (!One.bEnding && Index == Playing.Num() - 1)
			{
				Current = ELarchAct::None;
			}
			One.bEnding = true;
		}
		One.Time = FMath::Min(One.Time, One.Clip->GetPlayLength());

		One.Weight += One.bEnding ? -DeltaSeconds / FMath::Max(One.BlendOut, 0.01f) : DeltaSeconds / FMath::Max(One.BlendIn, 0.01f);
		One.Weight = FMath::Clamp(One.Weight, 0.f, 1.f);
		if (One.bEnding && One.Weight <= 0.f)
		{
			Playing.RemoveAt(Index);
			continue;
		}

		FLarchClipShare& Share = Frame.Acts.AddDefaulted_GetRef();
		Share.Clip = One.Clip;
		Share.Time = One.Time;
		Share.Weight = FMath::SmoothStep(0.f, 1.f, One.Weight);
		Share.bLoop = One.bLoop;
		Share.bUpperBody = One.bMayWalk && bWalking;
		++Index;
	}

	// Nobody aims while lying down.
	const bool bAims = Current != ELarchAct::Knockout && Current != ELarchAct::Win && Current != ELarchAct::Lose && !bRelaxed;
	const float Pitch = bAims ? FRotator::NormalizeAxis(Fighter->GetBaseAimRotation().Pitch) : 0.f;
	Frame.AimPitch = FMath::FInterpTo(Frame.AimPitch, FMath::Clamp(Pitch, -50.f, 50.f) * 0.75f, DeltaSeconds, 16.f);
}
