#include "Bot/LarchBotController.h"
#include "Abilities/LarchAbilities.h"
#include "Abilities/LarchAbilitySystemComponent.h"
#include "Abilities/LarchAttributeSet.h"
#include "Larch.h"
#include "Character/LarchCharacter.h"
#include "Combat/LarchCombat.h"
#include "Combat/LarchMoveData.h"
#include "Combat/LarchRules.h"
#include "Combat/LarchZone.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Match/LarchPlayerState.h"
#include "Pieces/LarchPiece.h"
#include "Pieces/LarchPieceSet.h"
#include "LarchGameplayTags.h"

namespace
{
	const FName FlickRow(TEXT("Flick"));
	const FName ThrowRow(TEXT("Throw"));
	const FName DashRow(TEXT("Dash"));
	const FName GoRow(TEXT("Go"));

	/** Turns a level direction by this many degrees, clockwise seen from above. */
	FVector TurnFlat(const FVector& Direction, float Degrees)
	{
		return Direction.RotateAngleAxis(Degrees, FVector::UpVector);
	}

	/** A wait that is not always the same length, so the bot has no rhythm to learn. */
	float Vary(float Seconds)
	{
		return Seconds * FMath::FRandRange(0.6f, 1.4f);
	}
}

ALarchBotController::ALarchBotController()
{
	// The ability system lives on the PlayerState, and bots use the same code path as players.
	bWantsPlayerState = true;
}

void ALarchBotController::SetLevel(ELarchBotLevel NewLevel)
{
	Level = NewLevel;
	Skill = FLarchBotSkill::Load(NewLevel);
	NextDashTime = Now() + Vary(Skill.DashInterval); // the first one was planned before the level was known
	UE_LOG(LogLarch, Log, TEXT("%s: ready. Reaction %.2f s, aim error up to %.1f degrees, turns %.0f degrees/s, likes %.0f m +- %.1f."),
		*Describe(), Skill.ReactionTime, Skill.AimErrorDegrees, Skill.TurnRateDegrees, Skill.PreferredDistance / 100.f, Skill.DistanceSlack / 100.f);
}

void ALarchBotController::OnPossess(APawn* InPawn)
{
	// Super links the character to its ability system (ALarchCharacter::PossessedBy).
	Super::OnPossess(InPawn);

	Self = Cast<ALarchCharacter>(InPawn);
	Abilities = Self.IsValid() ? Self->GetLarchAbilitySystemComponent() : nullptr;
	Tally = FTally();
	ForgetFight();

	if (Self.IsValid())
	{
		WantedView = Self->GetActorRotation();
		SetControlRotation(WantedView);
		LastLocation = Self->GetActorLocation();
		NextSummaryTime = Now() + SummarySeconds;
	}

	const ALarchPlayerState* MyState = GetPlayerState<ALarchPlayerState>();
	if (ULarchAttributeSet* Attributes = MyState ? MyState->GetAttributeSet() : nullptr)
	{
		Attributes->OnOutOfHealth.RemoveAll(this);
		Attributes->OnOutOfHealth.AddUObject(this, &ALarchBotController::OnKnockedOut);
	}
}

void ALarchBotController::OnUnPossess()
{
	ReleaseButtons(true);
	SetTarget(nullptr);

	const ALarchPlayerState* MyState = GetPlayerState<ALarchPlayerState>();
	if (ULarchAttributeSet* Attributes = MyState ? MyState->GetAttributeSet() : nullptr)
	{
		Attributes->OnOutOfHealth.RemoveAll(this);
	}

	Self = nullptr;
	Abilities = nullptr;
	Super::OnUnPossess();
}

// ------------------------------------------------------------------------------------------------
// One thought
// ------------------------------------------------------------------------------------------------

void ALarchBotController::Tick(float DeltaSeconds)
{
	// The controller ticks before its character's movement (AController::AddPawnTickDependency), so
	// what is decided here is walked in the same frame.
	Think(DeltaSeconds);

	// Super calls UpdateControlRotation, which turns the view towards WantedView.
	Super::Tick(DeltaSeconds);
}

void ALarchBotController::Think(float DeltaSeconds)
{
	if (!Self.IsValid() || !Abilities.IsValid())
	{
		return;
	}

	// Distance walked, for the log. A jump of several metres in one tick is the knockout reset.
	const FVector Location = Self->GetActorLocation();
	const double Step = FVector::Dist2D(Location, LastLocation);
	Tally.Walked += Step < 300.0 ? Step : 0.0;
	LastLocation = Location;

	if (SummarySeconds > 0.f && Now() >= NextSummaryTime)
	{
		LogSummary();
		NextSummaryTime = Now() + SummarySeconds;
	}

	ReleaseButtons(false);

	// Stunned: hands off everything, and hold the view where it is. The abilities and the movement
	// component refuse a stunned character anyway; the bot does not even try.
	if (Abilities->HasMatchingGameplayTag(LarchTags::State_Stunned) || Abilities->HasMatchingGameplayTag(LarchTags::State_Frozen) || Abilities->HasMatchingGameplayTag(LarchTags::State_KnockedOut))
	{
		if (!bStunned)
		{
			bStunned = true;
			++Tally.Stuns;
			ReleaseButtons(true);
			bDashNextTick = false;
			ThrowAimUntil = 0.0;
			GuardUntil = 0.0;
			WantedView = GetControlRotation();
		}
		return;
	}
	if (bStunned)
	{
		// Awake again. A person needs a moment to pick up where they were.
		bStunned = false;
		NextShotTime = FMath::Max(NextShotTime, Now() + Skill.ReactionTime * 0.5);
		ProgressSince = Now();
		ProgressFrom = Location;
	}

	if (Now() < ActAgainTime)
	{
		return;
	}

	ChooseTarget();
	if (!Target.IsValid())
	{
		return; // alone in the arena: stand and wait
	}

	UpdateSight();
	Aim(DeltaSeconds);
	Walk();
	if (!Defend())
	{
		DashSometimes();
		Fight();
	}
}

