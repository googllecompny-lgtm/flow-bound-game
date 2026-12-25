#include "Character/SpikeCharacterMovementComponent.h"
#include "Abilities/SpikeAttributeSet.h"
#include "AbilitySystemComponent.h"
#include "Character/SpikeCharacter.h"
#include "SpikeGameplayTags.h"

const UAbilitySystemComponent* USpikeCharacterMovementComponent::GetOwnerAbilitySystem() const
{
	const ASpikeCharacter* SpikeCharacter = Cast<ASpikeCharacter>(CharacterOwner);
	return SpikeCharacter ? SpikeCharacter->GetAbilitySystemComponent() : nullptr;
}

bool USpikeCharacterMovementComponent::IsStunned() const
{
	const UAbilitySystemComponent* ASC = GetOwnerAbilitySystem();
	return ASC && ASC->HasMatchingGameplayTag(SpikeTags::State_Stunned);
}

float USpikeCharacterMovementComponent::GetMaxSpeed() const
{
	const UAbilitySystemComponent* ASC = GetOwnerAbilitySystem();
	if (!ASC)
	{
		// The ability system is not linked yet (first moments after spawning).
		return Super::GetMaxSpeed();
	}

	if (ASC->HasMatchingGameplayTag(SpikeTags::State_Stunned))
	{
		return 0.f;
	}

	if (MovementMode == MOVE_Walking || MovementMode == MOVE_NavWalking || MovementMode == MOVE_Falling)
	{
		const float MoveSpeed = ASC->GetNumericAttribute(USpikeAttributeSet::GetMoveSpeedAttribute());
		if (MoveSpeed > 0.f)
		{
			return MoveSpeed;
		}
	}

	return Super::GetMaxSpeed();
}

float USpikeCharacterMovementComponent::GetMaxAcceleration() const
{
	return IsStunned() ? 0.f : Super::GetMaxAcceleration();
}

bool USpikeCharacterMovementComponent::CanAttemptJump() const
{
	return !IsStunned() && Super::CanAttemptJump();
}
