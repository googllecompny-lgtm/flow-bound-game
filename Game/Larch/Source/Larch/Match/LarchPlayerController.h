#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "Match/LarchLesson.h"
#include "Match/LarchPilot.h"
#include "LarchTypes.h"
#include "LarchPlayerController.generated.h"

class ALarchMenuScene;
class UAudioComponent;
class SLarchHud;
class SLarchMenu;

/** The player behind the fighter: the interface, the menus, and the way from one match to the next. */
UCLASS()
class LARCH_API ALarchPlayerController : public APlayerController
{
	GENERATED_BODY()

public:
	ALarchPlayerController();

	virtual void PlayerTick(float DeltaTime) override;
	virtual void Tick(float DeltaTime) override;

	// Called by the menu. -----------------------------------------------------------------------------
	/** Starts a match on this PC with these options (Match/LarchGameMode.h). */
	void StartMatch(const FString& Options);
	void JoinMatch(const FString& Address);
	void LeaveToMenu();
	void AskForRematch();
	void CloseMenu();
	void QuitGame();
	void ShowElement(int32 Figure, ELarchElement Element);

	/** The guided training, while it runs. */
	const FLarchLesson* GetLesson() const { return Lesson.Get(); }

	static const TCHAR* LevelName() { return TEXT("/Engine/Maps/Entry"); }

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void SetupInputComponent() override;

private:
	void TogglePause();
	void ToggleKeys();
	void SkipGoal();
	void TuneFeel();
	void UpdateMusic(float DeltaTime);
	void PlayPhaseMusic(const class ALarchGameState& State);
	void OpenMenu(int32 Page);
	void SetMenuInput(bool bMenuIsOpen);

	UFUNCTION(Server, Reliable)
	void ServerWantsRematch();

	TSharedPtr<SLarchHud> Hud;
	TSharedPtr<SLarchMenu> Menu;

	UPROPERTY(Transient)
	TObjectPtr<ALarchMenuScene> Scene;

	ELarchPhase ShownPhase = ELarchPhase::WaitingForPlayers;
	float PhaseSince = 0.f;
	bool bResultShown = false;
	bool bMenuOpen = false;
	bool bFirstLook = true;
	int32 LastCount = 0;

	TSharedPtr<FLarchLesson> Lesson;

	/** The calm layer and the one for a close fight run side by side; only their loudness changes. */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UAudioComponent>> Music;
	float MusicLevel[2] = { 0.f, 0.f };
	float Danger = 0.f;

	/**
	 * With -LarchShots on the command line: saves pictures of a match and closes (tools/larch/larch.ps1 shots).
	 * -LarchShotCount= and -LarchShotEvery= (seconds) set how many and how often.
	 */
	void TakeShots(float DeltaTime);
	bool bTakesShots = false;
	int32 ShotsWanted = 8;
	float ShotEvery = 1.5f;
	float ShotWait = 1.5f;
	int32 ShotsTaken = 0;
	bool bPageShown = false;
#if !UE_BUILD_SHIPPING
	/** With -LarchPilot: plays without a person, for tests. */
	TUniquePtr<FLarchPilot> Pilot;
	bool bPilotAsked = false;
#endif
};
