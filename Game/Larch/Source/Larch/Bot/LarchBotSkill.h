#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "LarchTypes.h"
#include "LarchBotSkill.generated.h"

/** How good the bot is. Each level is a row with the same name in Content/Data/LarchBotLevels.csv. */
UENUM(BlueprintType)
enum class ELarchBotLevel : uint8
{
	Easy,
	Normal,
	Hard
};

/**
 * One difficulty level of the bot. Times are in seconds, distances in centimetres.
 * Designers tune these in Content/Data/LarchBotLevels.csv; no code change is needed. The file is
 * read each time a bot is made, so a changed number needs only a restart of Play.
 */
USTRUCT(BlueprintType)
struct LARCH_API FLarchBotSkill : public FTableRowBase
{
	GENERATED_BODY()

	/** From the moment the target comes into view until the first shot at it may start. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Aim")
	float ReactionTime = 0.36f;

	/** The bot aims at a point that wanders around the right one, up to this many degrees away. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Aim")
	float AimErrorDegrees = 2.2f;

	/** How fast the bot can turn its view, in degrees per second. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Aim")
	float TurnRateDegrees = 300.f;

	/** Average wait between the end of one attack and the start of the next. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Attack")
	float ShotPause = 0.5f;

	/** Chance from 0 to 1 that an attack is a throw and not a flick. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Attack")
	float ThrowChance = 0.45f;

	/** Chance from 0 to 1 that it answers a piece that flies at it with a guard or a dash. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Defence")
	float GuardChance = 0.55f;

	/** Chance from 0 to 1 that it sees and uses what its lying pieces could do: call, point, line, triangle. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Attack")
	float TrickChance = 0.55f;

	/** Average time between two sideways dashes while the target is in view. 0 means it never dashes. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Movement")
	float DashInterval = 7.f;

	/** The distance to the target the bot likes best. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Movement")
	float PreferredDistance = 1150.f;

	/** How much nearer or farther than that still counts as good. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Movement")
	float DistanceSlack = 300.f;

	/** Forces every number into a range the bot can work with, so a typing mistake in the file cannot break it. */
	void Sanitise();

	/** Starting values kept in code, so the bot still works when the file is missing. */
	static FLarchBotSkill GetBuiltIn(ELarchBotLevel Level);

	/** Reads one level from the file. False when anything in the file could not be understood; OutProblems says what. */
	static bool LoadFromFile(ELarchBotLevel Level, FLarchBotSkill& OutSkill, TArray<FString>& OutProblems);

	/** The level from the file, or the built-in one (and warnings in the log) when the file cannot be used. */
	static FLarchBotSkill Load(ELarchBotLevel Level);
};
