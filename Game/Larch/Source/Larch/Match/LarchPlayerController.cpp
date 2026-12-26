#include "Match/LarchPlayerController.h"
#include "Abilities/LarchAttributeSet.h"
#include "AssetCompilingManager.h"
#include "AbilitySystemComponent.h"
#include "Character/LarchCharacter.h"
#include "Components/AudioComponent.h"
#include "Components/InputComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Larch.h"
#include "Match/LarchGameMode.h"
#include "Match/LarchGameState.h"
#include "Match/LarchPlayerState.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/Paths.h"
#include "Settings/LarchUserSettings.h"
#include "ShaderCompiler.h"
#include "Sound/SoundBase.h"
#include "UI/SLarchHud.h"
#include "UI/SLarchMenu.h"
#include "UnrealClient.h"
#include "World/LarchAssets.h"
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
		const bool bTestRun = !FApp::CanEverRender() || FParse::Param(FCommandLine::Get(), TEXT("RenderOffscreen"));
		if (bTestRun)
		{
			Settings->KeepUnsaved(); // a test without a window must not choose for the player
		}
		if (!Settings->HasChosen() && FApp::CanEverRender())
		{
			Settings->ChooseForThisPC();
		}
		int32 Asked = INDEX_NONE; // -LarchPreset=0 to 4: Low to Cinematic, for this run only
		if (FParse::Value(FCommandLine::Get(), TEXT("LarchPreset="), Asked) && Asked >= 0 && Asked <= 4)
		{
			Settings->KeepUnsaved();
			const ELarchPreset Saved = Settings->GetPreset();
			Settings->ApplyPreset(static_cast<ELarchPreset>(Asked));
			Settings->ApplyNonResolutionSettings();
			Settings->ApplyResolutionSettings(true);
			UE_LOG(LogLarch, Log, TEXT("Graphics: preset %d for this run, %d is saved."), Asked, static_cast<int32>(Saved));
		}
		else
		{
			Settings->ApplySettings(true); // a size given on the command line wins over the saved one
		}
	}
	Hud = SNew(SLarchHud).Owner(this);
	Viewport->AddViewportWidgetContent(Hud.ToSharedRef(), 0);
	Menu = SNew(SLarchMenu).Owner(this);
	Menu->SetVisibility(EVisibility::Collapsed);
	Viewport->AddViewportWidgetContent(Menu.ToSharedRef(), 10);
	SetMenuInput(false);
	bTakesShots = FParse::Param(FCommandLine::Get(), TEXT("LarchShots"));
	FParse::Value(FCommandLine::Get(), TEXT("LarchShotCount="), ShotsWanted);
	FParse::Value(FCommandLine::Get(), TEXT("LarchShotEvery="), ShotEvery);
#if !UE_BUILD_SHIPPING
	if (FParse::Param(FCommandLine::Get(), TEXT("LarchPilot")))
	{
		Pilot = MakeUnique<FLarchPilot>();
	}
