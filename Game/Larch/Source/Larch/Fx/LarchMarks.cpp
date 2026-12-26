#include "Fx/LarchMarks.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "World/LarchAssets.h"

ULarchMarks::ULarchMarks()
{
	SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SetGenerateOverlapEvents(false);
	SetCastShadow(false);
	SetCanEverAffectNavigation(false);
	SetMobility(EComponentMobility::Movable);
	bAffectDistanceFieldLighting = false;
	// Marks are placed in world space, whatever the actor does.
	SetUsingAbsoluteLocation(true);
	SetUsingAbsoluteRotation(true);
	SetUsingAbsoluteScale(true);
}

void ULarchMarks::SetSide(uint8 NewSide)
{
	Side = NewSide;
	if (!GetStaticMesh())
	{
		SetStaticMesh(LarchAssets::BasicShape(TEXT("Cube"))); // 100 cm, centred
	}
	if (!Look)
	{
		UMaterialInterface* Parent = LarchAssets::Master(TEXT("M_Larch_Mark"));
		Look = UMaterialInstanceDynamic::Create(Parent ? Parent : LarchAssets::BasicMaterial(), this);
		SetMaterial(0, Look);
	}
	if (Look)
	{
		Look->SetVectorParameterValue(TEXT("Color"), LarchSides::Colour(Side));
		Look->SetVectorParameterValue(TEXT("GlowColor"), LarchSides::Glow(Side));
	}
}

void ULarchMarks::SetGlow(float Glow)
{
	if (Look)
	{
		Look->SetScalarParameterValue(TEXT("Glow"), Glow);
	}
}

void ULarchMarks::Begin()
{
	Transforms.Reset();
}

void ULarchMarks::AddMark(const FVector& Location, float Yaw, const FVector& Size)
{
	Transforms.Emplace(FRotator(0.f, Yaw, 0.f), Location + FVector(0.0, 0.0, Size.Z * 0.5), Size / 100.0);
}

void ULarchMarks::AddDash(const FVector& Foot, float Yaw, float Length, float Height)
{
	constexpr float Thickness = 5.f;
	if (Side == 0)
	{
		AddMark(Foot, Yaw, FVector(Length, Thickness, Height));
		return;
	}
	// Side two: two short bars, one above the other.
	const float Bar = Height * 0.36f;
	AddMark(Foot, Yaw, FVector(Length, Thickness, Bar));
	AddMark(Foot + FVector(0.0, 0.0, Height - Bar), Yaw, FVector(Length, Thickness, Bar));
}

void ULarchMarks::AddWall(const FVector& A, const FVector& B, float Height, bool bSolid)
{
	const FVector Way = B - A;
	const float Length = Way.Size2D();
	if (Length < 5.f)
	{
		return;
	}
	const float Yaw = FMath::RadiansToDegrees(FMath::Atan2(Way.Y, Way.X));
	const float Step = bSolid ? 100.f : 70.f;
	const int32 Count = FMath::Clamp(FMath::RoundToInt32(Length / Step), 1, 64);
	const float Dash = Length / Count * (bSolid ? 1.f : 0.5f);
	for (int32 Index = 0; Index < Count; ++Index)
	{
		AddDash(A + Way * ((Index + 0.5) / Count), Yaw, Dash, Height);
	}
}

void ULarchMarks::AddRing(const FVector& Centre, float Radius, float Height, bool bSolid)
{
	if (Radius < 20.f)
	{
		return;
	}
	const float Around = 2.f * PI * Radius;
	const int32 Count = FMath::Clamp(FMath::RoundToInt32(Around / (bSolid ? 45.f : 80.f)), 10, 64);
	const float Dash = Around / Count * (bSolid ? 1.02f : 0.5f);
	for (int32 Index = 0; Index < Count; ++Index)
	{
		const float Angle = 360.f * Index / Count;
		AddDash(Centre + FRotator(0.f, Angle, 0.f).Vector() * Radius, Angle + 90.f, Dash, Height);
	}
}

void ULarchMarks::Commit()
{
	if (GetInstanceCount() == Transforms.Num())
	{
		if (Transforms.Num() > 0)
		{
			BatchUpdateInstancesTransforms(0, Transforms, true, true, true);
		}
		return;
	}
	ClearInstances();
	if (Transforms.Num() > 0)
	{
		AddInstances(Transforms, false, true);
	}
}
