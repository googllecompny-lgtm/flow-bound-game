#pragma once

#include "CoreMinimal.h"
#include "Bot/SpikeBotSkill.h"
#include "GameFramework/GameModeBase.h"
#include "SpikeGameMode.generated.h"

class ASpikeArenaStart;
struct FSpikeArenaLayout;

/**
 * Game mode for the spike. It wires up the classes, builds the arena from its data file, hands out
 * start points and places the opponent. There are no rounds, element select or win condition yet.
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
	/**
	 * What a player who is alone gets to fight: nobody, a dummy that stands still, or a bot that
	 * fights back. Three ways to choose, the later ones win:
	 *  - here;
	 *  - in Config/DefaultGame.ini under [/Script/ArenaSpike.SpikeGameMode];
	 *  - for one match, with ?Opponent=None, ?Opponent=Dummy or ?Opponent=Bot in the options the
	 *    host starts it with.
	 */
	UPROPERTY(Config, EditDefaultsOnly, Category = "Spike|Opponent")
	ESpikeOpponent Opponent = ESpikeOpponent::Dummy;

	/** How good the bot is. For one match: ?BotLevel=Easy, Normal or Hard. The numbers are in Content/Data/SpikeBotLevels.csv. */
	UPROPERTY(Config, EditDefaultsOnly, Category = "Spike|Opponent")
	ESpikeBotLevel BotLevel = ESpikeBotLevel::Normal;

	/**
	 * How many dummies or bots. For one match: ?OpponentCount=2. There are no teams, so two bots
	 * also fight each other. With ?SpectatorOnly=1 (an engine option: the host only watches) that is
	 * a match that plays itself, which is the quickest test of everything a hit does to a bot.
	 */
	UPROPERTY(Config, EditDefaultsOnly, Category = "Spike|Opponent", meta = (ClampMin = "1", ClampMax = "4"))
	int32 OpponentCount = 1;

	/** Without the arena: how far in front of the first player start the opponent stands. */
	UPROPERTY(EditDefaultsOnly, Category = "Spike")
	float OpponentDistance = 900.f;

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
	/** Takes ?Opponent=, ?BotLevel= and ?OpponentCount= out of the options the match is started with. */
	void ReadOpponentOptions(const FString& Options);

	/** Places one dummy or bot, on the side no player is on. */
	void SpawnOpponent();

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