void ALarchBotController::ChooseTarget()
{
	if (Target.IsValid() && Now() < NextTargetTime)
	{
		return;
	}
	NextTargetTime = Now() + 0.5;

	ALarchCharacter* Nearest = nullptr;
	double NearestDistance = TNumericLimits<double>::Max();
	for (TActorIterator<ALarchCharacter> It(GetWorld()); It; ++It)
	{
		if (*It == Self.Get() || !IsValid(*It) || It->GetSide() == Self->GetSide() || It->IsKnockedOut())
		{
			continue;
		}

		// The present target counts as a fifth nearer than it is. Otherwise a bot between two
		// characters would turn from one to the other all the time.
		const double Distance = FVector::Dist(It->GetActorLocation(), Self->GetActorLocation()) * (*It == Target.Get() ? 0.8 : 1.0);
		if (Distance < NearestDistance)
		{
			Nearest = *It;
			NearestDistance = Distance;
		}
	}

	if (Nearest != Target.Get())
	{
		SetTarget(Nearest);
	}
}

void ALarchBotController::SetTarget(ALarchCharacter* NewTarget)
{
	if (UAbilitySystemComponent* OldAbilities = Target.IsValid() ? Target->GetAbilitySystemComponent() : nullptr)
	{
		OldAbilities->GetGameplayAttributeValueChangeDelegate(ULarchAttributeSet::GetHealthAttribute()).Remove(TargetHealthHandle);
	}
	TargetHealthHandle.Reset();

	Target = NewTarget;
	bSeesTarget = false;
	bShotIsClear = false;

	if (UAbilitySystemComponent* NewAbilities = NewTarget ? NewTarget->GetAbilitySystemComponent() : nullptr)
	{
		// Only to count hits for the log.
		TargetHealthHandle = NewAbilities->GetGameplayAttributeValueChangeDelegate(ULarchAttributeSet::GetHealthAttribute())
			.AddUObject(this, &ALarchBotController::OnTargetHealthChanged);
	}
}

void ALarchBotController::ForgetFight()
{
	bSeesTarget = false;
	bShotIsClear = false;
	bDashNextTick = false;
	ThrowAimUntil = 0.0;
	GuardUntil = 0.0;
	SawThrowSince = 0.0;
	InDangerSince = 0.0;
	AnsweredPiece = nullptr;
	DetourSide = 0.f;
	EscapeUntil = 0.0;
	Move = ELarchBotMove::Approach;
	ProgressSince = Now();
	ProgressFrom = Self.IsValid() ? Self->GetActorLocation() : FVector::ZeroVector;
	LastNoShotTime = Now();
	NearWithoutShotSince = Now();
	NextDashTime = Now() + Vary(Skill.DashInterval);
}

void ALarchBotController::OnTargetHealthChanged(const FOnAttributeChangeData& Data)
{
	if (Data.NewValue < Data.OldValue)
	{
		++Tally.TargetHurt;
	}
}

void ALarchBotController::OnKnockedOut(AActor* InstigatorActor)
{
	// The character refills itself and goes back to its start on the next tick
	// (ALarchCharacter::ResetAfterKnockout). Start the fight afresh from there.
	++Tally.KnockedOut;
	ReleaseButtons(true);
	ForgetFight();
	ActAgainTime = Now() + 0.5;
	UE_LOG(LogLarch, Log, TEXT("%s: knocked out, starting again."), *Describe());
}

// ------------------------------------------------------------------------------------------------
// Seeing and aiming
// ------------------------------------------------------------------------------------------------

bool ALarchBotController::IsClear(const FVector& From, const FVector& To, float Radius) const
{
	// The yard only. Lying pieces are "world dynamic", and neither they nor characters hide anything.
	FCollisionObjectQueryParams ObjectTypes;
	ObjectTypes.AddObjectTypesToQuery(ECC_WorldStatic);
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(LarchBotSight), false, Self.Get());

	FHitResult Hit;
	return Radius > 0.f
		? !GetWorld()->SweepSingleByObjectType(Hit, From, To, FQuat::Identity, ObjectTypes, FCollisionShape::MakeSphere(Radius), Params)
		: !GetWorld()->LineTraceSingleByObjectType(Hit, From, To, ObjectTypes, Params);
}

void ALarchBotController::UpdateSight()
{
	const FVector Eye = Self->GetPawnViewLocation();
	const FVector TargetCentre = Target->GetActorLocation();
	const FLarchMoveRow& Flick = ULarchMoveLibrary::Get(this, FlickRow);
	const FVector Muzzle = Self->GetMuzzleLocation(Flick.GetMuzzleOffset());
	const float ShotRadius = Flick.Radius;

	// Two points on the target: the middle, and the head, which shows over a low wall.
	bool bVisibleNow = false;
	bShotIsClear = false;
	for (const float Height : { 0.f, 60.f })
	{
		const FVector Point = TargetCentre + FVector(0.0, 0.0, Height);
		bVisibleNow |= IsClear(Eye, Point, 0.f);

		// The eye is above and beside the point a shot leaves from, so the shot needs its own check.
		if (!bShotIsClear && IsClear(Muzzle, Point, ShotRadius))
		{
			bShotIsClear = true;
			AimHeight = Height;
		}
	}

	if (bVisibleNow)
	{
		if (!bSeesTarget)
		{
			bSeesTarget = true;
			SeenSince = Now();
			UE_LOG(LogLarch, Log, TEXT("%s: sees %s at %.1f m, standing at %s%s."), *Describe(), *GetNameSafe(Target.Get()),
				FVector::Dist(Eye, TargetCentre) / 100.0, *Self->GetActorLocation().ToCompactString(),
				bEverSawTarget ? TEXT("") : *FString::Printf(TEXT(", for the first time, after walking %.0f m"), Tally.Walked / 100.0));
			bEverSawTarget = true;
		}
		LastSeenTime = Now();
	}
	else if (bSeesTarget && Now() - LastSeenTime > SightMemorySeconds)
	{
		bSeesTarget = false;
		UE_LOG(LogLarch, Log, TEXT("%s: lost sight of %s."), *Describe(), *GetNameSafe(Target.Get()));
	}
}

