#pragma once

#include "CoreMinimal.h"
#include "Bot/LarchBotSkill.h"

/** What the bot's feet do about the distance to its target. */
enum class ELarchBotMove : uint8
{
	Approach,
	Strafe,
	BackOff
};

/**
 * The bot's sums and choices, as plain functions: numbers in, answer out. No world, no actors.
 * That is on purpose, so the automation tests can run them with nothing loaded
 * (Bot/LarchBotRulesTests.cpp). Everything that touches the world is in ALarchBotController.
 */
namespace LarchBotRules
{
	/**
	 * Reads one option out of the options a match is started with, for example "Bot" for the key
	 * "Opponent" in "?Opponent=Bot?BotLevel=Hard". Returns an empty string when it is not there.
	 *
	 * Unreal separates options with "?" only. People used to web addresses write "&" between them,
	 * and the engine would then hand over "Bot&BotLevel=Hard" as one value. This accepts both.
	 */
	LARCH_API FString GetOption(const FString& Options, const TCHAR* Key);

	/** Turns a word into a choice. Capital letters do not matter. False, and no change, for a word that is not a choice. */
	LARCH_API bool ParseOpponent(const FString& Text, ELarchOpponent& OutOpponent);
	LARCH_API bool ParseLevel(const FString& Text, ELarchBotLevel& OutLevel);
	LARCH_API bool ParseElement(const FString& Text, ELarchElement& OutElement);

	LARCH_API const TCHAR* OpponentToText(ELarchOpponent Opponent);
	/** Also the name of the level's row in LarchBotLevels.csv. */
	LARCH_API const TCHAR* LevelToText(ELarchBotLevel Level);

	/**
	 * Far: approach. Close: back off. In between: strafe. Once it is approaching or backing off it
	 * keeps doing so until it is well inside the good band, so it does not dither on the edge.
	 */
	LARCH_API ELarchBotMove ChooseMove(float Distance, float PreferredDistance, float Slack, ELarchBotMove Previous);

	/**
	 * Where to point a shot so that it meets a moving target.
	 *
	 * The shot leaves Muzzle at Speed cm/s and falls with Gravity cm/s^2 (a positive number; 0 for a
	 * shot that flies straight). The target keeps its velocity. A shot fired from Muzzle straight at
	 * the returned point passes through the target at OutSeconds after the launch: the point is
	 * ahead of the target by the way it runs, and above it by what the shot falls.
	 */
	LARCH_API FVector SolveAimPoint(const FVector& Muzzle, const FVector& Target, const FVector& TargetVelocity, float Speed, float Gravity, float& OutSeconds);

	/** The view one step closer to where it should be, turning at most this many degrees per second. */
	LARCH_API FRotator TurnTowards(const FRotator& Current, const FRotator& Wanted, float DegreesPerSecond, float DeltaSeconds);
}
