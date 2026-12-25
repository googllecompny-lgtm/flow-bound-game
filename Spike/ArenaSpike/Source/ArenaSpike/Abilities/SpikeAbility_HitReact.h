#pragma once

#include "CoreMinimal.h"
#include "Abilities/SpikeGameplayAbility.h"
#include "SpikeAbility_HitReact.generated.h"

/**
 * What every character does when hit: slide a fixed distance over a fixed time, and stay stunned.
 *
 * The server starts it with an Event.HitReact gameplay event. Being hit is never predicted, so the
 * hit player's own machine starts moving only when the server's message arrives.
 * While it runs the character has State.Stunned, which blocks abilities and which the movement
 * component reads to stop walking and jumping.
 *
 * Rule for the spike: a new hit replaces a reaction in progress.
 */
UCLASS()
class ARENASPIKE_API USpikeAbility_HitReact : public USpikeGameplayAbility
{
	GENERATED_BODY()

public:
	USpikeAbility_HitReact();

	virtual void ActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, const FGameplayEventData* TriggerEventData) override;

private:
	UFUNCTION()
	void OnReactionFinished();
};
