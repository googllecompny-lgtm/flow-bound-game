#include "Fx/LarchBurst.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Scalability.h"
#include "Settings/LarchUserSettings.h"
#include "Sound/SoundBase.h"
#include "World/LarchAssets.h"

namespace
{
	const FLinearColor Dust(0.56f, 0.47f, 0.36f);
	const FLinearColor Chalk(1.f, 0.93f, 0.78f);

	/** 0 to 1: how much decoration this PC's effects quality allows. */
	float Decoration()
	{
		return FMath::Clamp(0.35f + 0.22f * Scalability::GetQualityLevels().EffectsQuality, 0.35f, 1.f);
	}

	/** Of a ring: its own, or almost flat for the metre-high cylinder that stands in for it before the art is imported. */
	float StandInHeight()
	{
		return LarchAssets::EffectMesh(TEXT("SM_VFX_Ring")) ? 1.f : 0.02f;
	}

	FRotator RandomTurn()
	{
		return FRotator(FMath::FRandRange(0.f, 360.f), FMath::FRandRange(0.f, 360.f), FMath::FRandRange(0.f, 360.f));
	}
}

ALarchBurst::ALarchBurst()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = false;
	SetCanBeDamaged(false);
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
}

ALarchBurst* ALarchBurst::Make(const UObject* WorldContext, const FVector& Location)
{
	UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	if (!World || World->GetNetMode() == NM_DedicatedServer)
	{
		return nullptr;
	}
	FActorSpawnParameters Parameters;
	Parameters.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Parameters.ObjectFlags |= RF_Transient;
	return World->SpawnActor<ALarchBurst>(Location, FRotator::ZeroRotator, Parameters);
}

ALarchBurst::FSpark* ALarchBurst::Add(const TCHAR* Mesh, const TCHAR* StandIn, const FLinearColor& Colour, float Glow, const FVector& Offset, const FRotator& Rotation)
{
	UStaticMeshComponent* Shape = NewObject<UStaticMeshComponent>(this);
	Shape->SetMobility(EComponentMobility::Movable);
	Shape->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Shape->SetGenerateOverlapEvents(false);
	Shape->SetCastShadow(false);
	Shape->bAffectDistanceFieldLighting = false;
	Shape->SetupAttachment(GetRootComponent());
	Shape->SetRelativeLocationAndRotation(Offset, Rotation);

	UStaticMesh* Real = LarchAssets::EffectMesh(Mesh);
	Shape->SetStaticMesh(Real ? Real : LarchAssets::BasicShape(StandIn));
	UMaterialInterface* Parent = LarchAssets::Master(TEXT("M_Larch_Fx"));
	UMaterialInstanceDynamic* Look = UMaterialInstanceDynamic::Create(Parent ? Parent : LarchAssets::BasicMaterial(), Shape);
	Look->SetVectorParameterValue(TEXT("Color"), Colour);
	Look->SetScalarParameterValue(TEXT("Glow"), Glow);
	Shape->SetMaterial(0, Look);
	Shape->RegisterComponent();
	Shape->SetVisibility(false);

	FSpark& Spark = Sparks.AddDefaulted_GetRef();
	Spark.Shape = Shape;
	Spark.Look = Look;
	return &Spark;
}

void ALarchBurst::AddChips(int32 Count, const FVector& Direction, float Speed, float Size, const FLinearColor& Colour, float Glow)
{
	const int32 Shown = FMath::RoundToInt32(Count * Decoration());
	for (int32 Index = 0; Index < Shown; ++Index)
	{
		const FString Name = FString::Printf(TEXT("SM_VFX_Debris%02d"), 1 + FMath::RandRange(0, 5));
		FSpark* Chip = Add(*Name, TEXT("Cube"), Colour * FMath::FRandRange(0.7f, 1.2f), Glow, FVector::ZeroVector, RandomTurn());
		Chip->Velocity = (Direction.GetSafeNormal() + FMath::VRand() * 0.75 + FVector(0.0, 0.0, 0.5)).GetSafeNormal() * Speed * FMath::FRandRange(0.4f, 1.f);
		Chip->Gravity = 1500.f;
		Chip->Turn = FRotator(FMath::FRandRange(-700.f, 700.f), FMath::FRandRange(-700.f, 700.f), 0.f);
		const float Scale = Size * FMath::FRandRange(0.5f, 1.3f);
		Chip->StartSize = FVector(Scale);
		Chip->EndSize = FVector(Scale * 0.2f);
		Chip->Life = FMath::FRandRange(0.35f, 0.75f);
	}
}

