#pragma once

#include "CoreMinimal.h"
#include "Abilities/SpikeGameplayAbility.h"
#include "SpikeAbility_Dash.generated.h"

/**
 * A short burst in the direction the player is pushing, or forward with no input.
 *
 * The movement is a root-motion source, which the Character Movement Component predicts on the
 * owning machine and replays on the server. The owning machine picks the direction and sends it
 * as target data, so both machines push the same way.
 */
UCLASS()
class ARENASPIKE_API USpikeAbility_Dash : public USpikeGameplayAbility
{
	GENERATED_BODY()

public:
	USpikeAbility_Dash();

	virtual void ActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, const FGameplayEventData* TriggerEventData) override;

protected:
	virtual float GetMinReactivationInterval(const FGameplayAbilityActorInfo* ActorInfo) const override;
	virtual void OnClientTargetData(const FGameplayAbilityTargetDataHandle& Data) override;

	/** How long the server waits for the remote player's direction before giving up. */
	UPROPERTY(EditDefaultsOnly, Category = "Spike")
	float DirectionWaitSeconds = 0.3f;

private:
	FVector ChooseLocalDirection() const;
	void StartDash(const FVector& Direction);

	UFUNCTION()
	void OnDashFinished();

	UFUNCTION()
	void OnDirectionWaitElapsed();

	bool bDashStarted = false;
};
