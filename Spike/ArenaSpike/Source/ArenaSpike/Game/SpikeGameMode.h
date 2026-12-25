#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "SpikeGameMode.generated.h"

class ASpikeArenaStart;
struct FSpikeArenaLayout;

/**
 * Game mode for the spike. It wires up the classes, builds the arena from its data file, hands out
 * start points and places one practice dummy. There are no rounds, element select or win condition yet.
 *
 * A game mode exists on the server only (a listen-server host counts as the server). Everything
 * here therefore runs on the server, and what clients need reaches them by replication.
 */
UCLASS()
class ARENASPIKE_API ASpikeGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	ASpikeGameMode();

	/** Called once when the level starts, before any player can join. The arena is built here. */
	virtual void InitGame(const FString& MapName, const FString& Options, FString& ErrorMessage) override;

	virtual void StartPlay() override;

	/** Where a character starts. With the arena: a spawn point of the layout. Without: the level's own Player Starts. */
	virtual AActor* ChoosePlayerStart_Implementation(AController* Player) override;

	/** True when the arena was built and its spawn points are in use. */
	bool IsArenaBuilt() const { return bArenaBuilt; }

protected:
	/** Places one stationary character to shoot at, so a single player can test hits. */
	UPROPERTY(EditDefaultsOnly, Category = "Spike")
	bool bSpawnPracticeDummy = true;

	/** Without the arena: how far in front of the first player start the dummy stands. */
	UPROPERTY(EditDefaultsOnly, Category = "Spike")
	float DummyDistance = 900.f;

	/**
	 * The switch for the arena. False gives the old behaviour: the bare level, its own Player Start,
	 * the dummy in front of it. Can be set in Config/DefaultGame.ini under
	 * [/Script/ArenaSpike.SpikeGameMode], or for one run by adding ?Arena=0 or ?Arena=1 to the
	 * options the game is started with.
	 */
	UPROPERTY(Config, EditDefaultsOnly, Category = "Spike|Arena")
	bool bUseArena = true;

	/** File name inside Content/Data. Copied there from the art folder by Scripts/sync_arena_layout.py. */
	UPROPERTY(Config, EditDefaultsOnly, Category = "Spike|Arena")
	FString ArenaLayoutFile = TEXT("Arena_Greybox_01.json");

	/**
	 * Where the layout's (0, 0, 0) goes in the level. The default lifts the whole arena 10 m, so
	 * that its floor is not in the same place as the template level's floor and Player Start, which
	 * sit at the origin. Keep it to whole centimetres: whole numbers survive the trip to clients exactly.
	 */
	UPROPERTY(Config, EditDefaultsOnly, Category = "Spike|Arena")
	FVector ArenaOrigin = FVector(0.0, 0.0, 1000.0);

	/**
	 * Start places made for each spawn point of the layout: the point itself, then places beside it.
	 * With 3, a third and a fourth character each get a place of their own next to a spawn point.
	 */
	UPROPERTY(EditDefaultsOnly, Category = "Spike|Arena", meta = (ClampMin = "1", ClampMax = "9"))
	int32 ArenaStartsPerSpawn = 3;

	/**
	 * How far to the side those extra places are, in cm. The layout checker keeps 200 cm of floor
	 * free around a spawn point; 120 plus the character's 38 cm radius stays inside that.
	 */
	UPROPERTY(EditDefaultsOnly, Category = "Spike|Arena")
	float ArenaStartSideStep = 120.f;

	/** A start is this far above "feet on the floor", so a new character never begins inside the floor. */
	UPROPERTY(EditDefaultsOnly, Category = "Spike|Arena")
	float ArenaStartLift = 2.f;

private:
	void SpawnPracticeDummy();

	/** Spawns the pieces and the start points. */
	void BuildArena(const FSpikeArenaLayout& Layout);

	/**
	 * Picks a start for a character: the side with the fewest players, then the first free place
	 * on that side. When two sides are equal, bPreferLastSide decides which one wins.
	 */
	ASpikeArenaStart* ChooseArenaStart(const AController* ForController, bool bPreferLastSide) const;

	/** In the order of the layout's spawn list, and within one spawn point in slot order. */
	UPROPERTY(Transient)
	TArray<TObjectPtr<ASpikeArenaStart>> ArenaStarts;

	int32 NumArenaSpawns = 0;
	bool bArenaBuilt = false;
};
