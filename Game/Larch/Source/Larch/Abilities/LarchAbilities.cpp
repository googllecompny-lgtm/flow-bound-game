#include "Abilities/LarchAbilities.h"
#include "Abilities/LarchAbilitySystemComponent.h"
#include "Abilities/LarchAttributeSet.h"
#include "Abilities/Tasks/AbilityTask_ApplyRootMotionConstantForce.h"
#include "Abilities/Tasks/AbilityTask_ApplyRootMotionMoveToForce.h"
#include "Character/LarchCharacter.h"
#include "Character/LarchCharacterMovementComponent.h"
#include "Character/LarchFeel.h"
#include "Combat/LarchCombat.h"
#include "Combat/LarchMoveData.h"
#include "Combat/LarchProjectile.h"
#include "Combat/LarchRules.h"
#include "Combat/LarchTargetData.h"
#include "Combat/LarchZone.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerState.h"
#include "GameFramework/RootMotionSource.h"
#include "LarchGameplayTags.h"
#include "Pieces/LarchPiece.h"
#include "Pieces/LarchPieceSet.h"
#include "TimerManager.h"

namespace
{
	/** How long the server waits for a remote player's aim after its own wind-up is over. */
	constexpr float AimWaitSeconds = 0.4f;

	FGameplayAbilityTargetDataHandle PackAim(const FVector& Place, const FVector& Look)
	{
		FLarchTargetData_Aim* Aim = new FLarchTargetData_Aim();
		Aim->Origin = Place;
		Aim->Direction = Look;
		FGameplayAbilityTargetDataHandle Data;
		Data.Add(Aim);
		return Data;
	}

	/** On the controlling machine another attack must be over first; the input buffer tries again when it is. */
	bool IsBusyLocally(const FGameplayAbilityActorInfo* ActorInfo)
	{
		const UAbilitySystemComponent* ASC = ActorInfo && ActorInfo->IsLocallyControlled() ? ActorInfo->AbilitySystemComponent.Get() : nullptr;
		return ASC && ASC->HasMatchingGameplayTag(LarchTags::State_Attacking);
	}
}

// ------------------------------------------------------------------------------------------------
// The common part: wind up, wait for the aim, release, recover
// ------------------------------------------------------------------------------------------------

bool ULarchAimedAbility::Begin(ELarchAct Act, uint8 Variant, float WindUp, ELarchPace Pace)
{
	bWoundUp = false;
	bHasAim = false;
	bReleased = false;

	ALarchCharacter* Fighter = GetLarchCharacter();
	if (!Fighter || !CommitAbility(CurrentSpecHandle, CurrentActorInfo, CurrentActivationInfo))
	{
		EndAbility(CurrentSpecHandle, CurrentActorInfo, CurrentActivationInfo, true, true);
		return false;
	}
	MarkActivated();
	SetPace(Pace);
	Fighter->PlayAct(Act, Variant);
	ListenForClientTargetData(); // does nothing except on the server for a remote player
	if (IsActive())
	{
		After(WindUp, &ULarchAimedAbility::OnWindUpOver);
	}
	return IsActive();
}

void ULarchAimedAbility::SetPace(ELarchPace Pace) const
{
	const ALarchCharacter* Fighter = GetLarchCharacter();
	if (ULarchCharacterMovementComponent* Movement = Fighter && IsLocal() ? Fighter->GetLarchMovement() : nullptr)
	{
		Movement->SetPace(Pace); // for a remote player the server gets it with every step the client sends
	}
}

void ULarchAimedAbility::ReadAim(FVector& OutPlace, FVector& OutLook) const
{
	const ALarchCharacter* Fighter = GetLarchCharacter();
	const AController* Controller = Fighter ? Fighter->GetController() : nullptr;
	if (Controller)
	{
		FRotator View;
		Controller->GetPlayerViewPoint(OutPlace, View);
		OutLook = View.Vector();
	}
}

void ULarchAimedAbility::OnWindUpOver()
{
	bWoundUp = true;
	if (IsLocal())
	{
		ReadAim(AimPlace, AimLook);
		bHasAim = true;
		SendTargetDataToServer(PackAim(AimPlace, AimLook)); // does nothing on the server itself
		LocalRelease(AimPlace, AimLook);
		Release();
	}
	else if (bHasAim)
	{
		Release();
	}
	else
	{
		After(AimWaitSeconds, &ULarchAimedAbility::OnAimIsLate);
	}
}

