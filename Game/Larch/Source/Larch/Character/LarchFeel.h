#pragma once

#include "CoreMinimal.h"

class ALarchCharacter;

/**
 * How moving feels: the handful of numbers a person tunes by playing, not by calculating. Read from
 * Content/Data/LarchFeel.csv. In a match on one's own PC they can be changed while playing (key T, or
 * Esc, "Tune the feel") and written back to that file.
 *
 * Both players of a network match must have the same file: a client works out its own steps with these numbers,
 * and the server corrects it when they differ.
 */
struct LARCH_API FLarchFeel
{
	/** cm per second. */
	float RunSpeed = 620.f;
	/** Seconds from standing to full speed, and from full speed to standing. */
	float StartTime = 0.15f;
	float StopTime = 0.12f;
	/** How high the feet get in one jump, in cm, and how long the way up takes. Gravity follows from the two. */
	float JumpHeight = 147.f;
	float JumpRise = 0.39f;
	/** 0: no steering in the air. 1: as on the ground. */
	float AirControl = 0.55f;
	float DashDistance = 520.f;
	float DashTime = 0.2f;
	/** How long both bodies stand still at a heavy hit. 1 is 0.07 s. */
	float HitPause = 1.f;
	/** From the fighter's back to the camera, in cm. */
	float CameraDistance = 310.f;

	struct FKnob
	{
		const TCHAR* Key;
		FText Name;
		float FLarchFeel::* Value;
		float Least;
		float Most;
		float Step;
		/** Shown as Value * Scale with this many digits and the unit behind it. */
		float Scale;
		int32 Digits;
		const TCHAR* Unit;
	};
	static const TArray<FKnob>& Knobs();

	/** The one set in use on this machine. Read from the file the first time. */
	static FLarchFeel& Get();
	/** Reads the file again. What it does not name, or what is out of range, keeps its default. */
	void Load();
	bool Save() const;
	static FString FilePath();

	float GetJumpSpeed() const { return 2.f * JumpHeight / FMath::Max(JumpRise, 0.05f); }
	float GetGravityScale() const { return 2.f * JumpHeight / FMath::Square(FMath::Max(JumpRise, 0.05f)) / 980.f; }

	/** Gives a fighter these numbers. On the server also its speed attribute. */
	void ApplyTo(ALarchCharacter& Fighter) const;
	void ApplyToAll(const UWorld* World) const;
};