void ALarchBurst::AddFlash(const FLinearColor& Colour, float Brightness)
{
	if (Scalability::GetQualityLevels().EffectsQuality < 2)
	{
		return;
	}
	Flash = NewObject<UPointLightComponent>(this);
	Flash->SetupAttachment(GetRootComponent());
	Flash->SetCastShadows(false);
	Flash->SetAttenuationRadius(700.f);
	Flash->SetLightColor(Colour);
	Flash->SetIntensityUnits(ELightUnits::Candelas); // the sun gives 11 lux; this many candela give as many lux a metre away
	Flash->RegisterComponent();
	FlashBrightness = Brightness * ULarchUserSettings::GetFlashScale();
	Flash->SetIntensity(FlashBrightness);
}

void ALarchBurst::PlaySound(const UObject* WorldContext, const TCHAR* Name, const FVector& Location, float Volume)
{
	if (USoundBase* Sound = LarchAssets::Sound(Name))
	{
		UGameplayStatics::PlaySoundAtLocation(WorldContext, Sound, Location, Volume, FMath::FRandRange(0.94f, 1.06f));
	}
}

void ALarchBurst::PlayImpact(const UObject* WorldContext, ELarchImpact Impact, const FVector& Location, const FVector& Direction, uint8 Side)
{
	ALarchBurst* Burst = Make(WorldContext, Location);
	if (!Burst)
	{
		return;
	}
	const FLinearColor Glow = LarchSides::Glow(Side);

	auto Core = [&](float Size, float Life, float Bright, const FLinearColor& Colour)
	{
		FSpark* Spark = Burst->Add(TEXT("SM_VFX_SphereCore"), TEXT("Sphere"), Colour, Bright, FVector::ZeroVector, RandomTurn());
		Spark->StartSize = FVector(Size * 0.5f);
		Spark->EndSize = FVector(Size);
		Spark->Life = Life;
	};
	auto Spray = [&](int32 Count, float Length, float Life, float Bright)
	{
		for (int32 Index = 0; Index < Count; ++Index)
		{
			const FRotator Way = (Direction.GetSafeNormal() + FMath::VRand() * 0.7).Rotation();
			FSpark* Spark = Burst->Add(TEXT("SM_VFX_BurstCross"), TEXT("Cone"), Glow, Bright, FVector::ZeroVector, Way);
			Spark->StartSize = FVector(0.2f, 0.25f, 0.25f) * Length;
			Spark->EndSize = FVector(1.f, 0.35f, 0.35f) * Length;
			Spark->Life = Life * FMath::FRandRange(0.7f, 1.2f);
			Spark->StartErosion = 0.1f;
		}
	};
	auto GroundRing = [&](float Radius, float Life, float Bright, const FLinearColor& Colour)
	{
		FSpark* Spark = Burst->Add(TEXT("SM_VFX_Ring"), TEXT("Cylinder"), Colour, Bright, FVector(0.0, 0.0, 4.0), FRotator::ZeroRotator);
		Spark->StartSize = FVector(Radius / 250.f, Radius / 250.f, StandInHeight());
		Spark->EndSize = FVector(Radius / 50.f, Radius / 50.f, StandInHeight());
		Spark->Life = Life;
		Spark->StartErosion = 0.15f;
	};
	auto DustPuffs = [&](int32 Count, float Size, float Speed)
	{
		for (int32 Index = 0; Index < FMath::RoundToInt32(Count * Decoration()); ++Index)
		{
			const float Yaw = FMath::FRandRange(0.f, 360.f);
			FSpark* Puff = Burst->Add(TEXT("SM_VFX_SphereCore"), TEXT("Sphere"), Dust, 0.35f, FRotator(0.f, Yaw, 0.f).Vector() * 20.0, RandomTurn());
			Puff->Velocity = FRotator(FMath::FRandRange(8.f, 35.f), Yaw, 0.f).Vector() * Speed * FMath::FRandRange(0.5f, 1.f);
			Puff->Drag = 4.f;
			Puff->StartSize = FVector(Size * 0.3f);
			Puff->EndSize = FVector(Size * FMath::FRandRange(0.8f, 1.4f));
			Puff->Life = FMath::FRandRange(0.5f, 1.0f);
			Puff->StartErosion = 0.35f;
			Puff->Turn = FRotator(20.f, 40.f, 0.f);
		}
	};

	switch (Impact)
	{
	case ELarchImpact::Light:
		Core(0.32f, 0.09f, 8.f, Chalk);
		Spray(3, 0.5f, 0.16f, 5.f);
		PlaySound(WorldContext, TEXT("S_HitLight"), Location, 0.8f);
		break;
	case ELarchImpact::Heavy:
		Core(0.9f, 0.11f, 12.f, Chalk);
		Spray(7, 1.5f, 0.24f, 7.f);
		Burst->AddChips(14, Direction, 900.f, 0.7f, FLinearColor(0.05f, 0.045f, 0.04f), 0.4f);
		DustPuffs(8, 0.9f, 500.f);
		Burst->AddFlash(Glow, 26.f);
		PlaySound(WorldContext, TEXT("S_HitHeavy"), Location);
		break;
	case ELarchImpact::Guarded:
		Core(0.3f, 0.08f, 6.f, Glow);
		Spray(2, 0.4f, 0.14f, 4.f);
		PlaySound(WorldContext, TEXT("S_Guard"), Location, 0.8f);
		break;
	case ELarchImpact::GuardedHeavy:
	case ELarchImpact::GuardBroken:
		Core(0.7f, 0.1f, 9.f, Chalk);
		Spray(5, 1.1f, 0.2f, 5.f);
		Burst->AddChips(Impact == ELarchImpact::GuardBroken ? 18 : 8, -Direction, 700.f, 0.6f, FLinearColor(0.06f, 0.05f, 0.05f), 0.4f);
		Burst->AddFlash(Chalk, 16.f);
		PlaySound(WorldContext, Impact == ELarchImpact::GuardBroken ? TEXT("S_GuardBreak") : TEXT("S_GuardHeavy"), Location);
		break;
	case ELarchImpact::Dodged:
		PlaySound(WorldContext, TEXT("S_Dodge"), Location, 0.7f);
		break;
	case ELarchImpact::Burn:
		Spray(2, 0.45f, 0.2f, 4.f);
		PlaySound(WorldContext, TEXT("S_Burn"), Location, 0.35f);
		break;
	case ELarchImpact::PieceLodged:
		GroundRing(150.f, 0.3f, 3.f, Glow);
		DustPuffs(10, 0.9f, 420.f);
		Burst->AddChips(8, FVector::UpVector, 480.f, 0.45f, Dust, 0.35f);
		PlaySound(WorldContext, TEXT("S_Land"), Location);
		break;
	case ELarchImpact::PieceBroken:
		Core(0.6f, 0.1f, 8.f, Glow);
		Burst->AddChips(20, FVector::UpVector, 650.f, 0.7f, FLinearColor(0.05f, 0.045f, 0.04f), 0.6f);
		Burst->AddFlash(Glow, 12.f);
		PlaySound(WorldContext, TEXT("S_PieceBreak"), Location);
		break;
	case ELarchImpact::ShotOnWall:
		Core(0.2f, 0.07f, 6.f, Glow);
		DustPuffs(3, 0.35f, 200.f);
		Burst->AddChips(3, -Direction, 350.f, 0.25f, Dust, 0.35f);
		PlaySound(WorldContext, TEXT("S_ShotWall"), Location, 0.5f);
		break;
	}
}