void ULarchAimedAbility::OnClientTargetData(const FGameplayAbilityTargetDataHandle& Data)
{
	const FLarchTargetData_Aim* Aim = LarchTargetData::GetFirst<FLarchTargetData_Aim>(Data);
	if (bReleased || bHasAim || !Aim)
	{
		return;
	}
	const FVector Place = Aim->Origin;
	const FVector Look = Aim->Direction;
	if (Place.ContainsNaN() || Look.ContainsNaN())
	{
		EndSelf(true);
		return;
	}
	AimPlace = Place;
	AimLook = Look.GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
	bHasAim = true;
	if (bWoundUp)
	{
		Release();
	}
}

void ULarchAimedAbility::OnAimIsLate()
{
	if (!bReleased)
	{
		EndSelf(true);
	}
}

void ULarchAimedAbility::Release()
{
	if (bReleased)
	{
		return;
	}
	bReleased = true;
	if (IsServer())
	{
		ServerRelease(AimPlace, AimLook);
	}
	if (IsActive())
	{
		AfterRelease();
	}
}

void ULarchAimedAbility::AfterRelease()
{
	After(GetMoveRow().RecoveryTime, &ULarchAimedAbility::FinishRecovery);
}

void ULarchAimedAbility::FinishRecovery()
{
	EndSelf(false);
}

void ULarchAimedAbility::EndAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, bool bReplicateEndAbility, bool bWasCancelled)
{
	if (IsEndAbilityValid(Handle, ActorInfo))
	{
		SetPace(ELarchPace::Normal);
	}
	Super::EndAbility(Handle, ActorInfo, ActivationInfo, bReplicateEndAbility, bWasCancelled);
}

// ------------------------------------------------------------------------------------------------
// Flick, and the shove with empty hands
// ------------------------------------------------------------------------------------------------

ULarchAbility_Flick::ULarchAbility_Flick()
{
	MoveRowName = TEXT("Flick");
	SetAssetTags(FGameplayTagContainer(LarchTags::Ability_Attack.GetTag()));
	ActivationOwnedTags.AddTag(LarchTags::State_Attacking);
	ActivationBlockedTags.AddTag(LarchTags::State_Guarding);
	ActivationBlockedTags.AddTag(LarchTags::State_Rooted);
	ActivationGroup = LarchTags::Ability_Attack;
	CancelAbilitiesWithTag.AddTag(LarchTags::Ability_Attack);
}

bool ULarchAbility_Flick::CanActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayTagContainer* SourceTags, const FGameplayTagContainer* TargetTags, FGameplayTagContainer* OptionalRelevantTags) const
{
	return Super::CanActivateAbility(Handle, ActorInfo, SourceTags, TargetTags, OptionalRelevantTags) && !IsBusyLocally(ActorInfo);
}

float ULarchAbility_Flick::GetMinReactivationInterval(const FGameplayAbilityActorInfo* ActorInfo) const
{
	const FLarchMoveRow& Row = GetMoveRow(ActorInfo);
	return Row.StartupTime + Row.RecoveryTime;
}

void ULarchAbility_Flick::ActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, const FGameplayEventData* TriggerEventData)
{
	const ALarchCharacter* Fighter = GetLarchCharacter();
	bShove = Fighter && Fighter->GetPieces()->NumHeld() == 0;
	MoveRowName = bShove ? TEXT("Shove") : TEXT("Flick");

	const double Now = GetWorld()->GetTimeSeconds();
	Chain = Now - LastUse < 0.8 ? (Chain + 1) % 3 : 0;
	LastUse = Now;
	Begin(bShove ? ELarchAct::Shove : ELarchAct::Flick, bShove ? 0 : Chain, GetMoveRow().StartupTime, ELarchPace::Normal);
}

void ULarchAbility_Flick::ReadAim(FVector& OutPlace, FVector& OutLook) const
{
	if (const ALarchCharacter* Fighter = GetLarchCharacter())
	{
		// Place is where the shot leaves, Look the way it flies.
		Fighter->ComputeAim(FMath::Max(GetMoveRow().MaxRange, 100.f), GetMoveRow().GetMuzzleOffset(), OutPlace, OutLook);
	}
}

void ULarchAbility_Flick::LocalRelease(const FVector& Place, const FVector& Look)
{
	if (!bShove && !IsServer())
	{
		Fire(Place, Look, true); // the shooter sees this one; the server's own shot is hidden from them
	}
}

