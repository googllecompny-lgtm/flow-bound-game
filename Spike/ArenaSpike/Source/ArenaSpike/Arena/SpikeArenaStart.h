#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SpikeArenaStart.generated.h"

class USceneComponent;

/**
 * A place where a character starts in the arena. The game mode makes these from the layout's
 * spawn points and hands them out in ASpikeGameMode::ChoosePlayerStart.
 *
 * Each spawn point of the layout gets a few of these, called slots. Slot 0 is the spawn point
 * itself. The others stand a little to its right and left, for the case that more characters
 * need a start on one side than the layout has spawn points (a third player, or a second player
 * while the practice dummy holds the other side's spawn).
 *
 * The actor sits where the middle of the character's capsule goes, not on the floor, and faces
 * the way the character should face.
 *
 * Only the server uses these to place characters. They are replicated anyway, once and then
 * dormant like the arena pieces, so that the debug drawing (console command spike.Arena.Draw) can
 * show the spawns on a client too.
 */
UCLASS()
class ARENASPIKE_API ASpikeArenaStart : public AActor
{
	GENERATED_BODY()

public:
	ASpikeArenaStart();

	/** Server only. Call between SpawnActorDeferred and FinishSpawning. */
	void InitStart(FName InSpawnId, int32 InSpawnIndex, int32 InSlot, float InCapsuleHalfHeight);

	/** The layout's name for the spawn point this belongs to, for example "A". */
	FName GetSpawnId() const { return SpawnId; }

	/** Position of that spawn point in the layout's list. Side A is 0, side B is 1. */
	int32 GetSpawnIndex() const { return SpawnIndex; }

	/** 0 is the spawn point itself; higher numbers are the places beside it. */
	int32 GetSlot() const { return Slot; }

	/** Half the height of the character this start was made for, so the debug drawing can show it. */
	float GetCapsuleHalfHeight() const { return CapsuleHalfHeight; }

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

private:
	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<USceneComponent> Root;

	UPROPERTY(Replicated)
	FName SpawnId;

	UPROPERTY(Replicated)
	uint8 SpawnIndex = 0;

	UPROPERTY(Replicated)
	uint8 Slot = 0;

	UPROPERTY(Replicated)
	float CapsuleHalfHeight = 92.f;
};
