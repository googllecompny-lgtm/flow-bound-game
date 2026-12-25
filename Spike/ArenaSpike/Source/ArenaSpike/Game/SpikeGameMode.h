#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "SpikeGameMode.generated.h"

/**
 * Game mode for the spike. It only wires up the classes and places one practice dummy.
 * There are no rounds, element select or win condition yet.
 */
UCLASS()
class ARENASPIKE_API ASpikeGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	ASpikeGameMode();

	virtual void StartPlay() override;

protected:
	/** Places one stationary character to shoot at, so a single player can test hits. */
	UPROPERTY(EditDefaultsOnly, Category = "Spike")
	bool bSpawnPracticeDummy = true;

	/** How far in front of the first player start the dummy stands. */
	UPROPERTY(EditDefaultsOnly, Category = "Spike")
	float DummyDistance = 900.f;

private:
	void SpawnPracticeDummy();
};