void ULarchAbility_Flick::ServerRelease(const FVector& Place, const FVector& Look)
{
	ALarchCharacter* Fighter = GetLarchCharacter();
	const FLarchMoveRow& Row = GetMoveRow();
	if (!Fighter)
	{
		return;
	}
	if (bShove)
	{
		for (TActorIterator<ALarchCharacter> It(GetWorld()); It; ++It)
		{
			const FVector Way = It->GetActorLocation() - Fighter->GetActorLocation();
			if (LarchCombat::CanBeHitBy(*It, Fighter) && Way.Size() < Row.MaxRange && FVector::DotProduct(Way.GetSafeNormal2D(), Fighter->GetActorForwardVector()) > 0.4)
			{
				FLarchHit Hit;
				Hit.Attacker = Fighter;
				Hit.Victim = *It;
				Hit.Location = Fighter->GetActorLocation() + Way * 0.6;
				Hit.Direction = Way;
				Hit.Damage = Row.Damage;
				Hit.TakePushFrom(Row);
				LarchCombat::Apply(Hit);
			}
		}
		return;
	}

	// What a client sent is a claim. Where a part fails its check, use the server's own value.
	FVector Muzzle = Place;
	FVector Direction = Look;
	if (!IsLocal())
	{
		const FVector ServerMuzzle = Fighter->GetMuzzleLocation(Row.GetMuzzleOffset());
		if (FVector::DistSquared(Muzzle, ServerMuzzle) > FMath::Square(120.0 + Fighter->GetVelocity().Size() * 0.2))
		{
			Muzzle = ServerMuzzle;
		}
		const FVector ServerLook = Fighter->GetBaseAimRotation().Vector();
		if (FVector::DotProduct(Direction, ServerLook) < 0.7)
		{
			Direction = ServerLook;
		}
	}
	Fire(Muzzle, Direction, false);
}

void ULarchAbility_Flick::Fire(const FVector& Muzzle, const FVector& Direction, bool bTwin)
{
	ALarchCharacter* Fighter = GetLarchCharacter();
	UWorld* World = GetWorld();
	if (!Fighter || !World)
	{
		return;
	}
	const FTransform Place(Direction.Rotation(), Muzzle);
	ALarchProjectile* Shot = World->SpawnActorDeferred<ALarchProjectile>(ALarchProjectile::StaticClass(), Place, Fighter, Fighter, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (!Shot)
	{
		return;
	}
	Shot->InitLaunch(Muzzle, Direction, GetMoveRow(), Fighter->GetSide(), bTwin);
	Shot->FinishSpawning(Place);
	if (!bTwin && !IsLocal())
	{
		// Fly ahead by the shooter's one-way delay, so that what they aimed at is still there.
		const APlayerState* State = Fighter->GetPlayerState();
		Shot->AdvanceForLatency(FMath::Clamp(State ? State->GetPingInMilliseconds() * 0.0005f : 0.f, 0.f, 0.075f));
	}
}

// ------------------------------------------------------------------------------------------------
// Throw
// ------------------------------------------------------------------------------------------------

ULarchAbility_Throw::ULarchAbility_Throw()
{
	MoveRowName = TEXT("Throw");
	SetAssetTags(FGameplayTagContainer(LarchTags::Ability_Attack.GetTag()));
	ActivationOwnedTags.AddTag(LarchTags::State_Attacking);
	ActivationOwnedTags.AddTag(LarchTags::State_Committed);
	ActivationBlockedTags.AddTag(LarchTags::State_Rooted);
	ActivationGroup = LarchTags::Ability_Attack;
	CancelAbilitiesWithTag.AddTag(LarchTags::Ability_Attack);
	CancelAbilitiesWithTag.AddTag(LarchTags::Ability_Guard);
}

bool ULarchAbility_Throw::CanActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayTagContainer* SourceTags, const FGameplayTagContainer* TargetTags, FGameplayTagContainer* OptionalRelevantTags) const
{
	const ALarchCharacter* Fighter = GetLarchCharacterFrom(ActorInfo);
	return Super::CanActivateAbility(Handle, ActorInfo, SourceTags, TargetTags, OptionalRelevantTags) && !IsBusyLocally(ActorInfo)
		&& Fighter && Fighter->GetPieces()->NumHeld() > 0;
}

float ULarchAbility_Throw::GetMinReactivationInterval(const FGameplayAbilityActorInfo* ActorInfo) const
{
	const FLarchMoveRow& Row = GetMoveRow(ActorInfo);
	return Row.StartupTime + Row.RecoveryTime;
}

void ULarchAbility_Throw::ActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, const FGameplayEventData* TriggerEventData)
{
	if (Begin(ELarchAct::Throw, 0, GetMoveRow().StartupTime, ELarchPace::Slowed) && IsLocal())
	{
		GetLarchCharacter()->ShowThrowMark(true);
	}
}

void ULarchAbility_Throw::ReadAim(FVector& OutPlace, FVector& OutLook) const
{
	Super::ReadAim(OutPlace, OutLook);
	if (const ALarchCharacter* Fighter = GetLarchCharacter())
	{
		OutPlace = Fighter->ComputeGroundAim(GetMoveRow().MinRange, GetMoveRow().MaxRange);
	}
}

