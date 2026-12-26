#pragma once

#include "CoreMinimal.h"

#if !UE_BUILD_SHIPPING

class ALarchCharacter;
class APlayerController;

/**
 * For testing without a person: plays the player's own fighter by pressing the real keys on the player's own
 * controller, so that everything from the key to the move is tried. It is not a good player and is not meant to be.
 * Switched on with -LarchPilot on the command line; tools/larch/larch.ps1 does that for "smoke" and "shots".
 * Every ten seconds it writes to the log what it did and how long the frames took.
 */
class FLarchPilot
{
public:
	void Tick(APlayerController& Player, bool bFighting, float DeltaSeconds);

private:
	void Press(APlayerController& Player, const FKey& Key, float HoldSeconds);
	void Release(APlayerController& Player, bool bAll);
	void Walk(APlayerController& Player);
	void Act(APlayerController& Player, const ALarchCharacter& Mine, const ALarchCharacter& Other);
	void Report(const APlayerController& Player, float DeltaSeconds);

	struct FHeld { FKey Key; double Until = 0.0; };
	TArray<FHeld> Held;
	double NextWalk = 0.0;
	double NextAct = 0.0;
	TMap<FName, int32> Presses;

	double NextReport = 0.0;
	double FrameSeconds = 0.0;
	double GpuSeconds = 0.0;
	double WorstFrame = 0.0;
	int32 Frames = 0;
};

#endif