void ALarchBurst::PlayZone(const UObject* WorldContext, ELarchZoneKind Kind, const TArray<FVector_NetQuantize10>& Corners, float Radius, uint8 Side)
{
	FVector Middle = FVector::ZeroVector;
	for (const FVector_NetQuantize10& Corner : Corners)
	{
		Middle += FVector(Corner) / FMath::Max(Corners.Num(), 1);
	}
	ALarchBurst* Burst = Make(WorldContext, Middle);
	if (!Burst)
	{
		return;
	}
	const FLinearColor Glow = LarchSides::Glow(Side);
	if (Kind == ELarchZoneKind::Circle)
	{
		if (LarchAssets::EffectMesh(TEXT("SM_VFX_Dome"))) // a plain ball in its place would hide the fight
		{
			FSpark* Shell = Burst->Add(TEXT("SM_VFX_Dome"), TEXT("Sphere"), Glow, 5.f, FVector(0.0, 0.0, -14.0), FRotator(0.f, FMath::FRandRange(0.f, 360.f), 0.f));
			Shell->StartSize = FVector(Radius / 90.f);
			Shell->EndSize = FVector(Radius / 50.f, Radius / 50.f, Radius / 70.f);
			Shell->Life = 0.32f;
			Shell->StartErosion = 0.3f;
		}
		FSpark* Ring = Burst->Add(TEXT("SM_VFX_Ring"), TEXT("Cylinder"), Chalk, 7.f, FVector(0.0, 0.0, -12.0), FRotator::ZeroRotator);
		Ring->StartSize = FVector(Radius / 150.f, Radius / 150.f, StandInHeight());
		Ring->EndSize = FVector(Radius / 50.f, Radius / 50.f, StandInHeight());
		Ring->Life = 0.28f;
		Burst->AddChips(16, FVector::UpVector, 900.f, 0.8f, Dust, 0.35f);
		Burst->AddFlash(Glow, 30.f);
		PlaySound(WorldContext, TEXT("S_Point"), Middle);
	}
	else if (Kind == ELarchZoneKind::Strip)
	{
		PlaySound(WorldContext, TEXT("S_Line"), Middle);
	}
	else if (Corners.Num() >= 3)
	{
		// The ground jumps along every edge and in the middle.
		for (int32 Edge = 0; Edge < 3; ++Edge)
		{
			const FVector A = Corners[Edge];
			const FVector B = Corners[(Edge + 1) % 3];
			const int32 Count = FMath::Clamp(FMath::RoundToInt32(FVector::Dist2D(A, B) / 120.0), 4, 12);
			for (int32 Index = 0; Index < Count; ++Index)
			{
				const FVector Place = FMath::Lerp(A, B, (Index + 0.5) / Count) - Middle;
				FSpark* Tongue = Burst->Add(TEXT("SM_VFX_BurstCross"), TEXT("Cone"), Glow, 7.f, Place - FVector(0.0, 0.0, 15.0), FRotator(82.f, FMath::FRandRange(0.f, 360.f), 0.f));
				Tongue->StartSize = FVector(0.3f, 0.8f, 0.8f);
				Tongue->EndSize = FVector(2.6f, 1.1f, 1.1f);
				Tongue->Life = FMath::FRandRange(0.3f, 0.5f);
				Tongue->Delay = FMath::FRandRange(0.f, 0.06f);
				Tongue->StartErosion = 0.1f;
			}
		}
		Burst->AddChips(30, FVector::UpVector, 1200.f, 1.1f, Dust, 0.35f);
		Burst->AddFlash(Glow, 75.f);
		PlaySound(WorldContext, TEXT("S_Triangle"), Middle, 1.2f);
	}
}

