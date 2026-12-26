#include "Combat/LarchZone.h"
#include "Character/LarchCharacter.h"
#include "Combat/LarchCombat.h"
#include "Combat/LarchMoveData.h"
#include "Combat/LarchRules.h"
#include "Components/SceneComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Fx/LarchBurst.h"
#include "Fx/LarchMarks.h"
#include "Net/UnrealNetwork.h"

ALarchZone::ALarchZone()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	bAlwaysRelevant = true;
	SetReplicatingMovement(false);
	SetCanBeDamaged(false);

	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
	Marks = CreateDefaultSubobject<ULarchMarks>(TEXT("Marks"));
	Marks->SetupAttachment(GetRootComponent());
}

void ALarchZone::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME_CONDITION(ALarchZone, Caster, COND_InitialOnly);
	DOREPLIFETIME_CONDITION(ALarchZone, Kind, COND_InitialOnly);
	DOREPLIFETIME_CONDITION(ALarchZone, Corners, COND_InitialOnly);
	DOREPLIFETIME_CONDITION(ALarchZone, Radius, COND_InitialOnly);
	DOREPLIFETIME_CONDITION(ALarchZone, MoveRow, COND_InitialOnly);
	DOREPLIFETIME_CONDITION(ALarchZone, RealAt, COND_InitialOnly);
	DOREPLIFETIME_CONDITION(ALarchZone, EndsAt, COND_InitialOnly);
}

ALarchZone* ALarchZone::Place(ALarchCharacter* InCaster, ELarchZoneKind InKind, const TArray<FVector>& InCorners, float InRadius, FName InMoveRow)
{
	UWorld* World = InCaster ? InCaster->GetWorld() : nullptr;
	if (!World || InCorners.IsEmpty())
	{
		return nullptr;
	}
	ALarchZone* Zone = World->SpawnActorDeferred<ALarchZone>(StaticClass(), FTransform(InCorners[0]), InCaster, InCaster, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (Zone)
	{
		const FLarchMoveRow& Row = ULarchMoveLibrary::Get(InCaster, InMoveRow);
		Zone->Caster = InCaster;
		Zone->Kind = InKind;
		for (const FVector& Corner : InCorners)
		{
			Zone->Corners.Add(Corner);
		}
		Zone->Radius = InRadius;
		Zone->MoveRow = InMoveRow;
		Zone->RealAt = LarchCombat::ServerTime(InCaster) + Row.WarnTime;
		Zone->EndsAt = Zone->RealAt + FMath::Max(Row.ActiveTime, 0.1f);
		Zone->FinishSpawning(FTransform(InCorners[0]));
	}
	return Zone;
}

float ALarchZone::SecondsUntilReal() const
{
	return RealAt - LarchCombat::ServerTime(this);
}

FVector ALarchZone::GetMiddle() const
{
	FVector Sum = FVector::ZeroVector;
	for (const FVector_NetQuantize10& Corner : Corners)
	{
		Sum += Corner;
	}
	return Corners.Num() > 0 ? Sum / Corners.Num() : GetActorLocation();
}

bool ALarchZone::Covers(const FVector& Location, float Margin) const
{
	switch (Kind)
	{
	case ELarchZoneKind::Circle:
		return Corners.Num() >= 1 && FVector::Dist2D(Location, Corners[0]) <= Radius + Margin;
	case ELarchZoneKind::Strip:
		return Corners.Num() >= 2 && LarchRules::DistanceToSegment2D(Location, Corners[0], Corners[1]) <= Radius + Margin;
	default:
		return Corners.Num() >= 3 && LarchRules::IsInTriangle2D(Location, Corners[0], Corners[1], Corners[2], Margin);
	}
}

void ALarchZone::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	const float Now = LarchCombat::ServerTime(this);
	if (HasAuthority())
	{
		if (Now >= EndsAt || !Caster || Caster->IsKnockedOut())
		{
			Destroy();
			return;
		}
		if (Now >= RealAt)
		{
			HitWhoIsInside();
		}
	}
	if (GetNetMode() != NM_DedicatedServer)
	{
		Draw();
	}
}

