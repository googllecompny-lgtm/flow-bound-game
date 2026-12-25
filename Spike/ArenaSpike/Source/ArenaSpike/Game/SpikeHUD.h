#pragma once

#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "SpikeHUD.generated.h"

/**
 * Debug read-out drawn straight onto the screen: crosshair, health, energy and ping.
 * It is a programmer's tool for the spike, not the game's HUD. The real HUD is built in UMG
 * with CommonUI and localised text.
 */
UCLASS()
class ARENASPIKE_API ASpikeHUD : public AHUD
{
	GENERATED_BODY()

public:
	virtual void DrawHUD() override;
};