#endif
	if (USoundBase* Wind = LarchAssets::Sound(TEXT("S_Wind")))
	{
		UGameplayStatics::PlaySound2D(this, Wind, 0.45f); // the file is marked as a loop when it is imported
	}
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
	InputComponent->BindKey(EKeys::H, IE_Pressed, this, &ALarchPlayerController::ToggleKeys);
	InputComponent->BindKey(EKeys::Tab, IE_Pressed, this, &ALarchPlayerController::SkipGoal);
	InputComponent->BindKey(EKeys::T, IE_Pressed, this, &ALarchPlayerController::TuneFeel);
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
		PlayPhaseMusic(*State);
		const bool bAsksForRematch = bResultShown;
		bResultShown = false;
		if (ShownPhase == ELarchPhase::Menu)
		{
			Scene = GetWorld()->SpawnActor<ALarchMenuScene>();
			SetViewTarget(Scene);
			Hud->SetVisibility(EVisibility::Collapsed);
			OpenMenu(SLarchMenu::PageMain);
		}
		else if (ShownPhase != ELarchPhase::MatchOver && bAsksForRematch && bMenuOpen)
		{
			CloseMenu(); // a rematch has begun
		}
	}
	const int32 Count = ShownPhase == ELarchPhase::Countdown ? FMath::Clamp(FMath::CeilToInt32(State->GetSecondsLeft()), 1, 3) : 0;
	if (Count != LastCount && Count > 0)
	{
		if (USoundBase* Tick = LarchAssets::Sound(TEXT("S_Tick")))
		{
			UGameplayStatics::PlaySound2D(this, Tick, 0.6f);
		}
	}
	LastCount = Count;
	// For tests of the finished game, which takes no map on its command line: -LarchStart=?Opponent=Bot starts that duel from
	// the main menu, the way the button does. -LarchPage=7 opens a page of the menu during a duel.
	static bool bStarted = false;
	FString StartWith;
	if (ShownPhase == ELarchPhase::Menu && !bStarted && FParse::Value(FCommandLine::Get(), TEXT("LarchStart="), StartWith))
	{
		bStarted = true;
		StartMatch(StartWith);
		return;
	}
	int32 Page = 0;
	if (ShownPhase == ELarchPhase::Fighting && !bPageShown && FParse::Value(FCommandLine::Get(), TEXT("LarchPage="), Page))
	{
		bPageShown = true;
		OpenMenu(FMath::Clamp(Page, 0, static_cast<int32>(SLarchMenu::PageFeel)));
	}
	UpdateMusic(DeltaTime);
	if (!Lesson && State->bTraining && ShownPhase == ELarchPhase::Fighting && GetWorld()->URL.HasOption(TEXT("Lesson=1")))
	{
		Lesson = MakeShared<FLarchLesson>();
	}
	if (Lesson)
	{
		const int32 Before = Lesson->GetStep();
		Lesson->Tick(*this, DeltaTime);
		if (Lesson->GetStep() != Before)
		{
			if (USoundBase* Tick = LarchAssets::Sound(TEXT("S_Tick")))
			{
				UGameplayStatics::PlaySound2D(this, Tick, 0.8f, 1.5f);
			}
		}
	}
	if (bTakesShots)
	{
		TakeShots(DeltaTime);
	}
#if !UE_BUILD_SHIPPING
	if (Pilot)
	{
		Pilot->Tick(*this, ShownPhase == ELarchPhase::Fighting && !bMenuOpen, Lesson ? Lesson->GetStep() : -1, DeltaTime);
		if (bResultShown && !bPilotAsked)
		{
			AskForRematch(); // a pilot never has enough
		}
		bPilotAsked = bResultShown;
	}
#endif
	if (ShownPhase == ELarchPhase::MatchOver && !bResultShown && GetWorld()->GetTimeSeconds() - PhaseSince > 2.4f)
	{
		bResultShown = true;
		OpenMenu(SLarchMenu::PageResult);
	}
}

void ALarchPlayerController::ToggleKeys()
{
	if (ULarchUserSettings* Settings = ULarchUserSettings::Get())
	{
		Settings->bShowKeys = !Settings->bShowKeys;
		Settings->SaveSettings();
	}
}

void ALarchPlayerController::TuneFeel()
{
	if (GetNetMode() == NM_Standalone && ShownPhase != ELarchPhase::Menu && !bMenuOpen)
	{
		OpenMenu(SLarchMenu::PageFeel);
		SetPause(true);
	}
}

void ALarchPlayerController::SkipGoal()
{
	if (Lesson)
	{
		Lesson->Skip();
	}
}

// ------------------------------------------------------------------------------------------------
// Music
// ------------------------------------------------------------------------------------------------

