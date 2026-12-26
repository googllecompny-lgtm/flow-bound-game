#include "Combat/LarchRules.h"
#include "Math/UnrealMathUtility.h"

namespace LarchRules
{
	float ThrowSeconds(float Distance, float Speed)
	{
		// Short throws are lobbed, so they are not faster than the eye.
		return FMath::Clamp(Distance / FMath::Max(Speed, 1.f), 0.36f, 1.2f);
	}

	float ThrowApex(float Distance)
	{
		return FMath::Clamp(Distance * 0.12f, 70.f, 260.f);
	}

	FVector ArcPoint(const FVector& From, const FVector& To, float Apex, float Alpha)
	{
		const float A = FMath::Clamp(Alpha, 0.f, 1.f);
		FVector Point = FMath::Lerp(From, To, A);
		Point.Z += 4.f * Apex * A * (1.f - A);
		return Point;
	}

	float ReturnAlpha(float Time, float Duration)
	{
		const float A = Duration > 0.f ? FMath::Clamp(Time / Duration, 0.f, 1.f) : 1.f;
		return A * A * (1.6f - 0.6f * A);
	}

	float RestRadius(ELarchElement Element, float SecondsLodged)
	{
		if (SecondsLodged < 0.f)
		{
			return 0.f;
		}
		if (Element == ELarchElement::Burr)
		{
			return SecondsLodged < 3.f ? 190.f : SecondsLodged < 6.f ? 280.f : 370.f;
		}
		// Coal: hottest when it lands. It cools in a straight line and is cold after 6.5 seconds.
		return FMath::Max(300.f * (1.f - SecondsLodged / 6.5f), 0.f);
	}

	bool ComingRestRadius(ELarchElement Element, float SecondsLodged, float WarnTime, float& OutRadius)
	{
		if (Element != ELarchElement::Burr)
		{
			return false; // only ever shrinks
		}
		const float Now = RestRadius(Element, SecondsLodged);
		const float Soon = RestRadius(Element, SecondsLodged + WarnTime);
		OutRadius = Soon;
		return Soon > Now + 1.f;
	}

	float CallDamage(float TetherLength, float MinDamage)
	{
		// From the smallest at 4 m to 8 more at 20 m.
		return MinDamage + 8.f * FMath::Clamp((TetherLength - 400.f) / 1600.f, 0.f, 1.f);
	}

	float DistanceToSegment2D(const FVector& Point, const FVector& A, const FVector& B)
	{
		const FVector2D P(Point), Start(A), Way = FVector2D(B) - Start;
		const double LengthSquared = Way.SizeSquared();
		const double Along = LengthSquared > 1.0 ? FMath::Clamp(FVector2D::DotProduct(P - Start, Way) / LengthSquared, 0.0, 1.0) : 0.0;
		return static_cast<float>((P - (Start + Way * Along)).Size());
	}

	static double Side2D(const FVector& P, const FVector& A, const FVector& B)
	{
		return (B.X - A.X) * (P.Y - A.Y) - (B.Y - A.Y) * (P.X - A.X);
	}

	bool IsInTriangle2D(const FVector& Point, const FVector& A, const FVector& B, const FVector& C, float Margin)
	{
		const double S1 = Side2D(Point, A, B);
		const double S2 = Side2D(Point, B, C);
		const double S3 = Side2D(Point, C, A);
		const bool bInside = (S1 >= 0.0 && S2 >= 0.0 && S3 >= 0.0) || (S1 <= 0.0 && S2 <= 0.0 && S3 <= 0.0);
		return bInside || (Margin > 0.f && FMath::Min3(DistanceToSegment2D(Point, A, B), DistanceToSegment2D(Point, B, C), DistanceToSegment2D(Point, C, A)) <= Margin);
	}

	float DepthInTriangle2D(const FVector& Point, const FVector& A, const FVector& B, const FVector& C)
	{
		if (!IsInTriangle2D(Point, A, B, C, 0.f))
		{
			return 0.f;
		}
		return FMath::Min3(DistanceToSegment2D(Point, A, B), DistanceToSegment2D(Point, B, C), DistanceToSegment2D(Point, C, A));
	}

	bool IsUsableTriangle(const FVector& A, const FVector& B, const FVector& C, float MinSide, float MaxSide)
	{
		const double S1 = FVector::Dist2D(A, B);
		const double S2 = FVector::Dist2D(B, C);
		const double S3 = FVector::Dist2D(C, A);
		if (FMath::Min3(S1, S2, S3) < MinSide || FMath::Max3(S1, S2, S3) > MaxSide)
		{
			return false;
		}
		// Three pieces almost in a row close on nothing. A metre of height is the least that counts.
		return FMath::Abs(Side2D(C, A, B)) / FMath::Max(S1, 1.0) >= 100.0;
	}

	bool GuardCovers(const FVector& DefenderForward, const FVector& HitDirection)
	{
		const FVector2D Forward = FVector2D(DefenderForward).GetSafeNormal();
		const FVector2D Against = -FVector2D(HitDirection).GetSafeNormal();
		return Against.IsNearlyZero() || FVector2D::DotProduct(Forward, Against) > 0.17; // 80 degrees to each side
	}

	float SegmentToCapsuleAxis(const FVector& A, const FVector& B, const FVector& CapsuleCentre, float HalfHeight, float Radius, FVector& OutNearest)
	{
		const FVector Half(0.0, 0.0, FMath::Max(HalfHeight - Radius, 0.f));
		FVector OnSegment;
		FVector OnAxis;
		FMath::SegmentDistToSegmentSafe(A, B, CapsuleCentre - Half, CapsuleCentre + Half, OnSegment, OnAxis);
		OutNearest = OnSegment;
		return static_cast<float>(FVector::Dist(OnSegment, OnAxis));
	}
}
