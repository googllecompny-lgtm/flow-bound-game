#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "LarchTypes.h"
#include "LarchPieceSet.generated.h"

class ALarchCharacter;
class ALarchPiece;

/** A fighter's three pieces: which are where, and what the server may do with them. Lives on the character. */
UCLASS()
class LARCH_API ULarchPieceSet : public UActorComponent
{
	GENERATED_BODY()

public:
	ULarchPieceSet();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	// Everywhere.
	const TArray<TObjectPtr<ALarchPiece>>& GetAll() const { return Pieces; }
	int32 NumHeld() const;
	int32 NumLodged(bool bCountPinned = false) const;
	TArray<ALarchPiece*> GetLodged(bool bCountPinned = false) const;
	/** The lying piece nearest to where the owner looks. */
	ALarchPiece* FindLodgedByView(const FVector& Eye, const FVector& Look, float MaxDistance) const;

	/**
	 * Where a throw from here at this place would really come down: on the ground, and in front of a
	 * wall if one is in the way.
	 */
	FVector SolveLanding(const FVector& From, const FVector& Wanted) const;

	// Server only.
	void SpawnPieces();
	void DestroyPieces();
	void TakeAllInHand();
	/** Throws the next held piece. False when there is none. */
	bool ThrowOne(const FVector& From, const FVector& Wanted);
	void KnockOneOut(const FVector& BlowDirection);

private:
	ALarchCharacter* GetFighter() const;

	UPROPERTY(Replicated)
	TArray<TObjectPtr<ALarchPiece>> Pieces;
};
