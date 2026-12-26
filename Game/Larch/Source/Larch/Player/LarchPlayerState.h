#pragma once

#include "CoreMinimal.h"
#include "AbilitySystemInterface.h"
#include "GameFramework/PlayerState.h"
#include "LarchPlayerState.generated.h"

class ULarchAbilitySystemComponent;
class ULarchAttributeSet;

/**
 * Holds the ability system and the attributes. They live here, not on the character, so they
 * survive when a character is replaced between rounds.
 */
UCLASS()
class LARCH_API ALarchPlayerState : public APlayerState, public IAbilitySystemInterface
{
	GENERATED_BODY()

public:
	ALarchPlayerState();

	virtual UAbilitySystemComponent* GetAbilitySystemComponent() const override;
	ULarchAbilitySystemComponent* GetLarchAbilitySystemComponent() const { return AbilitySystemComponent; }
	ULarchAttributeSet* GetAttributeSet() const { return AttributeSet; }

private:
	UPROPERTY(VisibleAnywhere, Category = "Abilities")
	TObjectPtr<ULarchAbilitySystemComponent> AbilitySystemComponent;

	UPROPERTY(VisibleAnywhere, Category = "Abilities")
	TObjectPtr<ULarchAttributeSet> AttributeSet;
};