void ULarchAbility_Throw::LocalRelease(const FVector& Place, const FVector& Look)
{
	if (ALarchCharacter* Fighter = GetLarchCharacter())
	{
		Fighter->ShowThrowMark(false);
		Fighter->AddCameraShake(0.35f);
	}
}

void ULarchAbility_Throw::ServerRelease(const FVector& Place, const FVector& Look)
{
	if (ALarchCharacter* Fighter = GetLarchCharacter())
	{
		const FLarchMoveRow& Row = GetMoveRow();
		const FVector Feet = Fighter->GetActorLocation() - FVector(0.0, 0.0, LarchNumbers::CapsuleHalfHeight);
		const FVector Wanted = ALarchCharacter::ClampGroundAim(Feet, FVector(Place.X, Place.Y, FMath::Clamp(Place.Z, Feet.Z - 600.0, Feet.Z + 600.0)), Row.MinRange, Row.MaxRange);
		Fighter->GetPieces()->ThrowOne(Fighter->GetMuzzleLocation(Row.GetMuzzleOffset()), Wanted);
	}
}

void ULarchAbility_Throw::EndAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, bool bReplicateEndAbility, bool bWasCancelled)
{
	if (ALarchCharacter* Fighter = GetLarchCharacterFrom(ActorInfo))
	{
		Fighter->ShowThrowMark(false);
	}
	Super::EndAbility(Handle, ActorInfo, ActivationInfo, bReplicateEndAbility, bWasCancelled);
}

// ------------------------------------------------------------------------------------------------
// Call
// ------------------------------------------------------------------------------------------------

ULarchAbility_Call::ULarchAbility_Call()
{
	MoveRowName = TEXT("Call");
	SetAssetTags(FGameplayTagContainer(LarchTags::Ability_Call.GetTag()));
	ActivationOwnedTags.AddTag(LarchTags::State_Rooted);
	ActivationOwnedTags.AddTag(LarchTags::State_Committed);
	CancelAbilitiesWithTag.AddTag(LarchTags::Ability_Guard);
	bReplicateInputDirectly = true; // the server must hear the release: tap or hold
}

bool ULarchAbility_Call::CanActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayTagContainer* SourceTags, const FGameplayTagContainer* TargetTags, FGameplayTagContainer* OptionalRelevantTags) const
{
	const ALarchCharacter* Fighter = GetLarchCharacterFrom(ActorInfo);
	return Super::CanActivateAbility(Handle, ActorInfo, SourceTags, TargetTags, OptionalRelevantTags) && !IsBusyLocally(ActorInfo)
		&& Fighter && Fighter->GetPieces()->NumLodged() > 0;
}

void ULarchAbility_Call::ActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, const FGameplayEventData* TriggerEventData)
{
	bHoldsButton = true;
	Begin(ELarchAct::Call, 0, GetMoveRow().StartupTime, ELarchPace::Rooted);
}

void ULarchAbility_Call::InputReleased(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo)
{
	bHoldsButton = false;
}

void ULarchAbility_Call::ServerRelease(const FVector& Place, const FVector& Look)
{
	ALarchCharacter* Fighter = GetLarchCharacter();
	if (!Fighter)
	{
		return;
	}
	ALarchPiece* LookedAt = Fighter->GetPieces()->FindLodgedByView(Fighter->GetPawnViewLocation(), Look, GetMoveRow().MaxRange * 2.f);
	for (ALarchPiece* Piece : Fighter->GetPieces()->GetLodged())
	{
		if (bHoldsButton || Piece == LookedAt)
		{
			Piece->CallHome();
		}
	}
}

void ULarchAbility_Call::AfterRelease()
{
	PulledSince = GetWorld()->GetTimeSeconds();
	After(0.15f, &ULarchAbility_Call::CheckArrived);
}

void ULarchAbility_Call::CheckArrived()
{
	const ALarchCharacter* Fighter = GetLarchCharacter();
	const double Pulled = GetWorld()->GetTimeSeconds() - PulledSince;
	bool bUnderWay = false;
	for (const ALarchPiece* Piece : Fighter ? Fighter->GetPieces()->GetAll() : TArray<TObjectPtr<ALarchPiece>>())
	{
		bUnderWay |= Piece && Piece->GetState() == ELarchPieceState::Returning;
	}
	// A client hears of the pull a round trip late, so it waits a little before it believes that nothing is coming.
	if (Pulled < 1.6 && (bUnderWay || Pulled < 0.3))
	{
		After(0.04f, &ULarchAbility_Call::CheckArrived);
		return;
	}
	if (ALarchCharacter* Mine = GetLarchCharacter())
	{
		Mine->PlayAct(ELarchAct::CallEnd);
	}
	SetPace(ELarchPace::Slowed);
	Super::AfterRelease();
}

