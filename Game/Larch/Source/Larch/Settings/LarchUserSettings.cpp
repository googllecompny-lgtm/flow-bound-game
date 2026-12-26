#include "Settings/LarchUserSettings.h"
#include "AudioDevice.h"
#include "Engine/Engine.h"
#include "HAL/IConsoleManager.h"
#include "Larch.h"
#include "Misc/App.h"

ULarchUserSettings* ULarchUserSettings::Get()
{
	return GEngine ? Cast<ULarchUserSettings>(GEngine->GetGameUserSettings()) : nullptr;
}

void ULarchUserSettings::SetToDefaults()
{
	Super::SetToDefaults();
	Preset = ELarchPreset::High;
	bHasChosen = false;
	LookSpeed = 1.f;
	bInvertLook = false;
	FieldOfView = 82.f;
	CameraShake = 1.f;
	HitFlash = 1.f;
	MasterVolume = 0.8f;
	MusicVolume = 0.6f;
	bShowKeys = true;
	SetVSyncEnabled(false);
	SetFullscreenMode(EWindowMode::WindowedFullscreen);
}

void ULarchUserSettings::ApplyPreset(ELarchPreset NewPreset)
{
	Preset = NewPreset;
	// The engine's levels: 0 Low, 1 Medium, 2 High, 3 Epic, 4 Cinematic. What each switches is in
	// Config/DefaultScalability.ini.
	SetOverallScalabilityLevel(static_cast<int32>(NewPreset));
	if (NewPreset == ELarchPreset::Ultra)
	{
		// Textures and shadows one step higher still: they are what 4K shows first.
		SetTextureQuality(4);
		SetShadowQuality(4);
	}
	// Temporal Super Resolution builds the full picture from a smaller one. Ultra and Cinematic render every pixel.
	const float Scale = NewPreset == ELarchPreset::Low ? 67.f : NewPreset == ELarchPreset::Medium ? 75.f : NewPreset == ELarchPreset::High ? 77.f : 100.f;
	SetResolutionScaleValueEx(Scale);
}

void ULarchUserSettings::ChooseForThisPC()
{
	SetScreenResolution(GetDesktopResolution());
	SetFullscreenMode(EWindowMode::WindowedFullscreen);

	// A short benchmark. 100 is about a GTX 1060 in the engine's own scale.
	RunHardwareBenchmark(10, 1.f, 1.f);
	const float Graphics = GetLastGPUBenchmarkResult();
	// What is left of it for every 1920 x 1080 dots of the screen. Measured: an RTX 3050 laptop card scores 177 and
	// draws High at 65 pictures a second at that size. The other limits are guesses around that.
	const FIntPoint Size = GetScreenResolution();
	const float Share = Graphics * (1920.f * 1080.f) / FMath::Max(static_cast<float>(Size.X) * Size.Y, 1.f);
	ApplyPreset(Graphics <= 0.f ? ELarchPreset::Medium : Share < 110.f ? ELarchPreset::Low : Share < 165.f ? ELarchPreset::Medium : Share < 480.f ? ELarchPreset::High : ELarchPreset::Ultra);
	bHasChosen = true;
	UE_LOG(LogLarch, Log, TEXT("Graphics: benchmark %.0f, preset %d, %d x %d."), Graphics, static_cast<int32>(Preset), GetScreenResolution().X, GetScreenResolution().Y);
}

void ULarchUserSettings::ApplyNonResolutionSettings()
{
	Super::ApplyNonResolutionSettings();
	// Not FApp::SetVolumeMultiplier: Windows sets that one anew every frame, for "in front or not".
	if (FAudioDeviceHandle Audio = GEngine ? GEngine->GetMainAudioDevice() : FAudioDeviceHandle())
	{
		Audio->SetTransientPrimaryVolume(FMath::Clamp(MasterVolume, 0.f, 1.f));
	}
	FApp::SetUnfocusedVolumeMultiplier(0.f);

	// Temporal Super Resolution makes the sharpest picture, but on a small card it alone costs a third of the time
	// for one (5.3 ms on an RTX 3050 laptop at 1920 x 1080). Low and Medium use the older, cheap way.
	static IConsoleVariable* Smoothing = IConsoleManager::Get().FindConsoleVariable(TEXT("r.AntiAliasingMethod"));
	if (Smoothing)
	{
		Smoothing->Set(Preset <= ELarchPreset::Medium ? 2 : 4, ECVF_SetByCode);
	}
}

void ULarchUserSettings::SaveSettings()
{
	if (!bUnsaved)
	{
		Super::SaveSettings();
	}
}

float ULarchUserSettings::GetLookSpeed()
{
	const ULarchUserSettings* Settings = Get();
	return Settings ? FMath::Clamp(Settings->LookSpeed, 0.1f, 5.f) : 1.f;
}

bool ULarchUserSettings::IsLookInverted()
{
	const ULarchUserSettings* Settings = Get();
	return Settings && Settings->bInvertLook;
}

float ULarchUserSettings::GetFieldOfView()
{
	const ULarchUserSettings* Settings = Get();
	return Settings ? FMath::Clamp(Settings->FieldOfView, 65.f, 105.f) : 82.f;
}

float ULarchUserSettings::GetShakeScale()
{
	const ULarchUserSettings* Settings = Get();
	return Settings ? FMath::Clamp(Settings->CameraShake, 0.f, 1.f) : 1.f;
}

float ULarchUserSettings::GetFlashScale()
{
	const ULarchUserSettings* Settings = Get();
	return Settings ? FMath::Clamp(Settings->HitFlash, 0.f, 1.f) : 1.f;
}
