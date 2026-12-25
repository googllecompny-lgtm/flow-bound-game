#pragma once

#include "CoreMinimal.h"
#include "Engine/EngineTypes.h"
#include "SpikeTypes.generated.h"

/**
 * Input IDs for granted abilities. The ability system matches a button to an ability by this number.
 * Press and release are both passed to the ability system on the owning machine. The server hears a
 * release only from an ability that asks for it (bReplicateInputDirectly, or a wait-for-release
 * task), which a charged move will need. No move in the spike does yet.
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
