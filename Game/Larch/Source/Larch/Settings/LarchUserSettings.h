#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameUserSettings.h"
#include "LarchUserSettings.generated.h"

/** The graphics presets of the settings screen. */
UENUM()
enum class ELarchPreset : uint8
{
	/** For a GTX 1060 class card at 1920 x 1080. */
	Low,
	Medium,
	/** Lumen light and virtual shadows. */
	High,
	/** Everything, at the full resolution of the screen. Made for 3840 x 2160. */
	Ultra,
	/** For pictures and the fastest cards. */
	Cinematic
};

/** Everything a player can set. Saved by the engine in GameUserSettings.ini. */
UCLASS()
class LARCH_API ULarchUserSettings : public UGameUserSettings
{
	GENERATED_BODY()

public:
	static ULarchUserSettings* Get();

	/** Sets every quality level at once. The resolution stays as it is. */
	void ApplyPreset(ELarchPreset Preset);
	ELarchPreset GetPreset() const { return Preset; }
	/** First start: a preset by what the graphics card can do, the screen's own resolution, borderless. */
	void ChooseForThisPC();
	bool HasChosen() const { return bHasChosen; }

	virtual void SetToDefaults() override;
	virtual void ApplyNonResolutionSettings() override;
	virtual void SaveSettings() override;

	/** For a test run: whatever is set from now on is not written to the player's file. */
	void KeepUnsaved() { bUnsaved = true; }

	// Read every frame by the camera and the input. Safe before the settings exist.
	static float GetLookSpeed();
	static bool IsLookInverted();
	static float GetFieldOfView();
	static float GetShakeScale();
	static float GetFlashScale();

	UPROPERTY(Config)
	float LookSpeed = 1.f;
	UPROPERTY(Config)
	bool bInvertLook = false;
	UPROPERTY(Config)
	float FieldOfView = 82.f;
	/** 0 switches it off. */
	UPROPERTY(Config)
	float CameraShake = 1.f;
	UPROPERTY(Config)
	float HitFlash = 1.f;
	UPROPERTY(Config)
	float MasterVolume = 0.8f;
	UPROPERTY(Config)
	float MusicVolume = 0.6f;
	/** The list of keys at the edge of the picture. H switches it. */
	UPROPERTY(Config)
	bool bShowKeys = true;

private:
	bool bUnsaved = false;

	UPROPERTY(Config)
	ELarchPreset Preset = ELarchPreset::High;
	UPROPERTY(Config)
	bool bHasChosen = false;
};
