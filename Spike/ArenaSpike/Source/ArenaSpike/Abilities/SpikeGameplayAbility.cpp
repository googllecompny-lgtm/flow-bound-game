#include "Abilities/SpikeGameplayAbility.h"
#include "Abilities/SpikeAbilitySystemComponent.h"
#include "Abilities/SpikeAttributeSet.h"
#include "Abilities/SpikeGameplayEffects.h"
#include "AbilitySystemComponent.h"
#include "Character/SpikeCharacter.h"
#include "Combat/SpikeMoveData.h"
#include "Engine/World.h"
#include "SpikeGameplayTags.h"

USpikeGameplayAbility::USpikeGameplayAbility()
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

	ActivationBlockedTags.AddTag(SpikeTags::State_Stunned);
}

bool USpikeGameplayAbility::CanActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayTagContainer* SourceTags, const FGameplayTagContainer* TargetTags, FGameplayTagContainer* OptionalRelevantTags) const
{
	if (!Super::CanActivateAbility(Handle, ActorInfo, SourceTags, TargetTags, OptionalRelevantTags))
	{
		return false;
	}

	// Server-side rate limit for remote players, shared by every ability in the same group.
	if (ActivationGroup.IsValid() && ActorInfo && ActorInfo->IsNetAuthority() && !ActorInfo->IsLocallyControlled())
	{
		const USpikeAbilitySystemComponent* SpikeASC = Cast<USpikeAbilitySystemComponent>(ActorInfo->AbilitySystemComponent.Get());
		if (SpikeASC && SpikeASC->IsGroupBusy(ActivationGroup, ServerReactivationTolerance))
		{
			return false;
		}
	}

	return true;
}

bool USpikeGameplayAbility::CheckCost(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, FGameplayTagContainer* OptionalRelevantTags) const
{
	const FSpikeMoveRow* Row = GetMoveRow(ActorInfo);
	if (!Row || Row->EnergyCost <= 0.f)
	{
		return true;
	}

	const UAbilitySystemComponent* ASC = ActorInfo ? ActorInfo->AbilitySystemComponent.Get() : nullptr;
	return ASC && ASC->GetNumericAttribute(USpikeAttributeSet::GetEnergyAttribute()) >= Row->EnergyCost;
}

void USpikeGameplayAbility::ApplyCost(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo) const
{
	const FSpikeMoveRow* Row = GetMoveRow(ActorInfo);
	if (!Row || Row->EnergyCost <= 0.f)
	{
		return;
	}

	const FGameplayEffectSpecHandle CostSpec = MakeOutgoingGameplayEffectSpec(Handle, ActorInfo, ActivationInfo, USpikeGE_EnergyCost::StaticClass(), 1.f);
	if (CostSpec.IsValid())
	{
		CostSpec.Data->SetSetByCallerMagnitude(SpikeTags::Data_EnergyCost.GetTag(), -Row->EnergyCost);
		ApplyGameplayEffectSpecToOwner(Handle, ActorInfo, ActivationInfo, CostSpec);
	}
}

void USpikeGameplayAbility::EndAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, bool bReplicateEndAbility, bool bWasCancelled)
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
			if (USpikeAbilitySystemComponent* SpikeASC = Cast<USpikeAbilitySystemComponent>(ASC))
			{
				SpikeASC->ClearGroupUse(ActivationGroup);
			}
		}
	}

	Super::EndAbility(Handle, ActorInfo, ActivationInfo, bReplicateEndAbility, bWasCancelled);
}

const FSpikeMoveRow* USpikeGameplayAbility::GetMoveRow(const FGameplayAbilityActorInfo* ActorInfo) const
{
	const FGameplayAbilityActorInfo* Info = ActorInfo ? ActorInfo : GetCurrentActorInfo();
	const UObject* WorldContext = Info ? Info->AbilitySystemComponent.Get() : nullptr;
	return USpikeMoveLibrary::FindMove(WorldContext, MoveRowName);
}

ASpikeCharacter* USpikeGameplayAbility::GetSpikeCharacter() const
{
	return Cast<ASpikeCharacter>(GetAvatarActorFromActorInfo());
}

void USpikeGameplayAbility::PreActivate(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, FOnGameplayAbilityEnded::FDelegate* OnGameplayAbilityEndedDelegate, const FGameplayEventData* TriggerEventData)
{
	// The server ends its own copy before it starts a move again. A client is simply told "start".
	// If the client's previous copy is still running, it would be started twice and ended once,
	// which leaves the ability's tags (for example State.Stunned) stuck on that machine for good.
	// So end the old copy first. On the server this finds nothing to do.
	if (IsActive())
	{
		EndAbility(CurrentSpecHandle, CurrentActorInfo, CurrentActivationInfo, false, true);
	}

	Super::PreActivate(Handle, ActorInfo, ActivationInfo, OnGameplayAbilityEndedDelegate, TriggerEventData);
}

void USpikeGameplayAbility::MarkActivated()
{
	if (!ActivationGroup.IsValid() || !CurrentActorInfo || !CurrentActorInfo->IsNetAuthority())
	{
		return;
	}

	if (USpikeAbilitySystemComponent* SpikeASC = Cast<USpikeAbilitySystemComponent>(CurrentActorInfo->AbilitySystemComponent.Get()))
	{
		SpikeASC->NoteGroupUse(ActivationGroup, GetMinReactivationInterval(CurrentActorInfo));
	}
}

void USpikeGameplayAbility::EndSelf(bool bWasCancelled)
{
	if (IsActive())
	{
		// Not replicated: the other machine runs the same timers and ends its own copy.
		EndAbility(CurrentSpecHandle, CurrentActorInfo, CurrentActivationInfo, false, bWasCancelled);
	}
}

void USpikeGameplayAbility::SendTargetDataToServer(const FGameplayAbilityTargetDataHandle& Data)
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

void USpikeGameplayAbility::ListenForClientTargetData()
{
	UAbilitySystemComponent* ASC = GetAbilitySystemComponentFromActorInfo();
	if (!ASC || !CurrentActorInfo || !CurrentActorInfo->IsNetAuthority() || CurrentActorInfo->IsLocallyControlled())
	{
		return;
	}

	const FPredictionKey ActivationKey = CurrentActivationInfo.GetActivationPredictionKey();
	TargetDataDelegateHandle = ASC->AbilityTargetDataSetDelegate(CurrentSpecHandle, ActivationKey).AddUObject(this, &USpikeGameplayAbility::HandleTargetDataSet);

	// In case the data reached the server before this ability started listening.
	ASC->CallReplicatedTargetDataDelegatesIfSet(CurrentSpecHandle, ActivationKey);
}

void USpikeGameplayAbility::HandleTargetDataSet(const FGameplayAbilityTargetDataHandle& Data, FGameplayTag ApplicationTag)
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
