#include "Abilities/SpikeAbility_HitReact.h"
#include "Abilities/Tasks/AbilityTask_ApplyRootMotionConstantForce.h"
#include "Abilities/Tasks/AbilityTask_WaitDelay.h"
#include "Combat/SpikeTargetData.h"
#include "GameFramework/RootMotionSource.h"
#include "SpikeGameplayTags.h"

USpikeAbility_HitReact::USpikeAbility_HitReact()
{
	// The server decides hits, so the server starts this and tells the owning machine.
	NetExecutionPolicy = EGameplayAbilityNetExecutionPolicy::ServerInitiated;

	// Only the server may start or end a hit reaction. Without these two lines a modified client
	// could tell the server that its stun is over.
	NetSecurityPolicy = EGameplayAbilityNetSecurityPolicy::ServerOnly;
	bServerRespectsRemoteAbilityCancellation = false;

	SetAssetTags(FGameplayTagContainer(SpikeTags::Ability_HitReact.GetTag()));
	ActivationOwnedTags.AddTag(SpikeTags::State_Stunned);

	// A stunned character must still be able to be hit again, so undo the base class's block.
	ActivationBlockedTags.Reset();

	// Being hit interrupts whatever the character was doing.
	CancelAbilitiesWithTag.AddTag(SpikeTags::Ability_Attack);
	CancelAbilitiesWithTag.AddTag(SpikeTags::Ability_Dash);

	FAbilityTriggerData Trigger;
	Trigger.TriggerTag = SpikeTags::Event_HitReact;
	Trigger.TriggerSource = EGameplayAbilityTriggerSource::GameplayEvent;
	AbilityTriggers.Add(Trigger);
}

void USpikeAbility_HitReact::ActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, const FGameplayEventData* TriggerEventData)
{
	const FSpikeTargetData_Pushback* Pushback = TriggerEventData ? SpikeTargetData::GetFirst<FSpikeTargetData_Pushback>(TriggerEventData->TargetData) : nullptr;
	if (!Pushback || !CommitAbility(Handle, ActorInfo, ActivationInfo))
	{
		EndAbility(Handle, ActorInfo, ActivationInfo, true, true);
		return;
	}

	const float PushDuration = FMath::Max(Pushback->Duration, 0.f);
	const float TotalTime = FMath::Max3(PushDuration, Pushback->StunTime, 0.05f);

	FVector Direction = Pushback->Direction;
	Direction.Z = 0.0;

	if (Pushback->Distance > 1.f && PushDuration > 0.01f && Direction.Normalize())
	{
		UAbilityTask_ApplyRootMotionConstantForce* PushTask = UAbilityTask_ApplyRootMotionConstantForce::ApplyRootMotionConstantForce(
			this,
			TEXT("Pushback"),
			Direction,
			Pushback->Distance / PushDuration,
			PushDuration,
			false,
			nullptr,
			ERootMotionFinishVelocityMode::SetVelocity,   // stop dead when the slide ends
			FVector::ZeroVector,
			0.f,
			true);                                        // gravity stays on, so a hit in the air still falls
		PushTask->ReadyForActivation();
	}

	UAbilityTask_WaitDelay* StunTask = UAbilityTask_WaitDelay::WaitDelay(this, TotalTime);
	StunTask->OnFinish.AddDynamic(this, &USpikeAbility_HitReact::OnReactionFinished);
	StunTask->ReadyForActivation();
}

void USpikeAbility_HitReact::OnReactionFinished()
{
	// Each machine ends its own copy when its own timer runs out. The server's copy cannot be
	// ended from a client (see the constructor).
	EndSelf(false);
}