void ALarchBotController::Aim(float DeltaSeconds)
{
	const FVector Eye = Self->GetPawnViewLocation();
	const FVector TargetCentre = Target->GetActorLocation();

	if (!bSeesTarget)
	{
		// Look level, towards where the target must be. No lead and no pitch: it is a guess.
		WantedView = FRotator(0.f, (TargetCentre - Eye).Rotation().Yaw, 0.f);
		return;
	}

	// The shot leaves at the end of its wind-up and is aimed at that moment (OnStartupElapsed in the
	// shot's ability). The bot keeps correcting its view until then, so only the flight needs a lead.
	// A jumping target's rise and fall is left out: where it lands is anybody's guess.
	FVector TargetVelocity = Target->GetVelocity();
	if (Target->GetCharacterMovement()->IsFalling())
	{
		TargetVelocity.Z = 0.0;
	}
	// A dash or a push from a hit is over long before the shot arrives. Leading a target by its dash
	// speed (four times its walk) would aim metres past the place where the dash ends.
	TargetVelocity = TargetVelocity.GetClampedToMaxSize(Target->GetCharacterMovement()->GetMaxSpeed());
	FVector AimPoint;
	float FlightSeconds = 0.f;
	if (Now() < ThrowAimUntil)
	{
		// At the ground where the target will be when the piece comes down.
		FlightSeconds = LarchRules::ThrowSeconds(FVector::Dist(Eye, TargetCentre), ULarchMoveLibrary::Get(this, ThrowRow).Speed);
		AimPoint = TargetCentre + TargetVelocity * FlightSeconds * 0.8 + ThrowOffset - FVector(0.0, 0.0, LarchNumbers::CapsuleHalfHeight);
	}
	else
	{
		const FLarchMoveRow& Flick = ULarchMoveLibrary::Get(this, FlickRow);
		AimPoint = LarchBotRules::SolveAimPoint(Self->GetMuzzleLocation(Flick.GetMuzzleOffset()), TargetCentre + FVector(0.0, 0.0, AimHeight), TargetVelocity, Flick.Speed, 0.f, FlightSeconds);
	}

	// The mistake wanders instead of jumping, so the view drifts around the target like a hand does.
	if (Now() >= NextAimErrorTime)
	{
		NextAimErrorTime = Now() + Vary(0.6f);
		AimErrorGoal = FMath::RandPointInCircle(Skill.AimErrorDegrees);
	}
	AimError = FMath::Vector2DInterpTo(AimError, AimErrorGoal, DeltaSeconds, 6.f);

	WantedView = (AimPoint - Eye).Rotation();
	WantedView.Yaw += AimError.X;
	WantedView.Pitch = FMath::Clamp(WantedView.Pitch + AimError.Y, -80.0, 80.0);
}

void ALarchBotController::UpdateControlRotation(float DeltaTime, bool bUpdatePawn)
{
	// Super is not called. It would overwrite the view with the character's own rotation and set the
	// pitch to zero (AAIController::UpdateControlRotation).
	APawn* MyPawn = GetPawn();
	if (!MyPawn)
	{
		return;
	}

	SetControlRotation(LarchBotRules::TurnTowards(GetControlRotation(), WantedView, Skill.TurnRateDegrees, DeltaTime));

	if (bUpdatePawn)
	{
		// The character takes over the yaw only, as it does for a player (bUseControllerRotationYaw).
		MyPawn->FaceRotation(GetControlRotation(), DeltaTime);
	}
}

// ------------------------------------------------------------------------------------------------
// Walking
// ------------------------------------------------------------------------------------------------

