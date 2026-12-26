#pragma once

#include "CoreMinimal.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "LarchMarks.generated.h"

/**
 * The upright marks on the ground that say where something will hit. One grammar for everything:
 * dashed means "coming", solid means "real now". Side one has single marks, side two double ones,
 * so the owner can be told without the colour.
 *
 * Use: Begin, then any number of Add calls in world space, then Commit. Cheap enough for every frame.
 */
UCLASS()
class LARCH_API ULarchMarks : public UInstancedStaticMeshComponent
{
	GENERATED_BODY()

public:
	ULarchMarks();

	void SetSide(uint8 NewSide);
	/** 1 is normal. More glows. */
	void SetGlow(float Glow);

	void Begin();
	/** A row of upright marks from A to B, standing on the ground at their height. Solid leaves no gaps. */
	void AddWall(const FVector& A, const FVector& B, float Height, bool bSolid);
	void AddRing(const FVector& Centre, float Radius, float Height, bool bSolid);
	/** One mark. Size is length, thickness, height; Location is the middle of its foot. */
	void AddMark(const FVector& Location, float Yaw, const FVector& Size);
	void Commit();

private:
	void AddDash(const FVector& Foot, float Yaw, float Length, float Height);

	uint8 Side = 0;
	TArray<FTransform> Transforms;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> Look;
};
