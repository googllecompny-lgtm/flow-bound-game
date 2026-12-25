#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "SpikeMoveData.generated.h"

/**
 * One move's numbers. Times are in seconds, distances in centimetres.
 * Designers tune these in Content/Data/SpikeMoves.csv; no code change is needed.
 * Offsets are measured from the centre of the character's capsule, never from a bone,
 * because a server does not update bones.
 */
USTRUCT(BlueprintType)
struct ARENASPIKE_API FSpikeMoveRow : public FTableRowBase
{
	GENERATED_BODY()

	/** Wind-up before the move releases. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Timing")
	float StartupTime = 0.f;

	/** Time after release before the character can act again. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Timing")
	float RecoveryTime = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Cost")
	float EnergyCost = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Hit")
	float Damage = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Projectile")
	float ProjectileSpeed = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Projectile")
	float ProjectileRadius = 0.f;

	/** 0 flies straight. 1 falls like a dropped object. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Projectile")
	float ProjectileGravityScale = 0.f;

	/** The shot is removed after travelling this far. Also the aim range. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Projectile")
	float MaxRange = 0.f;

	/** Where the shot leaves the character: forward, right and up of the capsule centre. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Projectile")
	float MuzzleForward = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Projectile")
	float MuzzleRight = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Projectile")
	float MuzzleUp = 0.f;

	/** How far a hit slides the target, and over how long. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Hit")
	float PushbackDistance = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Hit")
	float PushbackDuration = 0.f;

	/** How long the target cannot move, jump or use abilities. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Hit")
	float HitStunTime = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dash")
	float DashDistance = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dash")
	float DashDuration = 0.f;

	FVector GetMuzzleOffset() const { return FVector(MuzzleForward, MuzzleRight, MuzzleUp); }
};

/**
 * Holds the move table for one running game (each player's game and the server each have one).
 * The spike reads Content/Data/SpikeMoves.csv when play starts, so a number change needs only
 * a restart of Play, not a re-import in the editor. The real project should use a Data Table asset.
 */
UCLASS()
class ARENASPIKE_API USpikeMoveLibrary : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;

	/** Returns nullptr when the row does not exist. */
	const FSpikeMoveRow* FindMoveRow(FName RowName) const;

	/** Finds the library through any object that lives in a world, then the row. */
	static const FSpikeMoveRow* FindMove(const UObject* WorldContextObject, FName RowName);

private:
	void AddBuiltInDefaults();

	UPROPERTY(Transient)
	TObjectPtr<UDataTable> MoveTable;
};
