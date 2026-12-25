#pragma once

#include "CoreMinimal.h"
#include "GameplayEffect.h"
#include "SpikeGameplayEffects.generated.h"

/**
 * Gameplay effects written in C++ so the spike needs no editor assets.
 * In the real project these become Gameplay Effect assets that designers can edit.
 */

/** Instant. Adds the caller's Data.Damage number to the Damage meta attribute. */
UCLASS()
class ARENASPIKE_API USpikeGE_Damage : public UGameplayEffect
{
	GENERATED_BODY()

public:
	USpikeGE_Damage();
};

/** Instant. Adds the caller's Data.EnergyCost number to Energy. Pass a negative number to spend. */
UCLASS()
class ARENASPIKE_API USpikeGE_EnergyCost : public UGameplayEffect
{
	GENERATED_BODY()

public:
	USpikeGE_EnergyCost();
};

/** Never ends. Gives back a little energy ten times a second. */
UCLASS()
class ARENASPIKE_API USpikeGE_EnergyRegen : public UGameplayEffect
{
	GENERATED_BODY()

public:
	USpikeGE_EnergyRegen();
};