// ------------------------------------------------------------------------------------------------
// Go
// ------------------------------------------------------------------------------------------------

ULarchAbility_Go::ULarchAbility_Go()
{
	MoveRowName = TEXT("Go");
	SetAssetTags(FGameplayTagContainer(LarchTags::Ability_Dash.GetTag()));
	ActivationOwnedTags.AddTag(LarchTags::State_Attacking);
	ActivationBlockedTags.AddTag(LarchTags::State_Rooted);
	CancelAbilitiesWithTag.AddTag(LarchTags::Ability_Guard);
}

bool ULarchAbility_Go::CanActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayTagContainer* SourceTags, const FGameplayTagContainer* TargetTags, FGameplayTagContainer* OptionalRelevantTags) const
{
	const ALarchCharacter* Fighter = GetLarchCharacterFrom(ActorInfo);
	return Super::CanActivateAbility(Handle, ActorInfo, SourceTags, TargetTags, OptionalRelevantTags) && !IsBusyLocally(ActorInfo)
		&& Fighter && Fighter->GetPieces()->FindLodgedByView(Fighter->GetPawnViewLocation(), Fighter->GetBaseAimRotation().Vector(), GetMoveRow(ActorInfo).MaxRange) != nullptr;
}

void ULarchAbility_Go::ActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, const FGameplayEventData* TriggerEventData)
{
	Goal = nullptr;
	bTravelling = false;
	Begin(ELarchAct::Go, 0, GetMoveRow().StartupTime, ELarchPace::Normal);
}

void ULarchAbility_Go::LocalRelease(const FVector& Place, const FVector& Look) { Travel(Look); }
void ULarchAbility_Go::ServerRelease(const FVector& Place, const FVector& Look) { Travel(Look); }

void ULarchAbility_Go::Travel(const FVector& Look)
{
	const ALarchCharacter* Fighter = GetLarchCharacter();
	if (bTravelling || !Fighter)
	{
		return;
	}
	ALarchPiece* Piece = Fighter->GetPieces()->FindLodgedByView(Fighter->GetPawnViewLocation(), Look, GetMoveRow().MaxRange);
	if (!Piece)
	{
		return;
	}
	bTravelling = true;
	Goal = Piece;
	// Standing on the piece, a hand's breadth above the ground so that the capsule does not scrape.
	const FVector Place = Piece->GetRestPlace() + FVector(0.0, 0.0, LarchNumbers::CapsuleHalfHeight - ALarchPiece::BodyRadius + 4.0);
	UAbilityTask_ApplyRootMotionMoveToForce* Task = UAbilityTask_ApplyRootMotionMoveToForce::ApplyRootMotionMoveToForce(this, TEXT("Go"), Place, FMath::Max(GetMoveRow().ActiveTime, 0.1f),
		false, MOVE_Flying, false, nullptr, ERootMotionFinishVelocityMode::ClampVelocity, FVector::ZeroVector, FLarchFeel::Get().RunSpeed);
	Task->OnTimedOutAndDestinationReached.AddDynamic(this, &ULarchAbility_Go::OnArrived);
	Task->OnTimedOut.AddDynamic(this, &ULarchAbility_Go::OnArrived);
	Task->ReadyForActivation();
}

void ULarchAbility_Go::OnArrived()
{
	const ALarchCharacter* Fighter = GetLarchCharacter();
	if (IsServer() && Fighter && Goal.IsValid() && Goal->IsLodged() && FVector::Dist2D(Goal->GetActorLocation(), Fighter->GetActorLocation()) < 220.0)
	{
		Goal->PutInHand();
	}
	if (IsActive())
	{
		After(GetMoveRow().RecoveryTime, &ULarchAbility_Go::FinishRecovery);
	}
}

void ULarchAbility_Go::AfterRelease()
{
	if (!bTravelling)
	{
		Super::AfterRelease(); // the piece is gone: nothing to travel to
	}
}

// ------------------------------------------------------------------------------------------------
// Guard
// ------------------------------------------------------------------------------------------------

ULarchAbility_Guard::ULarchAbility_Guard()
{
	MoveRowName = TEXT("Guard");
	SetAssetTags(FGameplayTagContainer(LarchTags::Ability_Guard.GetTag()));
	ActivationOwnedTags.AddTag(LarchTags::State_Guarding);
	ActivationBlockedTags.AddTag(LarchTags::State_Attacking);
	ActivationBlockedTags.AddTag(LarchTags::State_Rooted);
	ActivationBlockedTags.AddTag(LarchTags::State_Dashing);
	bReplicateInputDirectly = true;
}

