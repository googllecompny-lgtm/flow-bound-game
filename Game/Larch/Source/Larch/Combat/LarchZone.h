#pragma once

#include "CoreMinimal.h"
#include "Engine/NetSerialization.h"
#include "GameFramework/Actor.h"
#include "LarchTypes.h"
#include "LarchZone.generated.h"

class ALarchCharacter;
class ULarchMarks;

/**
 * A piece of ground that is about to be hit: the point, the line or the triangle. First its marks
 * stand dashed (WarnTime), then they are solid and it hits whoever is inside (ActiveTime).
 * The server decides; every machine draws the same marks from the same numbers.
 */
UCLASS()
class LARCH_API ALarchZone : public AActor
{
	GENERATED_BODY()

public:
	ALarchZone();

	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** Server. Corners: one for a circle, two for a strip, three for a triangle. MoveRow gives all other numbers. */
	static ALarchZone* Place(ALarchCharacter* Caster, ELarchZoneKind Kind, const TArray<FVector>& Corners, float Radius, FName MoveRow);

	/** True when somebody standing here would be hit. Bots ask too. */
	bool Covers(const FVector& Location, float Margin = 0.f) const;
	ELarchZoneKind GetKind() const { return Kind; }
	ALarchCharacter* GetCaster() const { return Caster; }
	/** Seconds until it becomes real. Negative once it is. */
	float SecondsUntilReal() const;
	FVector GetMiddle() const;
	const TArray<FVector_NetQuantize10>& GetCorners() const { return Corners; }

private:
	void HitWhoIsInside();
	void Draw();

	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<ULarchMarks> Marks;

	UPROPERTY(Replicated)
	TObjectPtr<ALarchCharacter> Caster;
	UPROPERTY(Replicated)
	ELarchZoneKind Kind = ELarchZoneKind::Circle;
	UPROPERTY(Replicated)
	TArray<FVector_NetQuantize10> Corners;
	UPROPERTY(Replicated)
	float Radius = 0.f;
	UPROPERTY(Replicated)
	FName MoveRow;
	UPROPERTY(Replicated)
	float RealAt = 0.f;
	UPROPERTY(Replicated)
	float EndsAt = 0.f;

	/** Server: when somebody was last hit by it. A line hits again, but not every tick. */
	TMap<TWeakObjectPtr<ALarchCharacter>, float> LastHit;
	bool bSoundedReal = false;
};