void ALarchZone::HitWhoIsInside()
{
	const FLarchMoveRow& Row = ULarchMoveLibrary::Get(this, MoveRow);
	const float Now = GetWorld()->GetTimeSeconds();
	for (TActorIterator<ALarchCharacter> It(GetWorld()); It; ++It)
	{
		ALarchCharacter* Victim = *It;
		const FVector Place = Victim->GetActorLocation();
		// A jump over the marks, 80 cm high, is a jump over the blow.
		const bool bAbove = Place.Z - LarchNumbers::CapsuleHalfHeight > GetMiddle().Z + 80.0;
		const float* Before = LastHit.Find(Victim);
		if (bAbove || !LarchCombat::CanBeHitBy(Victim, Caster) || !Covers(Place, LarchNumbers::CapsuleRadius * 0.5f) || (Before && Now - *Before < (Kind == ELarchZoneKind::Strip ? 0.9f : 100.f)))
		{
			continue;
		}
		LastHit.Add(Victim, Now);

		FLarchHit Hit;
		Hit.Attacker = Caster;
		Hit.Victim = Victim;
		Hit.Location = Place - FVector(0.0, 0.0, 40.0);
		Hit.Damage = Row.Damage;
		Hit.bHeavy = true;
		Hit.bGuardable = Kind != ELarchZoneKind::Triangle;
		Hit.TakePushFrom(Row);
		if (Kind == ELarchZoneKind::Strip)
		{
			// Out by the side the victim came from.
			const FVector Along = (FVector(Corners[1]) - FVector(Corners[0])).GetSafeNormal2D();
			const FVector Across(-Along.Y, Along.X, 0.0);
			Hit.Direction = Across * (FVector::DotProduct(Place - FVector(Corners[0]), Across) >= 0.0 ? 1.0 : -1.0);
		}
		else
		{
			Hit.Direction = Place - GetMiddle();
		}
		LarchCombat::Apply(Hit);
	}
}

void ALarchZone::Draw()
{
	const uint8 Side = Caster ? Caster->GetSide() : 0;
	const float Until = SecondsUntilReal();
	const bool bReal = Until <= 0.f;
	const float Warn = FMath::Max(ULarchMoveLibrary::Get(this, MoveRow).WarnTime, 0.01f);
	const float Progress = FMath::Clamp(1.f - Until / Warn, 0.f, 1.f);
	const float Height = bReal ? 110.f : FMath::Lerp(35.f, 80.f, Progress);

	Marks->SetSide(Side);
	Marks->SetGlow(bReal ? 5.f : 1.f + Progress);
	Marks->Begin();
	const FVector Down(0.0, 0.0, 17.0);
	if (Kind == ELarchZoneKind::Circle && Corners.Num() >= 1)
	{
		Marks->AddRing(FVector(Corners[0]) - Down, Radius, Height, bReal);
		if (!bReal)
		{
			// A second ring that closes in is the clock.
			Marks->AddRing(FVector(Corners[0]) - Down, Radius * (1.f - Progress), 20.f, false);
		}
	}
	else if (Kind == ELarchZoneKind::Strip && Corners.Num() >= 2)
	{
		const FVector A = FVector(Corners[0]) - Down;
		const FVector B = FVector(Corners[1]) - Down;
		const FVector Along = (B - A).GetSafeNormal2D();
		const FVector Across = FVector(-Along.Y, Along.X, 0.0) * Radius;
		Marks->AddWall(A + Across, B + Across, Height * 0.8f, bReal);
		Marks->AddWall(A - Across, B - Across, Height * 0.8f, bReal);
	}
	else if (Corners.Num() >= 3)
	{
		for (int32 Index = 0; Index < 3; ++Index)
		{
			const FVector A = FVector(Corners[Index]) - Down;
			const FVector B = FVector(Corners[(Index + 1) % 3]) - Down;
			Marks->AddWall(A, B, Height, bReal);
			if (!bReal)
			{
				const FVector Middle = GetMiddle() - Down;
				Marks->AddWall(FMath::Lerp(A, Middle, Progress), FMath::Lerp(B, Middle, Progress), 20.f, false);
			}
		}
	}
	Marks->Commit();

	if (bReal && !bSoundedReal)
	{
		bSoundedReal = true;
		ALarchBurst::PlayZone(this, Kind, Corners, Radius, Side);
	}
}
