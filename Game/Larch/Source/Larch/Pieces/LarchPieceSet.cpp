#include "Pieces/LarchPieceSet.h"
#include "Character/LarchCharacter.h"
#include "Combat/LarchMoveData.h"
#include "Combat/LarchRules.h"
#include "Engine/World.h"
#include "Net/UnrealNetwork.h"
#include "Pieces/LarchPiece.h"

ULarchPieceSet::ULarchPieceSet()
{
	PrimaryComponentTick.bCanEverTick = false;
	SetIsReplicatedByDefault(true);
}

void ULarchPieceSet::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ULarchPieceSet, Pieces);
}

ALarchCharacter* ULarchPieceSet::GetFighter() const
{
	return Cast<ALarchCharacter>(GetOwner());
}

int32 ULarchPieceSet::NumHeld() const
{
	int32 Count = 0;
	for (const ALarchPiece* Piece : Pieces)
	{
		Count += Piece && Piece->IsHeld() ? 1 : 0;
	}
	return Count;
}

TArray<ALarchPiece*> ULarchPieceSet::GetLodged(bool bCountPinned) const
{
	TArray<ALarchPiece*> Lodged;
	for (ALarchPiece* Piece : Pieces)
	{
		if (Piece && Piece->IsLodged() && (bCountPinned || !Piece->IsPinned()))
		{
			Lodged.Add(Piece);
		}
	}
	return Lodged;
}

int32 ULarchPieceSet::NumLodged(bool bCountPinned) const
{
	return GetLodged(bCountPinned).Num();
}

ALarchPiece* ULarchPieceSet::FindLodgedByView(const FVector& Eye, const FVector& Look, float MaxDistance) const
{
	ALarchPiece* Best = nullptr;
	double BestScore = -2.0;
	const AActor* Fighter = GetOwner();
	for (ALarchPiece* Piece : GetLodged())
	{
		if (Fighter && FVector::Dist(Piece->GetActorLocation(), Fighter->GetActorLocation()) > MaxDistance)
		{
			continue;
		}
		const double Score = FVector::DotProduct((Piece->GetActorLocation() - Eye).GetSafeNormal(), Look);
		if (Score > BestScore)
		{
			Best = Piece;
			BestScore = Score;
		}
	}
	return Best;
}

FVector ULarchPieceSet::SolveLanding(const FVector& From, const FVector& Wanted) const
{
	const UWorld* World = GetWorld();
	if (!World)
	{
		return Wanted;
	}
	const FCollisionObjectQueryParams Ground(ECC_WorldStatic);
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(LarchLanding), false, GetOwner());

	// Follow the arc in short steps. If something solid is in the way, the piece drops in front of it.
	FVector Place = Wanted;
	const float Apex = LarchRules::ThrowApex(FVector::Dist(From, Wanted));
	FVector Before = From;
	constexpr int32 Steps = 16;
	for (int32 Step = 1; Step < Steps; ++Step)
	{
		const FVector Next = LarchRules::ArcPoint(From, Wanted, Apex, static_cast<float>(Step) / Steps);
		FHitResult Hit;
		if (World->SweepSingleByObjectType(Hit, Before, Next, FQuat::Identity, Ground, FCollisionShape::MakeSphere(ALarchPiece::BodyRadius), Params))
		{
			// On top of something is a fine place to lie; its side is not.
			Place = Hit.ImpactNormal.Z > 0.7f ? FVector(Hit.Location) : FVector(Hit.Location) + FVector(Hit.ImpactNormal) * 25.0;
			break;
		}
		Before = Next;
	}

	FHitResult Floor;
	if (World->LineTraceSingleByObjectType(Floor, Place + FVector(0.0, 0.0, 60.0), Place - FVector(0.0, 0.0, 2000.0), Ground, Params))
	{
		Place = Floor.ImpactPoint;
	}
	return Place + FVector(0.0, 0.0, ALarchPiece::BodyRadius);
}

void ULarchPieceSet::SpawnPieces()
{
	UWorld* World = GetWorld();
	ALarchCharacter* Fighter = GetFighter();
	if (!World || !Fighter || !Fighter->HasAuthority() || Pieces.Num() > 0)
	{
		return;
	}
	for (int32 Slot = 0; Slot < LarchNumbers::PiecesPerFighter; ++Slot)
	{
		FActorSpawnParameters Parameters;
		Parameters.Owner = Fighter;
		Parameters.Instigator = Fighter;
		Parameters.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		if (ALarchPiece* Piece = World->SpawnActor<ALarchPiece>(Fighter->GetActorLocation(), FRotator::ZeroRotator, Parameters))
		{
			Piece->Init(Fighter, Slot);
			Pieces.Add(Piece);
		}
	}
}

void ULarchPieceSet::DestroyPieces()
{
	for (ALarchPiece* Piece : Pieces)
	{
		if (Piece)
		{
			Piece->Destroy();
		}
	}
	Pieces.Reset();
}

void ULarchPieceSet::TakeAllInHand()
{
	for (ALarchPiece* Piece : Pieces)
	{
		if (Piece)
		{
			Piece->PutInHand();
		}
	}
}

bool ULarchPieceSet::ThrowOne(const FVector& From, const FVector& Wanted)
{
	for (ALarchPiece* Piece : Pieces)
	{
		if (Piece && Piece->IsHeld())
		{
			Piece->Throw(From, SolveLanding(From, Wanted));
			return true;
		}
	}
	return false;
}

void ULarchPieceSet::KnockOneOut(const FVector& BlowDirection)
{
	const AActor* Fighter = GetOwner();
	for (ALarchPiece* Piece : Pieces)
	{
		if (Fighter && Piece && Piece->IsHeld())
		{
			// A few metres behind the defender, a little to one side.
			const FVector Way = FVector(BlowDirection.X, BlowDirection.Y, 0.0).GetSafeNormal().RotateAngleAxis(FMath::FRandRange(-35.f, 35.f), FVector::UpVector);
			Piece->KnockOut(SolveLanding(Piece->GetActorLocation(), Fighter->GetActorLocation() + Way * 330.0));
			return;
		}
	}
}