void ALarchBotController::Walk()
{
	const FVector Location = Self->GetActorLocation();
	FVector ToTarget = Target->GetActorLocation() - Location;
	ToTarget.Z = 0.0;
	const float Distance = ToTarget.Size();
	if (!ToTarget.Normalize())
	{
		ToTarget = Self->GetActorForwardVector(); // exactly above or below the target
	}

	const bool bHasShot = bSeesTarget && bShotIsClear;
	if (!bHasShot)
	{
		LastNoShotTime = Now();
	}

	// Without a clear shot the distance does not matter: go and find one. And when the shot opens
	// while it comes round a corner, walk on for a moment. On the very edge of cover the shot opens
	// and closes from one tick to the next, and the bot would turn on the spot each time.
	const bool bOutOfCover = bHasShot && (Move != ELarchBotMove::Approach || Now() - LastNoShotTime >= ClearOfCoverSeconds);
	const ELarchBotMove NewMove = bOutOfCover
		? LarchBotRules::ChooseMove(Distance, Skill.PreferredDistance, Skill.DistanceSlack, Move)
		: ELarchBotMove::Approach;
	if (NewMove != Move)
	{
		Move = NewMove;
		DetourSide = 0.f;
		ProgressSince = Now();
		ProgressFrom = Location;
	}

	if (Now() >= NextStrafeChange)
	{
		NextStrafeChange = Now() + Vary(1.6f);
		StrafeSide = FMath::RandBool() ? 1.f : -1.f;
	}

	FVector Wanted = ToTarget;
	if (Move != ELarchBotMove::Approach)
	{
		// Backing off is back and to the side, a harder target than straight back.
		const float Angle = Move == ELarchBotMove::Strafe ? 90.f : 135.f;
		if (!KeepsShot(TurnFlat(ToTarget, Angle * StrafeSide)) && KeepsShot(TurnFlat(ToTarget, -Angle * StrafeSide)))
		{
			StrafeSide = -StrafeSide; // that way is behind cover, the other way is not
			NextStrafeChange = Now() + Vary(1.6f);
		}
		Wanted = TurnFlat(ToTarget, Angle * StrafeSide);
	}

	// Near the target, but no shot at it. Coming closer goes round what is in the way, and that can
	// go on for ever: round a block whose top the target stands on, or round a block with another
	// bot on the far side of it doing the same. The progress check below does not see it, because
	// the bot is walking at full speed.
	if (bHasShot || Now() < EscapeUntil || Distance > Skill.PreferredDistance + Skill.DistanceSlack)
	{
		NearWithoutShotSince = Now();
	}
	else if (Now() - NearWithoutShotSince >= (IsTargetAbove() ? PatienceBelowSeconds : PatienceSeconds))
	{
		ChangePlan(ToTarget);
	}
	if (Now() < EscapeUntil)
	{
		Wanted = EscapeDirection;
	}

	Self->AddMovementInput(Steer(Wanted), 1.f);

	// Guarding, throwing or calling it is slow or stands still on purpose. That is not being stuck.
	if (Self->GetCharacterMovement()->GetMaxSpeed() < 400.f)
	{
		ProgressSince = Now();
		ProgressFrom = Location;
	}

	// Coming closer, but still in the same place? Then the feelers are being fooled by a corner.
	if (Move == ELarchBotMove::Approach && Now() - ProgressSince >= ProgressCheckSeconds)
	{
		if (FVector::Dist2D(Location, ProgressFrom) < ProgressMinDistance)
		{
			TrySomethingElse();
		}
		ProgressSince = Now();
		ProgressFrom = Location;
	}

	if (JumpReleaseTime > 0.0 && Now() >= JumpReleaseTime)
	{
		JumpReleaseTime = 0.0;
		Self->StopJumping();
	}
}

FVector ALarchBotController::Steer(const FVector& Wanted)
{
	float Distance = 0.f;
	const EPath Ahead = Feel(Wanted, FeelerLength, Distance);
	if (Ahead == EPath::Free)
	{
		DetourSide = 0.f;
		return Wanted;
	}
	if (Ahead == EPath::Low)
	{
		if (Distance <= JumpDistance)
		{
			JumpNow();
		}
		return Wanted;
	}

	// A wall. Decide once which way to go round it and stay with that until the way ahead is free.
	// Deciding again every tick would make the bot tremble in front of the middle of the wall.
	if (DetourSide == 0.f)
	{
		DetourSide = FMath::RandBool() ? 1.f : -1.f;
		for (float Angle = 30.f; Angle <= 90.f; Angle += 30.f)
		{
			float Unused = 0.f;
			const bool bRight = Feel(TurnFlat(Wanted, Angle), FeelerLength * 2.f, Unused) != EPath::Blocked;
			const bool bLeft = Feel(TurnFlat(Wanted, -Angle), FeelerLength * 2.f, Unused) != EPath::Blocked;
			if (bRight != bLeft)
			{
				DetourSide = bRight ? 1.f : -1.f;
				break;
			}
			if (bRight)
			{
				break; // both open: as good as each other
			}
		}
	}

	// The smallest turn to that side that is open. That walks along the wall at a short distance.
	for (int32 Attempt = 0; Attempt < 2; ++Attempt)
	{
		for (float Angle = 20.f; Angle <= 160.f; Angle += 20.f)
		{
			const FVector Direction = TurnFlat(Wanted, Angle * DetourSide);
			const EPath Path = Feel(Direction, FeelerLength, Distance);
			if (Path == EPath::Blocked)
			{
				continue;
			}
			if (Path == EPath::Low && Distance <= JumpDistance)
			{
				JumpNow();
			}
			return Direction;
		}
		DetourSide = -DetourSide; // a dead end on this side
	}

	return -Wanted;
}

ALarchBotController::EPath ALarchBotController::Feel(const FVector& Direction, float Length, float& OutDistance) const
{
	const UCapsuleComponent* Capsule = Self->GetCapsuleComponent();
	const float HalfHeight = Capsule->GetScaledCapsuleHalfHeight();
	const float Radius = Capsule->GetScaledCapsuleRadius() - 4.f; // a little slimmer, so a wall beside the bot is not "in front"
	const float WalkableZ = Self->GetCharacterMovement()->GetWalkableFloorZ();
	const FVector Feet = Self->GetActorLocation() - FVector(0.0, 0.0, HalfHeight);

	// The body without its lowest part. What is lower than a step does not block walking.
	auto IsOpenAbove = [&](float Lift, float& OutHitDistance) -> bool
	{
		const float BodyHalfHeight = FMath::Max((HalfHeight * 2.f - Lift) * 0.5f, Radius);
		const FVector From = Feet + FVector(0.0, 0.0, Lift + BodyHalfHeight);
		const FCollisionQueryParams Params(SCENE_QUERY_STAT(LarchBotFeeler), false, Self.Get());

		FHitResult Hit;
		// The Pawn channel: exactly what stops a walking character. Other characters do not.
		const bool bHit = GetWorld()->SweepSingleByChannel(Hit, From, From + Direction * Length, FQuat::Identity, ECC_Pawn,
			FCollisionShape::MakeCapsule(Radius, BodyHalfHeight), Params);
		OutHitDistance = bHit ? Hit.Distance : Length;

		// A ramp is touched too, but it can be walked up. And a feeler that starts inside something
		// knows nothing; leave that case to the progress check.
		return !bHit || Hit.bStartPenetrating || Hit.ImpactNormal.Z >= WalkableZ;
	};

	const float StepHeight = Self->GetCharacterMovement()->MaxStepHeight + 5.f;
	if (IsOpenAbove(StepHeight, OutDistance))
	{
		// Nothing in the way, but is there anything to walk on? The arena has walls all round it.
		// The bare level (?Arena=0) ends in thin air.
		const float Ahead = FMath::Min(Length, FeelerLength);
		if (HasFloorBelow(Self->GetActorLocation() + Direction * Ahead))
		{
			return EPath::Free;
		}
		OutDistance = 0.f;
		return EPath::Blocked;
	}

	float DistanceAbove = 0.f;
	return IsOpenAbove(JumpableHeight, DistanceAbove) ? EPath::Low : EPath::Blocked;
}

