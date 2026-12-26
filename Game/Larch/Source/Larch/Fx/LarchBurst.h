#pragma once

#include "CoreMinimal.h"
#include "Engine/NetSerialization.h"
#include "GameFramework/Actor.h"
#include "LarchTypes.h"
#include "LarchBurst.generated.h"

class UMaterialInstanceDynamic;
class UPointLightComponent;
class UStaticMeshComponent;

/**
 * One effect: a handful of small solid shapes that fly, grow and wear away (docs/art/vfx-kit.md),
 * a flash of light for the big ones, and the sound. Exists on the machine that shows it only and
 * removes itself. The gameplay layer is never reduced; the decoration follows the effects quality.
 */
UCLASS(NotPlaceable, Transient)
class LARCH_API ALarchBurst : public AActor
{
	GENERATED_BODY()

public:
	ALarchBurst();

	static void PlayImpact(const UObject* WorldContext, ELarchImpact Impact, const FVector& Location, const FVector& Direction, uint8 Side);
	static void PlayZone(const UObject* WorldContext, ELarchZoneKind Kind, const TArray<FVector_NetQuantize10>& Corners, float Radius, uint8 Side);
	/** A sound by name, if it has been imported. */
	static void PlaySound(const UObject* WorldContext, const TCHAR* Name, const FVector& Location, float Volume = 1.f);

	virtual void Tick(float DeltaSeconds) override;

private:
	struct FSpark
	{
		TWeakObjectPtr<UStaticMeshComponent> Shape;
		TWeakObjectPtr<UMaterialInstanceDynamic> Look;
		FVector Velocity = FVector::ZeroVector;
		FVector StartSize = FVector::OneVector;
		FVector EndSize = FVector::OneVector;
		FRotator Turn = FRotator::ZeroRotator;
		float Gravity = 0.f;
		float Drag = 0.f;
		float Delay = 0.f;
		float Life = 0.3f;
		/** The wear at the start; it goes to 1 (gone) at the end. */
		float StartErosion = 0.f;
	};

	static ALarchBurst* Make(const UObject* WorldContext, const FVector& Location);
	FSpark* Add(const TCHAR* Mesh, const TCHAR* StandIn, const FLinearColor& Colour, float Glow, const FVector& Offset, const FRotator& Rotation);
	void AddChips(int32 Count, const FVector& Direction, float Speed, float Size, const FLinearColor& Colour, float Glow);
	void AddFlash(const FLinearColor& Colour, float Brightness);

	UPROPERTY(Transient)
	TObjectPtr<UPointLightComponent> Flash;

	TArray<FSpark> Sparks;
	float Age = 0.f;
	float FlashBrightness = 0.f;
};