bool ULarchAbility_Guard::CanActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayTagContainer* SourceTags, const FGameplayTagContainer* TargetTags, FGameplayTagContainer* OptionalRelevantTags) const
{
	const ALarchCharacter* Fighter = GetLarchCharacterFrom(ActorInfo);
	return Super::CanActivateAbility(Handle, ActorInfo, SourceTags, TargetTags, OptionalRelevantTags) && Fighter && Fighter->GetPieces()->NumHeld() > 0;
}

void ULarchAbility_Guard::ActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, const FGameplayEventData* TriggerEventData)
{
	ALarchCharacter* Fighter = GetLarchCharacter();
	if (!Fighter || !CommitAbility(Handle, ActorInfo, ActivationInfo))
	{
		EndAbility(Handle, ActorInfo, ActivationInfo, true, true);
		return;
	}
	if (IsLocal())
	{
		Fighter->GetLarchMovement()->SetPace(ELarchPace::Guarding);
	}
	Fighter->PlayAct(ELarchAct::Guard);
}

void ULarchAbility_Guard::InputReleased(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo)
{
	EndSelf(false);
}

void ULarchAbility_Guard::EndAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, bool bReplicateEndAbility, bool bWasCancelled)
{
	if (IsEndAbilityValid(Handle, ActorInfo))
	{
		if (ALarchCharacter* Fighter = GetLarchCharacterFrom(ActorInfo))
		{
			if (ActorInfo->IsLocallyControlled())
			{
				Fighter->GetLarchMovement()->SetPace(ELarchPace::Normal);
			}
			if (!bWasCancelled)
			{
				Fighter->PlayAct(ELarchAct::None);
			}
		}
	}
	Super::EndAbility(Handle, ActorInfo, ActivationInfo, bReplicateEndAbility, bWasCancelled);
}

// ------------------------------------------------------------------------------------------------
// Dash
// ------------------------------------------------------------------------------------------------

ULarchAbility_Dash::ULarchAbility_Dash()
{
	MoveRowName = TEXT("Dash");
	SetAssetTags(FGameplayTagContainer(LarchTags::Ability_Dash.GetTag()));
	ActivationOwnedTags.AddTag(LarchTags::State_Dashing);
	ActivationBlockedTags.AddTag(LarchTags::State_Rooted);
	CancelAbilitiesWithTag.AddTag(LarchTags::Ability_Guard);
	CancelAbilitiesWithTag.AddTag(LarchTags::Ability_Attack);
	ActivationGroup = LarchTags::Ability_Dash;
}

float ULarchAbility_Dash::GetMinReactivationInterval(const FGameplayAbilityActorInfo* ActorInfo) const
{
	return GetMoveRow(ActorInfo).ActiveTime;
}

void ULarchAbility_Dash::ActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, const FGameplayEventData* TriggerEventData)
{
	bStarted = false;
	const ALarchCharacter* Fighter = GetLarchCharacter();
	if (!Fighter || !CommitAbility(Handle, ActorInfo, ActivationInfo))
	{
		EndAbility(Handle, ActorInfo, ActivationInfo, true, true);
		return;
	}
	MarkActivated();
	if (IsLocal())
	{
		// Where the player pushes, or straight ahead.
		FVector Direction = Fighter->GetLastMovementInputVector().GetSafeNormal2D();
		if (Direction.IsNearlyZero())
		{
			Direction = Fighter->GetActorForwardVector().GetSafeNormal2D();
		}
		SendTargetDataToServer(PackAim(Fighter->GetActorLocation(), Direction));
		StartDash(Direction);
		return;
	}
	ListenForClientTargetData();
	if (!bStarted && IsActive())
	{
		After(0.25f, &ULarchAbility_Dash::OnDirectionIsLate);
	}
}

void ULarchAbility_Dash::OnClientTargetData(const FGameplayAbilityTargetDataHandle& Data)
{
	const ALarchCharacter* Fighter = GetLarchCharacter();
	if (bStarted || !Fighter)
	{
		return;
	}
	const FLarchTargetData_Aim* Aim = LarchTargetData::GetFirst<FLarchTargetData_Aim>(Data);
	FVector Direction = Aim ? FVector(Aim->Direction) : FVector::ZeroVector;
	Direction = Direction.ContainsNaN() ? FVector::ZeroVector : Direction.GetSafeNormal2D();
	StartDash(Direction.IsNearlyZero() ? Fighter->GetActorForwardVector() : Direction);
}

