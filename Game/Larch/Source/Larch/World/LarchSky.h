#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "LarchSky.generated.h"

class UDirectionalLightComponent;
class UExponentialHeightFogComponent;
class UPostProcessComponent;
class USkyAtmosphereComponent;
class USkyLightComponent;
class UVolumetricCloudComponent;

/**
 * Late afternoon over the lake bed: a low warm sun, a real atmosphere, thin clouds, dust in the air,
 * and the grading of the picture. Built in code on every machine that draws.
 */
UCLASS(NotPlaceable, Transient)
class LARCH_API ALarchSky : public AActor
{
	GENERATED_BODY()

public:
	ALarchSky();

protected:
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<UDirectionalLightComponent> Sun;
	/** Soft light from beside the camera that only fighters and pieces receive, so that they never turn into black shapes. */
	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<UDirectionalLightComponent> Fill;
	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<USkyAtmosphereComponent> Atmosphere;
	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<USkyLightComponent> SkyLight;
	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<UExponentialHeightFogComponent> Dust;
	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<UVolumetricCloudComponent> Clouds;
	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<UPostProcessComponent> Picture;

private:
	int32 CloudQuality = -1;
};
