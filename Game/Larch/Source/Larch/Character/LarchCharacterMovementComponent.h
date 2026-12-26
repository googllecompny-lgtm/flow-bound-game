#pragma once

#include "CoreMinimal.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "LarchCharacterMovementComponent.generated.h"

/** How a move changes the walk. Travels with every step a client sends, so client and server slow down on the same step. */
enum class ELarchPace : uint8
{
	Normal,
	/** Winding up a throw. */
	Slowed,
	Guarding,
	/** Feet planted: calling, or closing the triangle. */
	Rooted
};

/**
 * Walking and jumping for a fighter. Speed comes from the MoveSpeed attribute and the pace. Being
 * stunned, frozen or knocked out stops it; those are decided by the server and read from tags.
 */
UCLASS()
class LARCH_API ULarchCharacterMovementComponent : public UCharacterMovementComponent
{
	GENERATED_BODY()

public:
	/** Set by abilities, on the controlling machine and on the server. */
	void SetPace(ELarchPace NewPace) { Pace = NewPace; }
	ELarchPace GetPace() const { return Pace; }

	virtual float GetMaxSpeed() const override;
	virtual float GetMaxAcceleration() const override;
	virtual bool CanAttemptJump() const override;
	virtual void UpdateFromCompressedFlags(uint8 Flags) override;
	virtual bool ClientUpdatePositionAfterServerUpdate() override;
	virtual class FNetworkPredictionData_Client* GetPredictionData_Client() const override;

private:
	bool CannotMove() const;
	const class UAbilitySystemComponent* GetOwnerAbilitySystem() const;

	ELarchPace Pace = ELarchPace::Normal;
};
