#include "Match/LarchPlayerController.h"
#include "Components/InputComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Larch.h"
#include "Match/LarchGameMode.h"
#include "Match/LarchGameState.h"
#include "Match/LarchPlayerState.h"
#include "Settings/LarchUserSettings.h"
#include "UI/SLarchHud.h"
#include "UI/SLarchMenu.h"
#include "World/LarchMenuScene.h"

ALarchPlayerController::ALarchPlayerController()
{
	bAutoManageActiveCameraTarget = true;
}

void ALarchPlayerController::BeginPlay()
{
	Super::BeginPlay();
	UGameViewportClient* Viewport = IsLocalController() ? GetWorld()->GetGameViewport() : nullptr;
	if (!Viewport)
	{
		return;
	}
	if (ULarchUserSettings* Settings = ULarchUserSettings::Get())
	{
		if (!Settings->HasChosen())
		{
			Settings->ChooseForThisPC();
		}
		Settings->ApplySettings(false);
	}
	Hud = SNew(SLarchHud).Owner(this);
	Viewport->AddViewportWidgetContent(Hud.ToSharedRef(), 0);
	Menu = SNew(SLarchMenu).Owner(this);
	Menu->SetVisibility(EVisibility::Collapsed);
	Viewport->AddViewportWidgetContent(Menu.ToSharedRef(), 10);
	SetMenuInput(false);
}

void ALarchPlayerController::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (UGameViewportClient* Viewport = GetWorld() ? GetWorld()->GetGameViewport() : nullptr)
	{
		if (Hud.IsValid()) { Viewport->RemoveViewportWidgetContent(Hud.ToSharedRef()); }
		if (Menu.IsValid()) { Viewport->RemoveViewportWidgetContent(Menu.ToSharedRef()); }
	}
	Hud.Reset();
	Menu.Reset();
	Super::EndPlay(EndPlayReason);
}

void ALarchPlayerController::SetupInputComponent()
{
	Super::SetupInputComponent();
	InputComponent->BindKey(EKeys::Escape, IE_Pressed, this, &ALarchPlayerController::TogglePause);
	InputComponent->BindKey(EKeys::Gamepad_Special_Right, IE_Pressed, this, &ALarchPlayerController::TogglePause);
}

void ALarchPlayerController::PlayerTick(float DeltaTime)
{
	Super::PlayerTick(DeltaTime);
	const ALarchGameState* State = GetWorld()->GetGameState<ALarchGameState>();
	if (!State || !Menu.IsValid())
	{
		return;
	}
	if (State->Phase != ShownPhase || bFirstLook)
	{
		bFirstLook = false;
		ShownPhase = State->Phase;
		PhaseSince = GetWorld()->GetTimeSeconds();
		bResultShown = false;
		if (ShownPhase == ELarchPhase::Menu)
		{
			Scene = GetWorld()->SpawnActor<ALarchMenuScene>();
			SetViewTarget(Scene);
			Hud->SetVisibility(EVisibility::Collapsed);
			OpenMenu(SLarchMenu::PageMain);
		}
		else if (ShownPhase == ELarchPhase::Countdown && bMenuOpen)
		{
			CloseMenu(); // a rematch has begun
		}
	}
	if (ShownPhase == ELarchPhase::MatchOver && !bResultShown && GetWorld()->GetTimeSeconds() - PhaseSince > 2.4f)
	{
		bResultShown = true;
		OpenMenu(SLarchMenu::PageResult);
	}
}

void ALarchPlayerController::SetMenuInput(bool bMenuIsOpen)
{
	bMenuOpen = bMenuIsOpen;
	bShowMouseCursor = bMenuIsOpen;
	if (bMenuIsOpen && Menu.IsValid())
	{
		FInputModeUIOnly Mode;
		Mode.SetWidgetToFocus(Menu);
		SetInputMode(Mode);
		FlushPressedKeys();
	}
	else
	{
		SetInputMode(FInputModeGameOnly());
	}
}

void ALarchPlayerController::OpenMenu(int32 Page)
{
	if (Menu.IsValid())
	{
		Menu->Open(Page);
		Menu->SetVisibility(EVisibility::Visible);
		SetMenuInput(true);
	}
}

void ALarchPlayerController::CloseMenu()
{
	if (Menu.IsValid() && ShownPhase != ELarchPhase::Menu)
	{
		Menu->SetVisibility(EVisibility::Collapsed);
		SetMenuInput(false);
	}
}

void ALarchPlayerController::TogglePause()
{
	if (ShownPhase == ELarchPhase::Menu)
	{
		return;
	}
	if (bMenuOpen)
	{
		CloseMenu();
	}
	else
	{
		OpenMenu(SLarchMenu::PagePause); // a duel does not stop for it
	}
}

void ALarchPlayerController::StartMatch(const FString& Options)
{
	UGameplayStatics::OpenLevel(this, LevelName(), true, TEXT("Play=1") + Options);
}

void ALarchPlayerController::JoinMatch(const FString& Address)
{
	ClientTravel(Address.TrimStartAndEnd(), TRAVEL_Absolute);
}

void ALarchPlayerController::LeaveToMenu()
{
	UGameplayStatics::OpenLevel(this, LevelName(), true);
}

void ALarchPlayerController::QuitGame()
{
	UKismetSystemLibrary::QuitGame(this, this, EQuitPreference::Quit, false);
}

void ALarchPlayerController::AskForRematch()
{
	ServerWantsRematch();
}

void ALarchPlayerController::ServerWantsRematch_Implementation()
{
	if (ALarchPlayerState* State = GetPlayerState<ALarchPlayerState>())
	{
		State->SetWantsRematch(true);
	}
	if (ALarchGameMode* GameMode = GetWorld()->GetAuthGameMode<ALarchGameMode>())
	{
		GameMode->OnRematchWanted();
	}
}

void ALarchPlayerController::ShowElement(int32 Figure, ELarchElement Element)
{
	if (Scene)
	{
		Scene->SetElement(Figure, Element);
	}
}
