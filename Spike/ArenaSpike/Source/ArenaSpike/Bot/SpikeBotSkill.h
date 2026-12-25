#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "SpikeBotSkill.generated.h"

/** What a player who is alone gets to fight. Chosen in the config file or with ?Opponent= (see ASpikeGameMode). */
UENUM(BlueprintType)
enum class ESpikeOpponent : uint8
{
	None,
	/** A character that stands still, for testing hits. */
	Dummy,
	/** A character that moves, aims and shoots (Bot/SpikeBotController). */
	Bot
};

/** How good the bot is. Each level is a row with the same name in Content/Data/SpikeBotLevels.csv. */
UENUM(BlueprintType)
enum class ESpikeBotLevel : uint8
{
	Easy,
	Normal,
	Hard
};

/**
 * One difficulty level of the bot. Times are in seconds, distances in centimetres.
 * Designers tune these in Content/Data/SpikeBotLevels.csv; no code change is needed. The file is
 * read each time a bot is made, so a changed number needs only a restart of Play.
 */
USTRUCT(BlueprintType)
struct ARENASPIKE_API FSpikeBotSkill : public FTableRowBase
{
	GENERATED_BODY()

	/** From the moment the target comes into view until the first shot at it may start. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Aim")
	float ReactionTime = 0.4f;

	/** The bot aims at a point that wanders around the right one, up to this many degrees away. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Aim")
	float AimErrorDegrees = 2.2f;

	/** How fast the bot can turn its view, in degrees per second. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Aim")
	float TurnRateDegrees = 300.f;

	/** Average wait between the end of one attack and the start of the next. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Attack")
	float ShotPause = 0.5f;

	/** Chance from 0 to 1 that an attack is the heavy shot when the target is far away or stunned. A quarter of it otherwise. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Attack")
	float HeavyChance = 0.3f;

	/** Average time between two sideways dashes while the target is in view. 0 means it never dashes. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Movement")
	float DashInterval = 7.f;

	/** The distance to the target the bot likes best. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Movement")
	float PreferredDistance = 1300.f;

	/** How much nearer or farther than that still counts as good. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Movement")
	float DistanceSlack = 300.f;

	/** Forces every number into a range the bot can work with, so a typing mistake in the file cannot break it. */
	void Sanitise();

	/** Starting values kept in code, so the bot still works when the file is missing. */
	static FSpikeBotSkill GetBuiltIn(ESpikeBotLevel Level);

	/** Reads one level from the file. False when anything in the file could not be understood; OutProblems says what. */
	static bool LoadFromFile(ESpikeBotLevel Level, FSpikeBotSkill& OutSkill, TArray<FString>& OutProblems);

	/** The level from the file, or the built-in one (and warnings in the log) when the file cannot be used. */
	static FSpikeBotSkill Load(ESpikeBotLevel Level);
};