void ALarchBurst::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Age += DeltaSeconds;

	bool bAnyLeft = false;
	for (FSpark& Spark : Sparks)
	{
		UStaticMeshComponent* Shape = Spark.Shape.Get();
		const float Time = Age - Spark.Delay;
		if (!Shape || Time >= Spark.Life)
		{
			if (Shape && Shape->IsVisible())
			{
				Shape->SetVisibility(false);
			}
			continue;
		}
		bAnyLeft = true;
		if (Time < 0.f)
		{
			continue;
		}
		const float Alpha = FMath::Clamp(Time / FMath::Max(Spark.Life, 0.01f), 0.f, 1.f);
		const float Grown = 1.f - FMath::Cube(1.f - Alpha);
		Spark.Velocity.Z -= Spark.Gravity * DeltaSeconds;
		Spark.Velocity *= FMath::Max(1.f - Spark.Drag * DeltaSeconds, 0.f);
		Shape->SetVisibility(true);
		Shape->AddRelativeLocation(Spark.Velocity * DeltaSeconds);
		if (!Spark.Turn.IsZero())
		{
			Shape->AddRelativeRotation(Spark.Turn * DeltaSeconds);
		}
		Shape->SetRelativeScale3D(FMath::Lerp(Spark.StartSize, Spark.EndSize, Grown));
		if (UMaterialInstanceDynamic* Look = Spark.Look.Get())
		{
			Look->SetScalarParameterValue(TEXT("Erosion"), FMath::Lerp(Spark.StartErosion, 1.f, Alpha * Alpha));
		}
	}
	if (Flash)
	{
		Flash->SetIntensity(FlashBrightness * FMath::Square(FMath::Max(1.f - Age / 0.16f, 0.f)));
	}
	if (!bAnyLeft && Age > 0.2f)
	{
		Destroy();
	}
}
