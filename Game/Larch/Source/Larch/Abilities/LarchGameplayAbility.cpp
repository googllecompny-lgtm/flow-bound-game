#include "Abilities/LarchGameplayAbility.h"
#include "Abilities/LarchAbilitySystemComponent.h"
#include "Abilities/LarchAttributeSet.h"
#include "Abilities/LarchGameplayEffects.h"
#include "AbilitySystemComponent.h"
#include "Character/LarchCharacter.h"
#include "Combat/LarchMoveData.h"
#include "Engine/World.h"
#include "LarchGameplayTags.h"
#include "TimerManager.h"

ULarchGameplayAbility::ULarchGameplayAbility()
{
	InstancingPolicy = EGameplayAbilityInstancingPolicy::InstancedPerActor;
	NetExecutionPolicy = EGameplayAbilityNetExecutionPolicy::LocalPredicted;

	// The owning machine finishes a move a little before the server does. With this on, the server
	// ends its old copy and starts the new one when the next activation arrives, instead of refusing
	// it. GetMinReactivationInterval stops a modified client from abusing that.
	bRetriggerInstancedAbility = true;

	// A player's machine may ask to start a move, but only the server ends the server's copy.
	// Each machine ends its own copy on its own clock, so nothing depends on end requests.
	NetSecurityPolicy = EGameplayAbilityNetSecurityPolicy::ServerOnlyTermination;

	ActivationBlockedTags.AddTag(LarchTags::State_Stunned);
	ActivationBlockedTags.AddTag(LarchTags::State_KnockedOut);
	ActivationBlockedTags.AddTag(LarchTags::State_Frozen);
}

bool ULarchGameplayAbility::CanActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayTagContainer* SourceTags, const FGameplayTagContainer* TargetTags, FGameplayTagContainer* OptionalRelevantTags) const
{
	if (!Super::CanActivateAbility(Handle, ActorInfo, SourceTags, TargetTags, OptionalRelevantTags))
	{
		return false;
	}

	// Server-side rate limit for remote players, shared by every ability in the same group.
	if (ActivationGroup.IsValid() && ActorInfo && ActorInfo->IsNetAuthority() && !ActorInfo->IsLocallyControlled())
	{
		const ULarchAbilitySystemComponent* LarchASC = Cast<ULarchAbilitySystemComponent>(ActorInfo->AbilitySystemComponent.Get());
		if (LarchASC && LarchASC->IsGroupBusy(ActivationGroup, ServerReactivationTolerance))
		{
			return false;
		}
	}

	return true;
}

bool ULarchGameplayAbility::CheckCost(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, FGameplayTagContainer* OptionalRelevantTags) const
{
	const float Cost = MoveRowName.IsNone() ? 0.f : GetMoveRow(ActorInfo).DashCost; // being hit has no row
	if (Cost <= 0.f)
	{
		return true;
	}
	const UAbilitySystemComponent* ASC = ActorInfo ? ActorInfo->AbilitySystemComponent.Get() : nullptr;
	return ASC && ASC->GetNumericAttribute(ULarchAttributeSet::GetDashChargesAttribute()) >= Cost - 0.02f; // regeneration arrives in small steps
}

void ULarchGameplayAbility::ApplyCost(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo) const
{
	const float Cost = MoveRowName.IsNone() ? 0.f : GetMoveRow(ActorInfo).DashCost; // being hit has no row
	if (Cost <= 0.f)
	{
		return;
	}
	const FGameplayEffectSpecHandle CostSpec = MakeOutgoingGameplayEffectSpec(Handle, ActorInfo, ActivationInfo, ULarchGE_DashCost::StaticClass(), 1.f);
	if (CostSpec.IsValid())
	{
		CostSpec.Data->SetSetByCallerMagnitude(LarchTags::Data_DashCost.GetTag(), -Cost);
		ApplyGameplayEffectSpecToOwner(Handle, ActorInfo, ActivationInfo, CostSpec);
	}
}

void ULarchGameplayAbility::EndAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, bool bReplicateEndAbility, bool bWasCancelled)
{
	if (IsEndAbilityValid(Handle, ActorInfo))
	{
		UAbilitySystemComponent* ASC = ActorInfo ? ActorInfo->AbilitySystemComponent.Get() : nullptr;

		if (TargetDataDelegateHandle.IsValid())
		{
			if (ASC)
			{
				const FPredictionKey ActivationKey = ActivationInfo.GetActivationPredictionKey();
				ASC->AbilityTargetDataSetDelegate(Handle, ActivationKey).Remove(TargetDataDelegateHandle);
				ASC->ConsumeClientReplicatedTargetData(Handle, ActivationKey);
			}
			TargetDataDelegateHandle.Reset();
		}

		// A move that was cut short (by a hit, a knockout or another move) must not keep its group
		// busy, or the server would refuse the player's next legitimate press.
		if (bWasCancelled && ActivationGroup.IsValid() && ActorInfo && ActorInfo->IsNetAuthority())
		{
			if (ULarchAbilitySystemComponent* LarchASC = Cast<ULarchAbilitySystemComponent>(ASC))
			{
				LarchASC->ClearGroupUse(ActivationGroup);
			}
		}
	}

	Super::EndAbility(Handle, ActorInfo, ActivationInfo, bReplicateEndAbility, bWasCancelled);
}

