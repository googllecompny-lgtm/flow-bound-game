#pragma once

#include "CoreMinimal.h"
#include "Engine/EngineTypes.h"
#include "LarchTypes.generated.h"

/** Buttons that start an ability. The ability system matches a button to an ability by this number. */
UENUM(BlueprintType)
enum class ELarchAbilityInputID : uint8
{
	None,
	Confirm,
	Cancel,
	Flick,
	Throw,
	Call,
	Go,
	Guard,
	Dash,
	/** Uses the pieces that lie on the ground: one makes a point, two a line, three a triangle. */
	Shape
};

/** What a fighter's three pieces are made of. The hands are the same for all; only what a piece does while it lies differs. */
UENUM(BlueprintType)
enum class ELarchElement : uint8
{
	/** Grows: the circle round it gets larger the longer it lies. */
	Burr,
	/** Dies down: largest the moment it lands, then shrinks to nothing. */
	Coal
};

UENUM(BlueprintType)
enum class ELarchPieceState : uint8
{
	/** Circling its owner: guard, and ammunition. */
	Held,
	Flying,
	/** Lying where it landed, joined to its owner by the tether. */
	Lodged,
	/** Flying home along the tether. */
	Returning,
	/** Broken or used up. Comes back after a while. */
	Reforming
};

UENUM(BlueprintType)
enum class ELarchZoneKind : uint8
{
	Circle,
	Strip,
	Triangle
};

/** The parts of a match, in order. */
UENUM(BlueprintType)
enum class ELarchPhase : uint8
{
	Menu,
	WaitingForPlayers,
	Countdown,
	Fighting,
	RoundOver,
	MatchOver
};

/** What a player who is alone gets to fight. */
UENUM(BlueprintType)
enum class ELarchOpponent : uint8
{
	None,
	/** Stands still, for trying things out. */
	Dummy,
	Bot
};

/** What a body is doing on top of walking. One clip each (or a few in turn); see Animation/LarchAnimSet. */
UENUM(BlueprintType)
enum class ELarchAct : uint8
{
	None,
	Flick,
	Throw,
	Call,
	CallEnd,
	Go,
	Guard,
	GuardHit,
	GuardBreak,
	Shove,
	Dash,
	Point,
	Line,
	Triangle,
	HitLight,
	HitHeavy,
	Knockout,
	JumpDouble,
	Win,
	Lose
};

/** What happened when something struck somebody. Decides the picture and the sound on every machine. */
UENUM(BlueprintType)
enum class ELarchImpact : uint8
{
	Light,
	Heavy,
	Guarded,
	GuardedHeavy,
	GuardBroken,
	Dodged,
	Burn,
	PieceLodged,
	PieceBroken,
	ShotOnWall
};

/** Object channel for flying shots. Declared in Config/DefaultEngine.ini as "Projectile". */
#define LARCH_ECC_Projectile ECC_GameTraceChannel1

namespace LarchNumbers
{
	/** Every fighter owns exactly this many pieces, for the whole match. */
	constexpr int32 PiecesPerFighter = 3;
	constexpr float CapsuleRadius = 38.f;
	constexpr float CapsuleHalfHeight = 92.f;
}
