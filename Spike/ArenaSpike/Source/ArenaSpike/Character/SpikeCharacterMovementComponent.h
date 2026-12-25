#pragma once

#include "CoreMinimal.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "SpikeCharacterMovementComponent.generated.h"

class UAbilitySystemComponent;

/**
 * Movement that listens to the ability system.
 *
 * Speed comes from the MoveSpeed attribute, so a slow or haste effect changes it on the server and
 * on the owning machine alike. Hit-stun (State.Stunned) stops walking and jumping here, because a
 * tag that only blocks abilities would leave a stunned player free to walk and jump.
 */
UCLASS()
class ARENASPIKE_API USpikeCharacterMovementComponent : public UCharacterMovementComponent
{
	GENERATED_BODY()

public:
	virtual float GetMaxSpeed() const override;
	virtual float GetMaxAcceleration() const override;
	virtual bool CanAttemptJump() const override;

private:
	const UAbilitySystemComponent* GetOwnerAbilitySystem() const;
	bool IsStunned() const;
};