void ALarchBotController::TrySomethingElse()
{
	++Tally.Stuck;

	// Walk for a moment in the most open of a few random directions, then come back to the task and
	// go round the other way.
	float BestLength = -1.f;
	const float FirstAngle = FMath::FRandRange(0.f, 360.f);
	for (int32 Index = 0; Index < 6; ++Index)
	{
		const FVector Direction = TurnFlat(FVector::ForwardVector, FirstAngle + Index * 60.f);
		float Length = 0.f;
		if (Feel(Direction, FeelerLength * 3.f, Length) == EPath::Free)
		{
			Length = FeelerLength * 3.f;
		}
		if (Length > BestLength)
		{
			BestLength = Length;
			EscapeDirection = Direction;
		}
	}
	EscapeUntil = Now() + 0.8;
	DetourSide = DetourSide != 0.f ? -DetourSide : 0.f;
	JumpNow();

	UE_LOG(LogLarch, Log, TEXT("%s: no progress at %s, trying another way."), *Describe(), *Self->GetActorLocation().ToCompactString());
}

void ALarchBotController::ChangePlan(const FVector& ToTarget)
{
	++Tally.NewPlans;

	// Three things a person would try: step back to see over the edge, step aside, or turn round and
	// go the other way about. Stepping back is the only one that helps against a target high above.
	// Chance decides, so that two bots do not go on mirroring each other.
	const float Dice = IsTargetAbove() ? 0.f : FMath::FRand();
	if (Dice < 0.7f)
	{
		EscapeDirection = Dice < 0.4f ? -ToTarget : TurnFlat(ToTarget, FMath::RandBool() ? 90.f : -90.f);
		EscapeUntil = Now() + Vary(1.f);
	}
	DetourSide = FMath::RandBool() ? 1.f : -1.f;
	NearWithoutShotSince = Now();
}

bool ALarchBotController::IsTargetAbove() const
{
	return Target->GetActorLocation().Z - Self->GetActorLocation().Z > JumpableHeight;
}

bool ALarchBotController::KeepsShot(const FVector& Direction) const
{
	const FLarchMoveRow& Flick = ULarchMoveLibrary::Get(this, FlickRow);
	const FVector Muzzle = Self->GetMuzzleLocation(Flick.GetMuzzleOffset());
	return IsClear(Muzzle + Direction * LookAheadDistance, Target->GetActorLocation() + FVector(0.0, 0.0, AimHeight), Flick.Radius);
}

bool ALarchBotController::HasFloorBelow(const FVector& Point) const
{
	// Ten metres is far more than any drop inside an arena.
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(LarchBotFloor), false, Self.Get());
	FHitResult Hit;
	return GetWorld()->LineTraceSingleByChannel(Hit, Point, Point - FVector(0.0, 0.0, 1000.0), ECC_Pawn, Params);
}

void ALarchBotController::JumpNow()
{
	// The same two calls the player's jump button makes: Jump now, StopJumping when it comes up.
	if (JumpReleaseTime == 0.0 && !Self->GetCharacterMovement()->IsFalling() && Self->CanJump())
	{
		Self->Jump();
		JumpReleaseTime = Now() + ButtonHoldSeconds;
		++Tally.Jumps;
	}
}

// ------------------------------------------------------------------------------------------------
// Buttons
// ------------------------------------------------------------------------------------------------

void ALarchBotController::DashSometimes()
{
	const FLarchMoveRow& Row = ULarchMoveLibrary::Get(this, DashRow);
	if (Skill.DashInterval <= 0.f)
	{
		return;
	}

	if (bDashNextTick)
	{
		// The movement component has taken in last tick's direction by now, and that is where the
		// dash ability looks (ULarchAbility_Dash::ChooseLocalDirection).
		bDashNextTick = false;
		NextDashTime = Now() + Vary(Skill.DashInterval);
		if (Press(ELarchAbilityInputID::Dash, LarchTags::State_Dashing))
		{
			++Tally.Dashes;
		}
		return;
	}

	if (Now() < NextDashTime || !bSeesTarget || Now() - SeenSince < Skill.ReactionTime || Abilities->GetNumericAttribute(ULarchAttributeSet::GetDashChargesAttribute()) < 1.9f)
	{
		return;
	}

	FVector ToTarget = Target->GetActorLocation() - Self->GetActorLocation();
	ToTarget.Z = 0.0;
	if (!ToTarget.Normalize())
	{
		return;
	}

	for (const float Side : { StrafeSide, -StrafeSide })
	{
		const FVector Direction = TurnFlat(ToTarget, 90.f * Side);
		float Unused = 0.f;
		if (Feel(Direction, Row.MaxRange, Unused) == EPath::Free && HasFloorBelow(Self->GetActorLocation() + Direction * Row.MaxRange))
		{
			StrafeSide = Side;
			DashDirection = Direction;
			bDashNextTick = true;

			// Replaces the direction Walk just asked for.
			Self->ConsumeMovementInputVector();
			Self->AddMovementInput(DashDirection, 1.f);
			return;
		}
	}
	NextDashTime = Now() + 0.5; // no room here; ask again soon
}