void ULarchAbility_Dash::StartDash(const FVector& Direction)
{
	ALarchCharacter* Fighter = GetLarchCharacter();
	if (!Fighter)
	{
		EndSelf(true);
		return;
	}
	bStarted = true;
	Fighter->PlayAct(ELarchAct::Dash, Fighter->DirectionVariant(Direction));

	const FLarchMoveRow& Row = GetMoveRow();
	const float Duration = FMath::Max(Row.ActiveTime, 0.05f);
	UAbilityTask_ApplyRootMotionConstantForce* Task = UAbilityTask_ApplyRootMotionConstantForce::ApplyRootMotionConstantForce(this, TEXT("Dash"), Direction, Row.MaxRange / Duration, Duration,
		false, nullptr, ERootMotionFinishVelocityMode::ClampVelocity, FVector::ZeroVector, Fighter->GetCharacterMovement()->GetMaxSpeed(), false);
	Task->OnFinish.AddDynamic(this, &ULarchAbility_Dash::OnDashFinished);
	Task->ReadyForActivation();
}

void ULarchAbility_Dash::OnDashFinished()
{
	EndSelf(false);
}

void ULarchAbility_Dash::OnDirectionIsLate()
{
	if (!bStarted)
	{
		EndSelf(true);
	}
}

// ------------------------------------------------------------------------------------------------
// Point, line and triangle
// ------------------------------------------------------------------------------------------------

ULarchAbility_Shape::ULarchAbility_Shape()
{
	MoveRowName = TEXT("Point");
	SetAssetTags(FGameplayTagContainer(LarchTags::Ability_Attack.GetTag()));
	ActivationOwnedTags.AddTag(LarchTags::State_Attacking);
	ActivationOwnedTags.AddTag(LarchTags::State_Committed);
	ActivationBlockedTags.AddTag(LarchTags::State_Rooted);
	CancelAbilitiesWithTag.AddTag(LarchTags::Ability_Attack);
	CancelAbilitiesWithTag.AddTag(LarchTags::Ability_Guard);
}

bool ULarchAbility_Shape::Choose(const ALarchCharacter* Fighter, const FVector& Look, ELarchZoneKind& OutKind, TArray<ALarchPiece*>& OutPieces)
{
	OutPieces.Reset();
	const ULarchPieceSet* Set = Fighter ? Fighter->GetPieces() : nullptr;
	const UAbilitySystemComponent* ASC = Fighter ? Fighter->GetAbilitySystemComponent() : nullptr;
	if (!Set || !ASC)
	{
		return false;
	}
	const TArray<ALarchPiece*> Lodged = Set->GetLodged();

	const FLarchMoveRow& Triangle = ULarchMoveLibrary::Get(Fighter, TEXT("Triangle"));
	if (Lodged.Num() == 3 && ASC->GetNumericAttribute(ULarchAttributeSet::GetChargeAttribute()) >= 99.5f
		&& LarchRules::IsUsableTriangle(Lodged[0]->GetRestPlace(), Lodged[1]->GetRestPlace(), Lodged[2]->GetRestPlace(), Triangle.MinRange, Triangle.MaxRange))
	{
		OutKind = ELarchZoneKind::Triangle;
		OutPieces = Lodged;
		return true;
	}

	// The line: of all pairs that are neither too close nor too far apart, the one the fighter looks at.
	const FLarchMoveRow& Line = ULarchMoveLibrary::Get(Fighter, TEXT("Line"));
	const FVector Eye = Fighter->GetPawnViewLocation();
	double BestScore = -2.0;
	for (int32 First = 0; First < Lodged.Num(); ++First)
	{
		for (int32 Second = First + 1; Second < Lodged.Num(); ++Second)
		{
			const FVector A = Lodged[First]->GetRestPlace();
			const FVector B = Lodged[Second]->GetRestPlace();
			const double Length = FVector::Dist2D(A, B);
			const double Score = FVector::DotProduct(((A + B) * 0.5 - Eye).GetSafeNormal(), Look);
			if (Length >= Line.MinRange && Length <= Line.MaxRange && Score > BestScore)
			{
				BestScore = Score;
				OutKind = ELarchZoneKind::Strip;
				OutPieces = { Lodged[First], Lodged[Second] };
			}
		}
	}
	if (OutPieces.Num() == 2)
	{
		return true;
	}

	if (ALarchPiece* One = Set->FindLodgedByView(Eye, Look, ULarchMoveLibrary::Get(Fighter, TEXT("Point")).MaxRange))
	{
		OutKind = ELarchZoneKind::Circle;
		OutPieces = { One };
		return One->GetRestRadius() > 30.f; // cold coal has nothing left to give
	}
	return false;
}

bool ULarchAbility_Shape::CanActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayTagContainer* SourceTags, const FGameplayTagContainer* TargetTags, FGameplayTagContainer* OptionalRelevantTags) const
{
	const ALarchCharacter* Fighter = GetLarchCharacterFrom(ActorInfo);
	ELarchZoneKind Unused;
	TArray<ALarchPiece*> Used;
	return Super::CanActivateAbility(Handle, ActorInfo, SourceTags, TargetTags, OptionalRelevantTags) && !IsBusyLocally(ActorInfo)
		&& Fighter && Choose(Fighter, Fighter->GetBaseAimRotation().Vector(), Unused, Used);
}

