#pragma once

#include "CoreMinimal.h"
#include "AbilitySystemInterface.h"
#include "GameFramework/PlayerState.h"
#include "SpikePlayerState.generated.h"

class USpikeAbilitySystemComponent;
class USpikeAttributeSet;

/**
 * Holds the ability system and the attributes. They live here, not on the character, so they
 * survive when a character is replaced between rounds.
 */
UCLASS()
class ARENASPIKE_API ASpikePlayerState : public APlayerState, public IAbilitySystemInterface
{
	GENERATED_BODY()

public:
	ASpikePlayerState();

	virtual UAbilitySystemComponent* GetAbilitySystemComponent() const override;
	USpikeAbilitySystemComponent* GetSpikeAbilitySystemComponent() const { return AbilitySystemComponent; }
	USpikeAttributeSet* GetAttributeSet() const { return AttributeSet; }

private:
	UPROPERTY(VisibleAnywhere, Category = "Abilities")
	TObjectPtr<USpikeAbilitySystemComponent> AbilitySystemComponent;

	UPROPERTY(VisibleAnywhere, Category = "Abilities")
	TObjectPtr<USpikeAttributeSet> AttributeSet;
};
