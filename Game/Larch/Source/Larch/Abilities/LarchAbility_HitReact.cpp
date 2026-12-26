#include "Abilities/LarchAbility_HitReact.h"
#include "Abilities/Tasks/AbilityTask_ApplyRootMotionConstantForce.h"
#include "Abilities/Tasks/AbilityTask_WaitDelay.h"
#include "Character/LarchCharacter.h"
#include "Combat/LarchTargetData.h"
#include "GameFramework/RootMotionSource.h"
#include "LarchGameplayTags.h"

ULarchAbility_HitReact::ULarchAbility_HitReact()
{
	// The server decides hits, so the server starts this and tells the owning machine.
	NetExecutionPolicy = EGameplayAbilityNetExecutionPolicy::ServerInitiated;

	// Only the server may start or end a hit reaction. Without these two lines a modified client
	// could tell the server that its stun is over.
	NetSecurityPolicy = EGameplayAbilityNetSecurityPolicy::ServerOnly;
	bServerRespectsRemoteAbilityCancellation = false;

	SetAssetTags(FGameplayTagContainer(LarchTags::Ability_HitReact.GetTag()));
	ActivationOwnedTags.AddTag(LarchTags::State_Stunned);

	// A stunned character must still be able to be hit again, so undo the base class's block.
	ActivationBlockedTags.Reset();

	// Being hit interrupts whatever the character was doing.
	CancelAbilitiesWithTag.AddTag(LarchTags::Ability_Attack);
	CancelAbilitiesWithTag.AddTag(LarchTags::Ability_Dash);
	CancelAbilitiesWithTag.AddTag(LarchTags::Ability_Guard);
	CancelAbilitiesWithTag.AddTag(LarchTags::Ability_Call);

	FAbilityTriggerData Trigger;
	Trigger.TriggerTag = LarchTags::Event_HitReact;
	Trigger.TriggerSource = EGameplayAbilityTriggerSource::GameplayEvent;
	AbilityTriggers.Add(Trigger);
}

void ULarchAbility_HitReact::ActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, const FGameplayEventData* TriggerEventData)
{
	const FLarchTargetData_Pushback* Pushback = TriggerEventData ? LarchTargetData::GetFirst<FLarchTargetData_Pushback>(TriggerEventData->TargetData) : nullptr;
	if (!Pushback || !CommitAbility(Handle, ActorInfo, ActivationInfo))
	{
		EndAbility(Handle, ActorInfo, ActivationInfo, true, true);
		return;
	}

	const float PushDuration = FMath::Max(Pushback->Duration, 0.f);
	const float TotalTime = FMath::Max3(PushDuration, Pushback->StunTime, 0.05f);

	FVector Direction = Pushback->Direction;
	Direction.Z = 0.0;

	if (ALarchCharacter* Fighter = GetLarchCharacter())
	{
		// A blow that travels forwards for the victim hit them in the back.
		static const uint8 From[] = { 1, 0, 3, 2 };
		Fighter->PlayAct(TotalTime >= 0.33f ? ELarchAct::HitHeavy : ELarchAct::HitLight, From[Fighter->DirectionVariant(Direction)]);
	}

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
	StunTask->OnFinish.AddDynamic(this, &ULarchAbility_HitReact::OnReactionFinished);
	StunTask->ReadyForActivation();
}

void ULarchAbility_HitReact::OnReactionFinished()
{
	// Each machine ends its own copy when its own timer runs out. The server's copy cannot be
	// ended from a client (see the constructor).
	EndSelf(false);
}