FVector ALarchBotController::FindWayOut(float& OutSecondsLeft) const
{
	const FVector Here = Self->GetActorLocation();
	OutSecondsLeft = 0.f;

	// Marks that are about to become real, or are.
	for (TActorIterator<ALarchZone> It(GetWorld()); It; ++It)
	{
		if (!It->GetCaster() || It->GetCaster()->GetSide() == Self->GetSide() || !It->Covers(Here, 60.f))
		{
			continue;
		}
		OutSecondsLeft = It->SecondsUntilReal();
		if (It->GetKind() == ELarchZoneKind::Strip && It->GetCorners().Num() >= 2)
		{
			const FVector Along = (FVector(It->GetCorners()[1]) - FVector(It->GetCorners()[0])).GetSafeNormal2D();
			const FVector Across(-Along.Y, Along.X, 0.0);
			return Across * (FVector::DotProduct(Here - FVector(It->GetCorners()[0]), Across) >= 0.0 ? 1.0 : -1.0);
		}
		if (It->GetKind() == ELarchZoneKind::Triangle && It->GetCorners().Num() >= 3)
		{
			// Across the nearest edge.
			FVector Best = FVector::ZeroVector;
			float Nearest = TNumericLimits<float>::Max();
			for (int32 Edge = 0; Edge < 3; ++Edge)
			{
				const FVector A = It->GetCorners()[Edge];
				const FVector B = It->GetCorners()[(Edge + 1) % 3];
				const float Distance = LarchRules::DistanceToSegment2D(Here, A, B);
				if (Distance < Nearest)
				{
					Nearest = Distance;
					Best = (FMath::ClosestPointOnSegment(FVector(Here.X, Here.Y, A.Z), A, B) - Here).GetSafeNormal2D();
				}
			}
			return Best.IsNearlyZero() ? (Here - It->GetMiddle()).GetSafeNormal2D() : Best;
		}
		const FVector Out = (Here - It->GetMiddle()).GetSafeNormal2D();
		return Out.IsNearlyZero() ? Self->GetActorRightVector() : Out;
	}

	// The circle round a lying piece of the other side.
	for (TActorIterator<ALarchPiece> It(GetWorld()); It; ++It)
	{
		if (It->GetSide() != Self->GetSide() && It->GetRestRadius() > 0.f && FVector::Dist2D(Here, It->GetRestPlace()) < It->GetRestRadius() + 70.f)
		{
			OutSecondsLeft = 0.f;
			const FVector Out = (Here - It->GetRestPlace()).GetSafeNormal2D();
			return Out.IsNearlyZero() ? Self->GetActorRightVector() : Out;
		}
	}
	return FVector::ZeroVector;
}

bool ALarchBotController::Defend()
{
	const FVector Here = Self->GetActorLocation();

	// Holding a guard it has raised. Everything else waits.
	if (Now() < GuardUntil)
	{
		if (!Self->IsGuarding() && Self->GetPieces()->NumHeld() > 0)
		{
			Abilities->AbilityInputPressed(ELarchAbilityInputID::Guard);
		}
		return true;
	}
	if (GuardUntil > 0.0)
	{
		GuardUntil = 0.0;
		Abilities->AbilityInputReleased(ELarchAbilityInputID::Guard);
	}

	// Standing badly: walk out, after the time it takes to notice. Dash when walking would be too late.
	float SecondsLeft = 0.f;
	const FVector Out = FindWayOut(SecondsLeft);
	if (Out.IsNearlyZero())
	{
		InDangerSince = 0.0;
	}
	else
	{
		InDangerSince = InDangerSince > 0.0 ? InDangerSince : Now();
		if (Now() - InDangerSince >= Skill.ReactionTime)
		{
			EscapeDirection = Out;
			EscapeUntil = Now() + 0.15;
			const bool bLate = SecondsLeft > 0.f && SecondsLeft < 0.35f;
			if (bLate && !bDashNextTick && FMath::FRand() < Skill.GuardChance && Abilities->GetNumericAttribute(ULarchAttributeSet::GetDashChargesAttribute()) >= 1.f)
			{
				DashDirection = Out;
				bDashNextTick = true;
				Self->ConsumeMovementInputVector();
				Self->AddMovementInput(DashDirection, 1.f);
				return true;
			}
		}
	}

	// The target winds up a throw, for everybody to see. A good player has the guard up in time.
	const bool bThrowComes = bSeesTarget && Target->IsCommitted() && !Target->GetPieces()->GetAll().IsEmpty() && Target->GetPieces()->NumHeld() > 0;
	if (!bThrowComes)
	{
		SawThrowSince = 0.0;
	}
	else if (SawThrowSince == 0.0)
	{
		SawThrowSince = Now();
		bGuardsThrow = FMath::FRand() < Skill.GuardChance * 0.5f; // always guarding would leave no time to attack
	}
	else if (bGuardsThrow && Now() - SawThrowSince >= Skill.ReactionTime && Self->GetPieces()->NumHeld() > 0 && !Abilities->HasMatchingGameplayTag(LarchTags::State_Attacking))
	{
		bGuardsThrow = false;
		Abilities->AbilityInputPressed(ELarchAbilityInputID::Guard);
		GuardUntil = Now() + 0.6;
		++Tally.Guards;
		return true;
	}

	// Something flies at it. It decides once per piece whether it answers, and how.
	for (TActorIterator<ALarchPiece> It(GetWorld()); It; ++It)
	{
		const ALarchPiece* Piece = *It;
		if (Piece->GetSide() == Self->GetSide() || !Piece->GetHolder())
		{
			continue;
		}
		const bool bThrown = Piece->GetState() == ELarchPieceState::Flying;
		const bool bCalled = Piece->GetState() == ELarchPieceState::Returning;
		if (!bThrown && !bCalled)
		{
			continue;
		}
		const FVector Goal = bThrown ? Piece->GetRestPlace() : Piece->GetHolder()->GetActorLocation();
		if (LarchRules::DistanceToSegment2D(Here, Piece->GetActorLocation(), Goal) > 130.f)
		{
			continue;
		}
		if (AnsweredPiece != Piece || Now() - AnsweredAt > 2.0)
		{
			AnsweredPiece = Piece;
			AnsweredAt = Now();
			bAnswers = FMath::FRand() < Skill.GuardChance;
		}
		if (!bAnswers || Now() - AnsweredAt < Skill.ReactionTime * 0.8)
		{
			continue;
		}
		bAnswers = false;
		const bool bInFront = LarchRules::GuardCovers(Self->GetActorForwardVector(), Goal - Piece->GetActorLocation());
		if (bInFront && Self->GetPieces()->NumHeld() > 0 && !Abilities->HasMatchingGameplayTag(LarchTags::State_Attacking))
		{
			Abilities->AbilityInputPressed(ELarchAbilityInputID::Guard);
			GuardUntil = Now() + 0.45;
			++Tally.Guards;
			return true;
		}
		if (Abilities->GetNumericAttribute(ULarchAttributeSet::GetDashChargesAttribute()) >= 1.f)
		{
			const FVector Way = (Goal - Piece->GetActorLocation()).GetSafeNormal2D();
			DashDirection = TurnFlat(Way, 90.f * StrafeSide);
			bDashNextTick = true;
			Self->ConsumeMovementInputVector();
			Self->AddMovementInput(DashDirection, 1.f);
			return true;
		}
	}
	if (bDashNextTick)
	{
		DashSometimes(); // presses the button for the direction walked in the last tick
		return true;
	}
	return false;
}