void ULarchAbility_Shape::ActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, const FGameplayEventData* TriggerEventData)
{
	ALarchCharacter* Fighter = GetLarchCharacter();
	TArray<ALarchPiece*> Used;
	Triangle = nullptr;
	TrianglePieces.Reset();
	if (!Choose(Fighter, Fighter ? Fighter->GetBaseAimRotation().Vector() : FVector::ForwardVector, Kind, Used))
	{
		EndAbility(Handle, ActorInfo, ActivationInfo, true, true);
		return;
	}

	const bool bTriangle = Kind == ELarchZoneKind::Triangle;
	MoveRowName = bTriangle ? TEXT("Triangle") : Kind == ELarchZoneKind::Strip ? TEXT("Line") : TEXT("Point");
	if (!Begin(bTriangle ? ELarchAct::Triangle : Kind == ELarchZoneKind::Strip ? ELarchAct::Line : ELarchAct::Point, 0, GetMoveRow().StartupTime, bTriangle ? ELarchPace::Rooted : ELarchPace::Slowed))
	{
		return;
	}
	if (bTriangle && IsServer())
	{
		// Its warning is the wind-up itself. Whoever hits the caller meanwhile saves everybody inside.
		TArray<FVector> Corners;
		for (ALarchPiece* Piece : Used)
		{
			Corners.Add(Piece->GetRestPlace());
			Piece->PinFor(GetMoveRow().WarnTime + 0.4f);
			TrianglePieces.Add(Piece);
		}
		Triangle = ALarchZone::Place(Fighter, ELarchZoneKind::Triangle, Corners, 0.f, MoveRowName);
	}
}

void ULarchAbility_Shape::ServerRelease(const FVector& Place, const FVector& Look)
{
	ALarchCharacter* Fighter = GetLarchCharacter();
	if (!Fighter)
	{
		return;
	}
	if (Kind == ELarchZoneKind::Triangle)
	{
		Fighter->GetLarchAbilitySystemComponent()->SetNumericAttributeBase(ULarchAttributeSet::GetChargeAttribute(), 0.f);
		for (const TWeakObjectPtr<ALarchPiece>& Piece : TrianglePieces)
		{
			if (Piece.IsValid())
			{
				Piece->Break(false);
			}
		}
		TrianglePieces.Reset();
		Triangle = nullptr; // it ends by itself now
		return;
	}

	// The choice is made again: a piece may have been broken during the wind-up.
	ELarchZoneKind NowKind;
	TArray<ALarchPiece*> Used;
	if (!Choose(Fighter, Look, NowKind, Used) || NowKind != Kind)
	{
		return;
	}
	const FLarchMoveRow& Row = GetMoveRow();
	if (Kind == ELarchZoneKind::Circle)
	{
		ALarchPiece* Piece = Used[0];
		const float Radius = FMath::Max(Piece->GetRestRadius(), 120.f);
		ALarchZone::Place(Fighter, Kind, { Piece->GetRestPlace() }, Radius, MoveRowName);
		Piece->PinFor(Row.WarnTime + 0.1f);
		// Used up when it strikes. The timer belongs to the piece, because this ability is over by then.
		FTimerHandle Handle;
		GetWorld()->GetTimerManager().SetTimer(Handle, FTimerDelegate::CreateWeakLambda(Piece, [Piece]()
		{
			if (Piece->IsLodged())
			{
				Piece->Break(false);
			}
		}), FMath::Max(Row.WarnTime, 0.01f), false);
	}
	else
	{
		ALarchZone::Place(Fighter, Kind, { Used[0]->GetRestPlace(), Used[1]->GetRestPlace() }, Row.Radius, MoveRowName);
		for (ALarchPiece* Piece : Used)
		{
			Piece->PinFor(Row.WarnTime + Row.ActiveTime);
		}
	}
}

void ULarchAbility_Shape::EndAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, bool bReplicateEndAbility, bool bWasCancelled)
{
	if (IsEndAbilityValid(Handle, ActorInfo) && bWasCancelled)
	{
		if (Triangle.IsValid())
		{
			Triangle->Destroy();
		}
		for (const TWeakObjectPtr<ALarchPiece>& Piece : TrianglePieces)
		{
			if (Piece.IsValid())
			{
				Piece->PinFor(0.f);
			}
		}
	}
	Triangle = nullptr;
	TrianglePieces.Reset();
	Super::EndAbility(Handle, ActorInfo, ActivationInfo, bReplicateEndAbility, bWasCancelled);
}
