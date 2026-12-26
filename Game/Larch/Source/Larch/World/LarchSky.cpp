#include "World/LarchSky.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/VolumetricCloudComponent.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "Scalability.h"

ALarchSky::ALarchSky()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork; // after the camera has moved
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));

	// The sun stands low and to the side, so that every crack in the ground and every fold has a shadow,
	// and neither fighter looks straight into it.
	Sun = CreateDefaultSubobject<UDirectionalLightComponent>(TEXT("Sun"));
	Sun->SetupAttachment(GetRootComponent());
	Sun->SetMobility(EComponentMobility::Movable);
	Sun->SetRelativeRotation(FRotator(-10.f, -118.f, 0.f)); // the art is made for this sun: 10 degrees high, seen towards yaw 62
	Sun->Intensity = 13.f;
	Sun->bUseTemperature = true;
	Sun->Temperature = 5200.f;
	Sun->LightSourceAngle = 0.8f;
	Sun->bAtmosphereSunLight = true;
	Sun->DynamicShadowDistanceMovableLight = 12000.f;
	Sun->DynamicShadowCascades = 4;
	Sun->bCastCloudShadows = false;
	Sun->bEnableLightShaftBloom = true;
	Sun->BloomScale = 0.12f;
	Sun->VolumetricScatteringIntensity = 1.6f;

	Fill = CreateDefaultSubobject<UDirectionalLightComponent>(TEXT("Fill"));
	Fill->SetupAttachment(GetRootComponent());
	Fill->SetMobility(EComponentMobility::Movable);
	Fill->SetUsingAbsoluteRotation(true);
	Fill->Intensity = 3.2f;
	Fill->bUseTemperature = true;
	Fill->Temperature = 7200.f;
	Fill->SetCastShadows(false);
	Fill->bAtmosphereSunLight = false;
	Fill->ForwardShadingPriority = -1;
	Fill->VolumetricScatteringIntensity = 0.f;
	Fill->IndirectLightingIntensity = 0.f;
	Fill->LightingChannels.bChannel0 = false;
	Fill->LightingChannels.bChannel1 = true;

	Atmosphere = CreateDefaultSubobject<USkyAtmosphereComponent>(TEXT("Atmosphere"));
	Atmosphere->SetupAttachment(GetRootComponent());

	SkyLight = CreateDefaultSubobject<USkyLightComponent>(TEXT("SkyLight"));
	SkyLight->SetupAttachment(GetRootComponent());
	SkyLight->SetMobility(EComponentMobility::Movable);
	SkyLight->bRealTimeCapture = true;
	SkyLight->Intensity = 1.5f;

	Dust = CreateDefaultSubobject<UExponentialHeightFogComponent>(TEXT("Dust"));
	Dust->SetupAttachment(GetRootComponent());
	Dust->FogDensity = 0.012f;
	Dust->FogHeightFalloff = 0.12f;
	Dust->StartDistance = 1500.f;

	Clouds = CreateDefaultSubobject<UVolumetricCloudComponent>(TEXT("Clouds"));
	Clouds->SetupAttachment(GetRootComponent());

	Picture = CreateDefaultSubobject<UPostProcessComponent>(TEXT("Picture"));
	Picture->SetupAttachment(GetRootComponent());
	Picture->bUnbound = true;
	FPostProcessSettings& Look = Picture->Settings;
	Look.bOverride_AutoExposureMinBrightness = true;
	Look.AutoExposureMinBrightness = 0.6f;
	Look.bOverride_AutoExposureMaxBrightness = true;
	Look.AutoExposureMaxBrightness = 2.2f;
	Look.bOverride_AutoExposureBias = true;
	Look.AutoExposureBias = 0.35f;
	Look.bOverride_BloomIntensity = true;
	Look.BloomIntensity = 0.55f;
	Look.bOverride_VignetteIntensity = true;
	Look.VignetteIntensity = 0.35f;
	Look.bOverride_MotionBlurAmount = true;
	Look.MotionBlurAmount = 0.f; // a duel is read from sharp pictures
	Look.bOverride_ColorSaturation = true;
	Look.ColorSaturation = FVector4(1.02, 1.0, 0.98, 1.0);
	Look.bOverride_ColorContrast = true;
	Look.ColorContrast = FVector4(1.06, 1.06, 1.06, 1.0);
	// Cool shadows against warm light.
	Look.bOverride_ColorGainShadows = true;
	Look.ColorGainShadows = FVector4(0.95, 0.99, 1.07, 1.0);
	Look.bOverride_ColorGainHighlights = true;
	Look.ColorGainHighlights = FVector4(1.04, 1.01, 0.95, 1.0);
	Look.bOverride_AmbientOcclusionIntensity = true;
	Look.AmbientOcclusionIntensity = 0.6f;
	Look.bOverride_Sharpen = true;
	Look.Sharpen = 0.35f;
}

void ALarchSky::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	// The clouds were the dearest thing in the picture: 6.7 of 15 ms on an RTX 3050 laptop. A third of the steps through
	// them looks nearly the same from the ground.
	const int32 Quality = Scalability::GetQualityLevels().EffectsQuality;
	if (Quality != CloudQuality)
	{
		CloudQuality = Quality;
		const float Steps = Quality >= 3 ? 1.f : Quality == 2 ? 0.6f : 0.3f;
		Clouds->SetViewSampleCountScale(Steps);
		Clouds->SetReflectionViewSampleCountScale(Steps * 0.5f);
	}

	const APlayerController* Player = GetWorld()->GetFirstPlayerController();
	if (Player && Player->PlayerCameraManager)
	{
		// From over the camera's left shoulder.
		Fill->SetWorldRotation(FRotator(-24.f, Player->PlayerCameraManager->GetCameraRotation().Yaw + 32.f, 0.f));
	}
}

void ALarchSky::BeginPlay()
{
	Super::BeginPlay();
	Dust->SetVolumetricFog(true);
	Dust->SetVolumetricFogScatteringDistribution(0.6f);
	Dust->SetVolumetricFogExtinctionScale(1.2f);
	Dust->SetVolumetricFogDistance(9000.f);
	Dust->SetFogInscatteringColor(FLinearColor(0.36f, 0.31f, 0.26f));

	// The engine's own simple cloud material. Without it there are simply no clouds.
	if (UMaterialInterface* Cloud = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud_Inst.m_SimpleVolumetricCloud_Inst"), nullptr, LOAD_NoWarn | LOAD_Quiet))
	{
		Clouds->SetMaterial(Cloud);
	}
	else
	{
		Clouds->SetVisibility(false);
	}
}
