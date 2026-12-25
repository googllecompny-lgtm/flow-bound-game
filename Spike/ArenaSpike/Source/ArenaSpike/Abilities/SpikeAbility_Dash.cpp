#include "Abilities/SpikeAbility_Dash.h"
#include "Abilities/Tasks/AbilityTask_ApplyRootMotionConstantForce.h"
#include "Abilities/Tasks/AbilityTask_WaitDelay.h"
#include "Character/SpikeCharacter.h"
#include "Combat/SpikeMoveData.h"
#include "Combat/SpikeTargetData.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/RootMotionSource.h"
#include "SpikeGameplayTags.h"

USpikeAbility_Dash::USpikeAbility_Dash()
{
	MoveRowName = TEXT("Dash");

	SetAssetTags(FGameplayTagContainer(SpikeTags::Ability_Dash.GetTag()));
	ActivationOwnedTags.AddTag(SpikeTags::State_Dashing);
	ActivationGroup = SpikeTags::Ability_Dash;
}

float USpikeAbility_Dash::GetMinReactivationInterval(const FGameplayAbilityActorInfo* ActorInfo) const
{
	const FSpikeMoveRow* Row = GetMoveRow(ActorInfo);
	return Row ? Row->DashDuration : 0.f;
}

void USpikeAbility_Dash::ActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, const FGameplayEventData* TriggerEventData)
{
	bDashStarted = false;

	const FSpikeMoveRow* Row = GetMoveRow(ActorInfo);
	if (!Row || !GetSpikeCharacter() || !CommitAbility(Handle, ActorInfo, ActivationInfo))
	{
		EndAbility(Handle, ActorInfo, ActivationInfo, true, true);
		return;
	}

	MarkActivated();

	if (ActorInfo->IsLocallyControlled())
	{
		// Owning player, listen-server host or bot: choose the direction here.
		const FVector Direction = ChooseLocalDirection();

		FGameplayAbilityTargetDataHandle Data;
		FSpikeTargetData_Aim* Aim = new FSpikeTargetData_Aim();
		Aim->Origin = GetSpikeCharacter()->GetActorLocation();
		Aim->Direction = Direction;
		Data.Add(Aim);
		SendTargetDataToServer(Data);

		StartDash(Direction);
	}
	else
	{
		// Server, for a remote player: wait for the direction, but not for long.
		ListenForClientTargetData();

		if (!bDashStarted && IsActive())
		{
			UAbilityTask_WaitDelay* WaitTask = UAbilityTask_WaitDelay::WaitDelay(this, DirectionWaitSeconds);
			WaitTask->OnFinish.AddDynamic(this, &USpikeAbility_Dash::OnDirectionWaitElapsed);
			WaitTask->ReadyForActivation();
		}
	}
}

void USpikeAbility_Dash::OnClientTargetData(const FGameplayAbilityTargetDataHandle& Data)
{
	if (bDashStarted)
	{
		return;
	}

	const ASpikeCharacter* Character = GetSpikeCharacter();
	if (!Character)
	{
		EndSelf(true);
		return;
	}

	// The direction is a claim. Keep only its horizontal part, and fall back to facing if it is unusable.
	FVector Direction = Character->GetActorForwardVector();
	if (const FSpikeTargetData_Aim* Aim = SpikeTargetData::GetFirst<FSpikeTargetData_Aim>(Data))
	{
		FVector Claimed = Aim->Direction;
		Claimed.Z = 0.0;
		if (!Claimed.ContainsNaN() && Claimed.Normalize())
		{
			Direction = Claimed;
		}
	}

	StartDash(Direction);
}

FVector USpikeAbility_Dash::ChooseLocalDirection() const
{
	const ASpikeCharacter* Character = GetSpikeCharacter();
	if (!Character)
	{
		return FVector::ForwardVector;
	}

	FVector Direction = Character->GetLastMovementInputVector();
	Direction.Z = 0.0;
	if (!Direction.Normalize())
	{
		Direction = Character->GetActorForwardVector();
		Direction.Z = 0.0;
		Direction.Normalize();
	}
	return Direction;
}

void USpikeAbility_Dash::StartDash(const FVector& Direction)
{
	const FSpikeMoveRow* Row = GetMoveRow();
	const ASpikeCharacter* Character = GetSpikeCharacter();
	if (!Row || !Character)
	{
		EndSelf(true);
		return;
	}

	bDashStarted = true;

	const float Duration = FMath::Max(Row->DashDuration, 0.05f);
	const float Speed = Row->DashDistance / Duration;

	// When the dash ends, hand back to normal movement at no more than walking speed.
	const float SpeedAfterDash = Character->GetCharacterMovement() ? Character->GetCharacterMovement()->GetMaxSpeed() : 600.f;

	UAbilityTask_ApplyRootMotionConstantForce* DashTask = UAbilityTask_ApplyRootMotionConstantForce::ApplyRootMotionConstantForce(
		this,
		TEXT("Dash"),
		Direction,
		Speed,
		Duration,
		false,                                        // not additive: the dash replaces normal movement
		nullptr,                                      // constant strength
		ERootMotionFinishVelocityMode::ClampVelocity,
		FVector::ZeroVector,
		SpeedAfterDash,
		false);                                       // no gravity: an air dash stays level
	DashTask->OnFinish.AddDynamic(this, &USpikeAbility_Dash::OnDashFinished);
	DashTask->ReadyForActivation();
}

void USpikeAbility_Dash::OnDashFinished()
{
	EndSelf(false);
}

void USpikeAbility_Dash::OnDirectionWaitElapsed()
{
	if (!bDashStarted)
	{
		EndSelf(true);
	}
}
