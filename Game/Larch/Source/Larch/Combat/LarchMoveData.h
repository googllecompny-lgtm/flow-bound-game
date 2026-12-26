#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "LarchMoveData.generated.h"

/**
 * One move's numbers. Times in seconds, distances in centimetres.
 * Tuned in Content/Data/LarchMoves.csv; no code change is needed, only a restart of the match.
 * Offsets are measured from the middle of the character's capsule, never from a bone, because a
 * server does not update bones.
 */
USTRUCT(BlueprintType)
struct LARCH_API FLarchMoveRow : public FTableRowBase
{
	GENERATED_BODY()

	/** Wind-up before the move takes effect. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Timing")
	float StartupTime = 0.f;

	/** Time after that before the character can act again. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Timing")
	float RecoveryTime = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Hit")
	float Damage = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Reach")
	float MinRange = 0.f;

	/** Also the aim range. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Reach")
	float MaxRange = 0.f;

	/** Of a shot, a thrown piece, a piece on its way home, or the dash. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Reach")
	float Speed = 0.f;

	/** Of a shot or piece; for the line, half its width. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Reach")
	float Radius = 0.f;

	/** How long the marks stand dashed before the move is real. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Timing")
	float WarnTime = 0.f;

	/** How long the move stays real. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Timing")
	float ActiveTime = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Hit")
	float PushbackDistance = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Hit")
	float PushbackDuration = 0.f;

	/** How long the target cannot act. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Hit")
	float HitStunTime = 0.f;

	/** Dash charges the move spends. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Cost")
	float DashCost = 0.f;

	/** Where a shot leaves the character: forward, right and up of the capsule's middle. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Reach")
	float MuzzleForward = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Reach")
	float MuzzleRight = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Reach")
	float MuzzleUp = 0.f;

	FVector GetMuzzleOffset() const { return FVector(MuzzleForward, MuzzleRight, MuzzleUp); }
};

/** Holds the move table for one running game (each player's game and the server each have one). */
UCLASS()
class LARCH_API ULarchMoveLibrary : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;

	/** The row, found through any object that lives in a world. Never null: a missing row gives a harmless empty one and one line in the log. */
	static const FLarchMoveRow& Get(const UObject* WorldContextObject, FName RowName);

	/** The dash belongs to how moving feels, so its length and time come from Character/LarchFeel and not from the table. */
	static void SetDash(const UObject* WorldContextObject, float Distance, float Seconds);

private:
	UPROPERTY(Transient)
	TObjectPtr<UDataTable> MoveTable;
};
