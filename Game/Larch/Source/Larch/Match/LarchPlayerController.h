#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "LarchTypes.h"
#include "LarchPlayerController.generated.h"

class ALarchMenuScene;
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

	// Called by the menu. -----------------------------------------------------------------------------
	/** Starts a match on this PC with these options (Match/LarchGameMode.h). */
	void StartMatch(const FString& Options);
	void JoinMatch(const FString& Address);
	void LeaveToMenu();
	void AskForRematch();
	void CloseMenu();
	void QuitGame();
	void ShowElement(int32 Figure, ELarchElement Element);

	static const TCHAR* LevelName() { return TEXT("/Engine/Maps/Entry"); }

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void SetupInputComponent() override;

private:
	void TogglePause();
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

	/** With -LarchShots on the command line: saves four pictures of a match and closes (tools/larch/larch.ps1 shots). */
	void TakeShots(float SecondsFighting);
	bool bTakesShots = false;
	int32 ShotsTaken = 0;
};