void ALarchPlayerController::PlayPhaseMusic(const ALarchGameState& State)
{
	auto Once = [this](const TCHAR* Name)
	{
		const ULarchUserSettings* Settings = ULarchUserSettings::Get();
		if (USoundBase* Sound = LarchAssets::Sound(Name))
		{
			UGameplayStatics::PlaySound2D(this, Sound, Settings ? Settings->MusicVolume : 0.6f);
		}
	};
	auto Loops = [this](std::initializer_list<const TCHAR*> Names)
	{
		if (Music.Num() > 0)
		{
			return; // plays already
		}
		for (const TCHAR* Name : Names)
		{
			if (USoundBase* Sound = LarchAssets::Sound(Name))
			{
				Music.Add(UGameplayStatics::SpawnSound2D(this, Sound, 0.001f, 1.f, 0.f, nullptr, false, false));
			}
		}
	};
	const ALarchPlayerState* Me = GetPlayerState<ALarchPlayerState>();
	const bool bMine = Me && Me->GetSide() == State.LastWinner;
	switch (State.Phase)
	{
	case ELarchPhase::Menu: Loops({ TEXT("MU_Menu") }); break;
	case ELarchPhase::Countdown:
	case ELarchPhase::Fighting: Loops({ TEXT("MU_Duel_Low"), TEXT("MU_Duel_High") }); break;
	case ELarchPhase::RoundOver: if (State.LastWinner != ALarchGameState::NoSide) { Once(bMine ? TEXT("MU_RoundWon") : TEXT("MU_RoundLost")); } break;
	case ELarchPhase::MatchOver: Once(bMine ? TEXT("MU_Victory") : TEXT("MU_Defeat")); break;
	default: break;
	}
}

void ALarchPlayerController::UpdateMusic(float DeltaTime)
{
	const ULarchUserSettings* Settings = ULarchUserSettings::Get();
	const float Loud = Settings ? FMath::Clamp(Settings->MusicVolume, 0.f, 1.f) : 0.6f;

	// Close to the end of a round for either side: the second layer comes in.
	float Lowest = 1.f;
	for (TActorIterator<ALarchCharacter> It(GetWorld()); It; ++It)
	{
		if (const UAbilitySystemComponent* ASC = It->GetAbilitySystemComponent())
		{
			Lowest = FMath::Min(Lowest, ASC->GetNumericAttribute(ULarchAttributeSet::GetHealthAttribute()) / 100.f);
		}
	}
	const bool bFights = ShownPhase == ELarchPhase::Fighting;
	Danger = FMath::FInterpConstantTo(Danger, bFights ? FMath::Clamp((0.55f - Lowest) / 0.25f, 0.f, 1.f) : 0.f, DeltaTime, 0.5f);
	const float Base = ShownPhase == ELarchPhase::RoundOver || ShownPhase == ELarchPhase::MatchOver ? 0.35f : 1.f;
	for (int32 Index = 0; Index < Music.Num(); ++Index)
	{
		if (Music[Index])
		{
			const float Goal = Loud * (Index == 0 ? Base : Danger);
			MusicLevel[Index] = FMath::FInterpTo(MusicLevel[Index], Goal, DeltaTime, 2.5f);
			Music[Index]->SetVolumeMultiplier(FMath::Max(MusicLevel[Index], 0.001f));
		}
	}
}

void ALarchPlayerController::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	// While the game is paused the engine leaves out PlayerTick. The music plays on, so its loudness must follow the menu.
	if (Menu.IsValid() && GetWorld()->IsPaused())
	{
		UpdateMusic(DeltaTime);
	}
}

void ALarchPlayerController::TakeShots(float DeltaTime)
{
#if WITH_EDITOR
	// Not while shaders, textures or meshes are still being made: those pictures would be grey.
	if ((GShaderCompilingManager && GShaderCompilingManager->IsCompiling()) || FAssetCompilingManager::Get().GetNumRemainingAssets() > 0)
	{
		ShotWait = FMath::Max(ShotWait, 3.f);
		return;
	}
#endif
	ShotWait -= DeltaTime;
	if (ShotWait > 0.f)
	{
		return;
	}
	ShotWait = ShotEvery;
	if (ShotsTaken < ShotsWanted)
	{
		// Every other picture shows the interface as well. In the menu all of them do.
		const FString Name = FPaths::ProjectSavedDir() / FString::Printf(TEXT("LarchShots/%s_%02d.png"), *FDateTime::Now().ToString(), ShotsTaken + 1);
		FScreenshotRequest::RequestScreenshot(Name, ShotsTaken % 2 == 0 || ShownPhase == ELarchPhase::Menu, false);
		++ShotsTaken;
	}
	else
	{
		QuitGame();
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
		SetPause(false);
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
		OpenMenu(SLarchMenu::PagePause);
		if (GetNetMode() == NM_Standalone)
		{
			SetPause(true); // against the bot the duel waits; against a player it cannot
		}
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
