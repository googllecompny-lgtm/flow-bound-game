#pragma once

#include "CoreMinimal.h"
#include "AbilitySystemInterface.h"
#include "GameFramework/PlayerState.h"
#include "LarchTypes.h"
#include "LarchPlayerState.generated.h"

class ULarchAbilitySystemComponent;
class ULarchAttributeSet;

/** A duellist, player or bot: the ability system, the side, the element and the rounds won. */
UCLASS()
class LARCH_API ALarchPlayerState : public APlayerState, public IAbilitySystemInterface
{
	GENERATED_BODY()

public:
	ALarchPlayerState();

	virtual UAbilitySystemComponent* GetAbilitySystemComponent() const override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	ULarchAbilitySystemComponent* GetLarchAbilitySystemComponent() const { return AbilitySystemComponent; }
	ULarchAttributeSet* GetAttributeSet() const { return AttributeSet; }

	uint8 GetSide() const { return Side; }
	ELarchElement GetElement() const { return Element; }
	int32 GetRoundsWon() const { return RoundsWon; }
	bool WantsRematch() const { return bWantsRematch; }

	// Server only.
	void SetSide(uint8 NewSide) { Side = NewSide; ForceNetUpdate(); }
	void SetElement(ELarchElement NewElement) { Element = NewElement; ForceNetUpdate(); }
	void SetRoundsWon(int32 NewRounds) { RoundsWon = static_cast<uint8>(NewRounds); ForceNetUpdate(); }
	void SetWantsRematch(bool bNew) { bWantsRematch = bNew; ForceNetUpdate(); }

private:
	UPROPERTY(VisibleAnywhere, Category = "Abilities")
	TObjectPtr<ULarchAbilitySystemComponent> AbilitySystemComponent;
	UPROPERTY(VisibleAnywhere, Category = "Abilities")
	TObjectPtr<ULarchAttributeSet> AttributeSet;

	UPROPERTY(Replicated)
	uint8 Side = 0;
	UPROPERTY(Replicated)
	ELarchElement Element = ELarchElement::Burr;
	UPROPERTY(Replicated)
	uint8 RoundsWon = 0;
	UPROPERTY(Replicated)
	bool bWantsRematch = false;
};
