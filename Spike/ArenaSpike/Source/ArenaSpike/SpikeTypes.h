#pragma once

#include "CoreMinimal.h"
#include "Engine/EngineTypes.h"
#include "SpikeTypes.generated.h"

/**
 * Input IDs for granted abilities. The ability system matches a button to an ability by this number,
 * and it is what lets the server hear the release of a button as well as the press.
 */
UENUM(BlueprintType)
enum class ESpikeAbilityInputID : uint8
{
	None,
	Confirm,
	Cancel,
	LightAttack,
	HeavyAttack,
	Dash
};

/** Object channel for projectiles. Declared in Config/DefaultEngine.ini as "Projectile". */
#define SPIKE_ECC_Projectile ECC_GameTraceChannel1

/** Object channel reserved for element walls (not used by the spike yet). Declared as "ElementWall". */
#define SPIKE_ECC_ElementWall ECC_GameTraceChannel2
