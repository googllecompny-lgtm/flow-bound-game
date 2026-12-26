#pragma once

#include "CoreMinimal.h"
#include "LarchTypes.h"

/**
 * The game's geometry and sums as plain functions: numbers in, answer out, no world and no actors.
 * Server and clients call the same ones, so what is drawn is what hits. Tested in LarchRulesTests.cpp.
 */
namespace LarchRules
{
	/** How long a throw over this distance is in the air. */
	LARCH_API float ThrowSeconds(float Distance, float Speed);

	/** Highest point of that throw above the straight line. */
	LARCH_API float ThrowApex(float Distance);

	/** Where a thrown piece is. Alpha 0 is the hand, 1 the landing place. */
	LARCH_API FVector ArcPoint(const FVector& From, const FVector& To, float Apex, float Alpha);

	/** How far a piece on its way home has come, 0 to 1. It starts slowly and arrives fast. */
	LARCH_API float ReturnAlpha(float Time, float Duration);

	/** The circle round a lying piece in which the other side is hurt, after this many seconds. */
	LARCH_API float RestRadius(ELarchElement Element, float SecondsLodged);

	/**
	 * The circle that will be real in a moment, for the dashed warning. Returns false when nothing is
	 * about to grow. OutRadius is the coming size.
	 */
	LARCH_API bool ComingRestRadius(ELarchElement Element, float SecondsLodged, float WarnTime, float& OutRadius);

	/** Damage of a call: more the longer the tether was. */
	LARCH_API float CallDamage(float TetherLength, float MinDamage);

	/** All of these look from above; height plays no part. */
	LARCH_API float DistanceToSegment2D(const FVector& Point, const FVector& A, const FVector& B);
	LARCH_API bool IsInTriangle2D(const FVector& Point, const FVector& A, const FVector& B, const FVector& C, float Margin);

	/** How far it is from here to the nearest place outside the triangle. 0 outside. */
	LARCH_API float DepthInTriangle2D(const FVector& Point, const FVector& A, const FVector& B, const FVector& C);

	/** True when no side is shorter than Min or longer than Max. */
	LARCH_API bool IsUsableTriangle(const FVector& A, const FVector& B, const FVector& C, float MinSide, float MaxSide);

	/** Does somebody who faces this way stop something that flies in this direction? */
	LARCH_API bool GuardCovers(const FVector& DefenderForward, const FVector& HitDirection);

	/** The distance between a segment and the axis of an upright capsule. */
	LARCH_API float SegmentToCapsuleAxis(const FVector& A, const FVector& B, const FVector& CapsuleCentre, float HalfHeight, float Radius, FVector& OutNearest);
}