const FLarchMoveRow& ULarchGameplayAbility::GetMoveRow(const FGameplayAbilityActorInfo* ActorInfo) const
{
	const FGameplayAbilityActorInfo* Info = ActorInfo ? ActorInfo : GetCurrentActorInfo();
	return ULarchMoveLibrary::Get(Info ? Info->AbilitySystemComponent.Get() : nullptr, MoveRowName);
}

ALarchCharacter* ULarchGameplayAbility::GetLarchCharacter() const
{
	return Cast<ALarchCharacter>(GetAvatarActorFromActorInfo());
}

ALarchCharacter* ULarchGameplayAbility::GetLarchCharacterFrom(const FGameplayAbilityActorInfo* ActorInfo)
{
	return ActorInfo ? Cast<ALarchCharacter>(ActorInfo->AvatarActor.Get()) : nullptr;
}

bool ULarchGameplayAbility::IsServer() const
{
	return CurrentActorInfo && CurrentActorInfo->IsNetAuthority();
}

bool ULarchGameplayAbility::IsLocal() const
{
	return CurrentActorInfo && CurrentActorInfo->IsLocallyControlled();
}

void ULarchGameplayAbility::After(float Seconds, void (ULarchGameplayAbility::*Function)())
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	FTimerHandle Handle;
	World->GetTimerManager().SetTimer(Handle, FTimerDelegate::CreateWeakLambda(this, [this, Function, Use = UseCount]()
	{
		if (IsActive() && Use == UseCount)
		{
			(this->*Function)();
		}
	}), FMath::Max(Seconds, 0.001f), false);
}

void ULarchGameplayAbility::PreActivate(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, FOnGameplayAbilityEnded::FDelegate* OnGameplayAbilityEndedDelegate, const FGameplayEventData* TriggerEventData)
{
	// The server ends its own copy before it starts a move again. A client is simply told "start".
	// If the client's previous copy is still running, it would be started twice and ended once,
	// which leaves the ability's tags (for example State.Stunned) stuck on that machine for good.
	// So end the old copy first. On the server this finds nothing to do.
	if (IsActive())
	{
		EndAbility(CurrentSpecHandle, CurrentActorInfo, CurrentActivationInfo, false, true);
	}

	++UseCount;
	Super::PreActivate(Handle, ActorInfo, ActivationInfo, OnGameplayAbilityEndedDelegate, TriggerEventData);
}

void ULarchGameplayAbility::MarkActivated()
{
	if (!ActivationGroup.IsValid() || !CurrentActorInfo || !CurrentActorInfo->IsNetAuthority())
	{
		return;
	}

	if (ULarchAbilitySystemComponent* LarchASC = Cast<ULarchAbilitySystemComponent>(CurrentActorInfo->AbilitySystemComponent.Get()))
	{
		LarchASC->NoteGroupUse(ActivationGroup, GetMinReactivationInterval(CurrentActorInfo));
	}
}

void ULarchGameplayAbility::EndSelf(bool bWasCancelled)
{
	if (IsActive())
	{
		// Not replicated: the other machine runs the same timers and ends its own copy.
		EndAbility(CurrentSpecHandle, CurrentActorInfo, CurrentActivationInfo, false, bWasCancelled);
	}
}

void ULarchGameplayAbility::SendTargetDataToServer(const FGameplayAbilityTargetDataHandle& Data)
{
	UAbilitySystemComponent* ASC = GetAbilitySystemComponentFromActorInfo();
	if (!ASC || !CurrentActorInfo)
	{
		return;
	}

	if (CurrentActorInfo->IsLocallyControlled() && !CurrentActorInfo->IsNetAuthority())
	{
		// A new prediction key for this message, tied to the ability's activation.
		FScopedPredictionWindow ScopedPrediction(ASC, true);
		ASC->CallServerSetReplicatedTargetData(CurrentSpecHandle, CurrentActivationInfo.GetActivationPredictionKey(), Data, FGameplayTag(), ASC->ScopedPredictionKey);
	}
}

void ULarchGameplayAbility::ListenForClientTargetData()
{
	UAbilitySystemComponent* ASC = GetAbilitySystemComponentFromActorInfo();
	if (!ASC || !CurrentActorInfo || !CurrentActorInfo->IsNetAuthority() || CurrentActorInfo->IsLocallyControlled())
	{
		return;
	}

	const FPredictionKey ActivationKey = CurrentActivationInfo.GetActivationPredictionKey();
	TargetDataDelegateHandle = ASC->AbilityTargetDataSetDelegate(CurrentSpecHandle, ActivationKey).AddUObject(this, &ULarchGameplayAbility::HandleTargetDataSet);

	// In case the data reached the server before this ability started listening.
	ASC->CallReplicatedTargetDataDelegatesIfSet(CurrentSpecHandle, ActivationKey);
}

void ULarchGameplayAbility::HandleTargetDataSet(const FGameplayAbilityTargetDataHandle& Data, FGameplayTag ApplicationTag)
{
	// Copy first: consuming clears the component's stored copy, which Data may refer to.
	const FGameplayAbilityTargetDataHandle LocalData = Data;

	if (UAbilitySystemComponent* ASC = GetAbilitySystemComponentFromActorInfo())
	{
		ASC->ConsumeClientReplicatedTargetData(CurrentSpecHandle, CurrentActivationInfo.GetActivationPredictionKey());
	}

	if (IsActive())
	{
		OnClientTargetData(LocalData);
	}
}