void ALarchBotController::Fight()
{
	const ULarchPieceSet* Set = Self->GetPieces();
	if (Abilities->HasMatchingGameplayTag(LarchTags::State_Attacking) || Abilities->HasMatchingGameplayTag(LarchTags::State_Rooted) || Now() < NextShotTime)
	{
		return;
	}
	const FVector There = Target->GetActorLocation();
	const TArray<ALarchPiece*> Lodged = Set->GetLodged();

	// What the lying pieces could do right now. Better bots look more often and see more of it.
	if (Lodged.Num() > 0 && Now() >= NextTrickTime)
	{
		NextTrickTime = Now() + Vary(0.25f + Skill.ReactionTime * 0.5f);
		if (FMath::FRand() < Skill.TrickChance)
		{
			ELarchZoneKind Kind;
			TArray<ALarchPiece*> Used;
			if (ULarchAbility_Shape::Choose(Self.Get(), GetControlRotation().Vector(), Kind, Used))
			{
				const bool bInside = Kind == ELarchZoneKind::Triangle ? LarchRules::IsInTriangle2D(There, Used[0]->GetRestPlace(), Used[1]->GetRestPlace(), Used[2]->GetRestPlace(), 60.f)
					: Kind == ELarchZoneKind::Strip ? LarchRules::DistanceToSegment2D(There, Used[0]->GetRestPlace(), Used[1]->GetRestPlace()) < 200.f
					: FVector::Dist2D(There, Used[0]->GetRestPlace()) < Used[0]->GetRestRadius() + 60.f;
				// While it lays out a triangle it keeps its pieces for that.
				if (bInside && (!bMakesTriangle || Kind == ELarchZoneKind::Triangle))
				{
					Press(ELarchAbilityInputID::Shape, LarchTags::State_Attacking);
					++Tally.Shapes;
					NextShotTime = Now() + 0.8 + Vary(Skill.ShotPause);
					return;
				}
			}
			int32 Through = 0;
			for (const ALarchPiece* Piece : Lodged)
			{
				Through += LarchRules::DistanceToSegment2D(There, Self->GetActorLocation(), Piece->GetRestPlace()) < 95.f ? 1 : 0;
			}
			if (Through > 0 && !bMakesTriangle)
			{
				CallPieces(Lodged.Num() > 1);
				return;
			}
		}
	}

	// All three lie there: give the triangle a moment to close on somebody.
	if (Lodged.Num() == 3 && bMakesTriangle)
	{
		TriangleSince = TriangleSince > 0.0 ? TriangleSince : Now();
		if (Now() - TriangleSince < 1.2)
		{
			return;
		}
		bMakesTriangle = false;
	}
	else
	{
		TriangleSince = 0.0;
	}

	// Empty hands: get the pieces back before anything else. To one that lies away from the target it
	// can also travel, which gets it out of trouble at the same time.
	if (Set->NumHeld() == 0)
	{
		if (Lodged.Num() > 0 && Now() >= NextTrickTime - 0.1)
		{
			const ALarchPiece* Near = Set->FindLodgedByView(Self->GetPawnViewLocation(), GetControlRotation().Vector(), ULarchMoveLibrary::Get(this, GoRow).MaxRange);
			if (Near && Abilities->GetNumericAttribute(ULarchAttributeSet::GetDashChargesAttribute()) >= 1.f && FVector::Dist2D(Near->GetRestPlace(), There) > 500.0 && FMath::FRand() < 0.6f)
			{
				Press(ELarchAbilityInputID::Go, LarchTags::State_Attacking);
				++Tally.Trips;
				NextShotTime = Now() + 0.5;
				return;
			}
			CallPieces(true);
		}
		else if (FVector::Dist(Self->GetActorLocation(), There) < 170.0)
		{
			Press(ELarchAbilityInputID::Flick, LarchTags::State_Attacking); // a push
			NextShotTime = Now() + 0.6;
		}
		return;
	}

	const bool bHasReacted = bSeesTarget && Now() - SeenSince >= Skill.ReactionTime;
	if (!bHasReacted || !bShotIsClear)
	{
		return;
	}
	const double OffDegrees = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(GetControlRotation().Vector(), WantedView.Vector()), -1.0, 1.0)));
	const float Distance = FVector::Dist(Self->GetActorLocation(), There);
	const FLarchMoveRow& Flick = ULarchMoveLibrary::Get(this, FlickRow);
	const FLarchMoveRow& Throw = ULarchMoveLibrary::Get(this, ThrowRow);
	if (OffDegrees > AimedWithinDegrees || Distance > Flick.MaxRange * 0.9f)
	{
		return;
	}

	// The last piece is worth more in the hand, so it is thrown less gladly.
	if (Set->NumHeld() == 3)
	{
		// The triangle is ready and all pieces are here: try it, but not again and again.
		bMakesTriangle = Now() >= NextTriangleTime && Abilities->GetNumericAttribute(ULarchAttributeSet::GetChargeAttribute()) >= 99.5f && FMath::FRand() < Skill.TrickChance;
		NextTriangleTime = bMakesTriangle ? Now() + Vary(14.f) : NextTriangleTime;
	}
	const float Gladly = bMakesTriangle ? 1.f : Skill.ThrowChance * (Set->NumHeld() == 1 ? 0.45f : 1.f);
	if (Distance > Throw.MinRange && Distance < Throw.MaxRange && FMath::FRand() < Gladly)
	{
		if (Press(ELarchAbilityInputID::Throw, LarchTags::State_Attacking))
		{
			++Tally.Throws;
			ThrowOffset = PlanThrow();
			ThrowAimUntil = Now() + Throw.StartupTime + 0.05;
		}
		NextShotTime = Now() + Throw.StartupTime + Throw.RecoveryTime + Vary(Skill.ShotPause);
		return;
	}
	if (Press(ELarchAbilityInputID::Flick, LarchTags::State_Attacking))
	{
		++Tally.Flicks;
	}
	// Flicks come in short bursts.
	NextShotTime = Now() + Flick.StartupTime + Flick.RecoveryTime + (FMath::FRand() < 0.6f ? 0.02f : Vary(Skill.ShotPause));
}

FVector ALarchBotController::PlanThrow() const
{
	const FVector There = Target->GetActorLocation();
	const FVector Way = (There - Self->GetActorLocation()).GetSafeNormal2D();
	if (bMakesTriangle)
	{
		// Put the pieces round the target, one third of a turn apart.
		return TurnFlat(Way, 60.f + 120.f * Self->GetPieces()->NumLodged(true)) * 480.0;
	}
	// Sometimes well past the target, to call it back through them. Otherwise a little: a piece that is
	// still a hand's breadth off the ground when it reaches them hits as well.
	return Way * (FMath::FRand() < Skill.TrickChance * 0.25f ? FMath::FRandRange(300.f, 550.f) : 60.f);
}

void ALarchBotController::CallPieces(bool bAll)
{
	Abilities->AbilityInputPressed(ELarchAbilityInputID::Call);
	// Letting go before the wind-up is over calls one piece, holding on calls all of them.
	HeldButtons.Add({ ELarchAbilityInputID::Call, Now() + (bAll ? 0.4 : 0.05) });
	++Tally.Calls;
	NextShotTime = Now() + 0.3 + Vary(Skill.ShotPause * 0.5f);
}

bool ALarchBotController::Press(ELarchAbilityInputID InputID, const FGameplayTag& StateWhileActive)
{
	const bool bWasActive = Abilities->HasMatchingGameplayTag(StateWhileActive);
	Abilities->AbilityInputPressed(InputID);
	HeldButtons.Add({ InputID, Now() + ButtonHoldSeconds });
	return !bWasActive && Abilities->HasMatchingGameplayTag(StateWhileActive);
}

void ALarchBotController::ReleaseButtons(bool bAll)
{
	for (int32 Index = HeldButtons.Num() - 1; Index >= 0; --Index)
	{
		if (bAll || Now() >= HeldButtons[Index].ReleaseTime)
		{
			if (Abilities.IsValid())
			{
				Abilities->AbilityInputReleased(HeldButtons[Index].InputID);
			}
			HeldButtons.RemoveAt(Index);
		}
	}

	if (bAll && JumpReleaseTime > 0.0)
	{
		JumpReleaseTime = 0.0;
		if (Self.IsValid())
		{
			Self->StopJumping();
		}
	}
}

// ------------------------------------------------------------------------------------------------
// Small helpers and the log
// ------------------------------------------------------------------------------------------------

double ALarchBotController::Now() const
{
	const UWorld* World = GetWorld();
	return World ? World->GetTimeSeconds() : 0.0;
}

FString ALarchBotController::Describe() const
{
	return FString::Printf(TEXT("Bot %s (%s)"), *GetNameSafe(GetPawn()), LarchBotRules::LevelToText(Level));
}

void ALarchBotController::LogSummary()
{
	const TCHAR* Doing = Move == ELarchBotMove::Approach ? TEXT("coming closer") : Move == ELarchBotMove::Strafe ? TEXT("strafing") : TEXT("backing off");
	const FString About = Target.IsValid()
		? FString::Printf(TEXT("%s, %s %.1f m away and %s"), Doing, *GetNameSafe(Target.Get()), FVector::Dist(Self->GetActorLocation(), Target->GetActorLocation()) / 100.0, bSeesTarget ? TEXT("in sight") : TEXT("hidden"))
		: FString(TEXT("no target"));

	UE_LOG(LogLarch, Log, TEXT("%s: at %s, %s. Health %.0f. So far: walked %.0f m, %d flicks, %d throws, %d calls, %d shapes, %d guards, %d trips to a piece, %d dashes, %d jumps, target hurt %d times, stunned %d times, knocked out %d times, stuck %d times, %d changes of plan."),
		*Describe(), *Self->GetActorLocation().ToCompactString(), *About, Abilities->GetNumericAttribute(ULarchAttributeSet::GetHealthAttribute()),
		Tally.Walked / 100.0, Tally.Flicks, Tally.Throws, Tally.Calls, Tally.Shapes, Tally.Guards, Tally.Trips, Tally.Dashes, Tally.Jumps, Tally.TargetHurt, Tally.Stuns, Tally.KnockedOut, Tally.Stuck, Tally.NewPlans);
}
