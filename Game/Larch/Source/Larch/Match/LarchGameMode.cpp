#include "Match/LarchGameMode.h"
#include "AbilitySystemComponent.h"
#include "Abilities/LarchAttributeSet.h"
#include "Bot/LarchBotController.h"
#include "Bot/LarchBotRules.h"
#include "Character/LarchCharacter.h"
#include "Combat/LarchCombat.h"
#include "Combat/LarchZone.h"
#include "Engine/TargetPoint.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Larch.h"
#include "Match/LarchDummyController.h"
#include "Match/LarchGameState.h"
#include "Match/LarchPlayerController.h"
#include "Match/LarchPlayerState.h"
#include "TimerManager.h"
#include "World/LarchYard.h"

namespace
{
	constexpr float CountdownSeconds = 3.2f;
	constexpr float RoundSeconds = 99.f;
	constexpr float RoundOverSeconds = 3.6f;
}

ALarchGameMode::ALarchGameMode()
{
	PrimaryActorTick.bCanEverTick = true;
	DefaultPawnClass = ALarchCharacter::StaticClass();
	PlayerStateClass = ALarchPlayerState::StaticClass();
	GameStateClass = ALarchGameState::StaticClass();
	PlayerControllerClass = ALarchPlayerController::StaticClass();
	bUseSeamlessTravel = false;
}

ALarchGameState* ALarchGameMode::GetLarchState() const { return GetGameState<ALarchGameState>(); }

// ------------------------------------------------------------------------------------------------
// Setting up
// ------------------------------------------------------------------------------------------------

void ALarchGameMode::InitGame(const FString& MapName, const FString& Options, FString& ErrorMessage)
{
	Super::InitGame(MapName, Options, ErrorMessage);

	using namespace LarchBotRules;
	bMenu = GetOption(Options, TEXT("Play")).IsEmpty() && GetNetMode() != NM_DedicatedServer;
	bTraining = GetOption(Options, TEXT("Training")) == TEXT("1");
	ParseOpponent(GetOption(Options, TEXT("Opponent")), Opponent);
	ParseLevel(GetOption(Options, TEXT("BotLevel")), BotLevel);
	ParseElement(GetOption(Options, TEXT("Element")), FirstElement);
	ParseElement(GetOption(Options, TEXT("OpponentElement")), SecondElement);

	// The yard must be there before the first player gets a character, and that is before StartPlay.
	Yard = GetWorld()->SpawnActor<ALarchYard>();
	for (int32 Side = 0; Side < 2 && Yard; ++Side)
	{
		Starts.Add(GetWorld()->SpawnActor<ATargetPoint>(Yard->GetSpawnLocation(Side), Yard->GetSpawnRotation(Side)));
	}
	UE_LOG(LogLarch, Log, TEXT("%s. Opponent %s, bot level %s%s."), bMenu ? TEXT("Main menu") : TEXT("Match"), OpponentToText(Opponent), LevelToText(BotLevel), bTraining ? TEXT(", training") : TEXT(""));
}

void ALarchGameMode::StartPlay()
{
	Super::StartPlay();
	if (ALarchGameState* State = GetLarchState())
	{
		State->bTraining = bTraining;
	}
	if (bMenu)
	{
		SetPhase(ELarchPhase::Menu, 0.f);
		return;
	}
	if (Opponent != ELarchOpponent::None && GetNetMode() != NM_DedicatedServer)
	{
		SpawnOpponent();
	}
}

void ALarchGameMode::PreLogin(const FString& Options, const FString& Address, const FUniqueNetIdRepl& UniqueId, FString& ErrorMessage)
{
	Super::PreLogin(Options, Address, UniqueId, ErrorMessage);
	if (ErrorMessage.IsEmpty() && GetNumPlayers() >= 2)
	{
		ErrorMessage = TEXT("This duel already has two players.");
	}
}

FString ALarchGameMode::InitNewPlayer(APlayerController* NewPlayerController, const FUniqueNetIdRepl& UniqueId, const FString& Options, const FString& Portal)
{
	// The side comes first: the engine asks for a starting place inside Super.
	if (ALarchPlayerState* State = NewPlayerController ? NewPlayerController->GetPlayerState<ALarchPlayerState>() : nullptr)
	{
		bool bFirstIsTaken = false;
		for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
		{
			const ALarchPlayerState* Other = It->Get() && It->Get() != NewPlayerController ? It->Get()->GetPlayerState<ALarchPlayerState>() : nullptr;
			bFirstIsTaken |= Other && Other->GetSide() == 0;
		}
		State->SetSide(bFirstIsTaken ? 1 : 0);
		ELarchElement Element = bFirstIsTaken ? SecondElement : FirstElement;
		LarchBotRules::ParseElement(LarchBotRules::GetOption(Options, TEXT("Element")), Element);
		State->SetElement(Element);
	}
	return Super::InitNewPlayer(NewPlayerController, UniqueId, Options, Portal);
}

AActor* ALarchGameMode::ChoosePlayerStart_Implementation(AController* Player)
{
	const ALarchPlayerState* State = Player ? Player->GetPlayerState<ALarchPlayerState>() : nullptr;
	const int32 Side = State ? State->GetSide() : 0;
	return Starts.IsValidIndex(Side) ? static_cast<AActor*>(Starts[Side]) : Super::ChoosePlayerStart_Implementation(Player);
}

void ALarchGameMode::HandleStartingNewPlayer_Implementation(APlayerController* NewPlayer)
{
	if (bMenu)
	{
		return; // the menu has a camera, not a character
	}
	Super::HandleStartingNewPlayer_Implementation(NewPlayer);

	// A second player takes the bot's place.
	if (GetNumPlayers() >= 2 && BotCharacter)
	{
		if (AController* BotController = BotCharacter->GetController())
		{
			BotController->Destroy();
		}
		BotCharacter->Destroy();
		BotCharacter = nullptr;
	}
	SetPhase(ELarchPhase::WaitingForPlayers, 0.f);
}

void ALarchGameMode::SpawnOpponent()
{
	if (!Starts.IsValidIndex(1))
	{
		return;
	}
	FActorSpawnParameters Parameters;
	Parameters.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	const FTransform Place = Starts[1]->GetActorTransform();
	BotCharacter = GetWorld()->SpawnActorDeferred<ALarchCharacter>(ALarchCharacter::StaticClass(), Place, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (!BotCharacter)
	{
		return;
	}
	BotCharacter->AutoPossessAI = EAutoPossessAI::Disabled;
	BotCharacter->FinishSpawning(Place);

	const bool bBot = Opponent == ELarchOpponent::Bot;
	AAIController* Controller = GetWorld()->SpawnActor<AAIController>(bBot ? ALarchBotController::StaticClass() : ALarchDummyController::StaticClass());
	if (ALarchPlayerState* State = Controller ? Controller->GetPlayerState<ALarchPlayerState>() : nullptr)
	{
		State->SetSide(1);
		State->SetElement(SecondElement);
		State->SetPlayerName(bBot ? FString::Printf(TEXT("Bot (%s)"), LarchBotRules::LevelToText(BotLevel)) : FString(TEXT("Dummy")));
	}
	if (ALarchBotController* BotController = Cast<ALarchBotController>(Controller))
	{
		BotController->SetLevel(BotLevel);
	}
	if (Controller)
	{
		Controller->StartSpot = Starts[1];
		Controller->Possess(BotCharacter);
	}
}

void ALarchGameMode::Logout(AController* Exiting)
{
	Super::Logout(Exiting);
	const ALarchGameState* State = GetLarchState();
	const bool bRunning = State && (State->Phase == ELarchPhase::Countdown || State->Phase == ELarchPhase::Fighting || State->Phase == ELarchPhase::RoundOver);
	if (!bMenu && bRunning && Exiting && Exiting->IsPlayerController())
	{
		// The one who stays wins. In the first version nobody can come back.
		const ALarchPlayerState* Gone = Exiting->GetPlayerState<ALarchPlayerState>();
		EndMatch(Gone && Gone->GetSide() == 0 ? 1 : 0);
	}
}

// ------------------------------------------------------------------------------------------------
// The match
// ------------------------------------------------------------------------------------------------

TArray<ALarchCharacter*> ALarchGameMode::GetFighters() const
{
	TArray<ALarchCharacter*> Fighters;
	for (TActorIterator<ALarchCharacter> It(GetWorld()); It; ++It)
	{
		if (IsValid(*It) && It->GetLarchAbilitySystemComponent())
		{
			Fighters.Add(*It);
		}
	}
	return Fighters;
}

void ALarchGameMode::SetPhase(ELarchPhase Phase, float Seconds)
{
	if (ALarchGameState* State = GetLarchState())
	{
		State->Phase = Phase;
		State->PhaseEndsAt = Seconds > 0.f ? LarchCombat::ServerTime(this) + Seconds : 0.f;
		State->ForceNetUpdate();
	}
}

void ALarchGameMode::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const ALarchGameState* State = GetLarchState();
	if (!State || bMenu)
	{
		return;
	}
	if (State->Phase == ELarchPhase::WaitingForPlayers)
	{
		const TArray<ALarchCharacter*> Fighters = GetFighters();
		const bool bBothSides = State->GetDuellist(0) && State->GetDuellist(1);
		if (Fighters.Num() >= 2 && bBothSides)
		{
			StartMatch();
		}
		else if (Fighters.Num() == 1 && Opponent == ELarchOpponent::None && bTraining)
		{
			StartMatch();
		}
		return;
	}
	if (State->PhaseEndsAt <= 0.f || LarchCombat::ServerTime(this) < State->PhaseEndsAt)
	{
		return;
	}
	switch (State->Phase)
	{
	case ELarchPhase::Countdown: BeginFighting(); break;
	case ELarchPhase::Fighting: OnTimeUp(); break;
	case ELarchPhase::RoundOver:
		for (uint8 Side = 0; Side < 2; ++Side)
		{
			const ALarchPlayerState* Duellist = State->GetDuellist(Side);
			if (Duellist && Duellist->GetRoundsWon() >= ALarchGameState::RoundsToWin)
			{
				EndMatch(Side);
				return;
			}
		}
		StartRound();
		break;
	default: break;
	}
}

void ALarchGameMode::StartMatch()
{
	ALarchGameState* State = GetLarchState();
	for (uint8 Side = 0; Side < 2; ++Side)
	{
		if (ALarchPlayerState* Duellist = State->GetDuellist(Side))
		{
			Duellist->SetRoundsWon(0);
			Duellist->SetWantsRematch(false);
			if (UAbilitySystemComponent* ASC = Duellist->GetAbilitySystemComponent())
			{
				ASC->SetNumericAttributeBase(ULarchAttributeSet::GetChargeAttribute(), 0.f);
			}
		}
	}
	State->Round = 0;
	State->LastWinner = ALarchGameState::NoSide;
	StartRound();
}

void ALarchGameMode::StartRound()
{
	ALarchGameState* State = GetLarchState();
	++State->Round;
	for (TActorIterator<ALarchZone> It(GetWorld()); It; ++It)
	{
		It->Destroy();
	}
	for (ALarchCharacter* Fighter : GetFighters())
	{
		const int32 Side = Fighter->GetSide();
		if (Starts.IsValidIndex(Side))
		{
			Fighter->ResetForRound(Starts[Side]->GetActorLocation(), Starts[Side]->GetActorRotation());
		}
		Fighter->SetFrozen(!bTraining);
	}
	UE_LOG(LogLarch, Log, TEXT("Round %d."), State->Round);
	if (bTraining)
	{
		SetPhase(ELarchPhase::Fighting, 0.f);
	}
	else
	{
		SetPhase(ELarchPhase::Countdown, CountdownSeconds);
	}
}

void ALarchGameMode::BeginFighting()
{
	for (ALarchCharacter* Fighter : GetFighters())
	{
		Fighter->SetFrozen(false);
	}
	SetPhase(ELarchPhase::Fighting, RoundSeconds);
}

void ALarchGameMode::OnFighterDown(ALarchCharacter* Loser)
{
	const ALarchGameState* State = GetLarchState();
	if (!State || !Loser || State->Phase != ELarchPhase::Fighting)
	{
		return;
	}
	if (bTraining)
	{
		// Gets up again after a moment.
		FTimerHandle Handle;
		GetWorldTimerManager().SetTimer(Handle, FTimerDelegate::CreateWeakLambda(Loser, [this, Loser]()
		{
			const int32 Side = Loser->GetSide();
			if (Starts.IsValidIndex(Side))
			{
				Loser->ResetForRound(Starts[Side]->GetActorLocation(), Starts[Side]->GetActorRotation());
			}
		}), 2.2f, false);
		return;
	}
	EndRound(Loser->GetSide() == 0 ? 1 : 0);
}

void ALarchGameMode::OnTimeUp()
{
	// Whoever has more health left wins. Equal: nobody, and the round is fought again.
	float Health[2] = { 0.f, 0.f };
	for (const ALarchCharacter* Fighter : GetFighters())
	{
		Health[Fighter->GetSide() == 0 ? 0 : 1] = Fighter->GetAbilitySystemComponent()->GetNumericAttribute(ULarchAttributeSet::GetHealthAttribute());
	}
	EndRound(FMath::IsNearlyEqual(Health[0], Health[1], 0.5f) ? ALarchGameState::NoSide : Health[0] > Health[1] ? 0 : 1);
}

void ALarchGameMode::EndRound(uint8 Winner)
{
	ALarchGameState* State = GetLarchState();
	State->LastWinner = Winner;
	if (ALarchPlayerState* Duellist = Winner != ALarchGameState::NoSide ? State->GetDuellist(Winner) : nullptr)
	{
		Duellist->SetRoundsWon(Duellist->GetRoundsWon() + 1);
	}
	UE_LOG(LogLarch, Log, TEXT("Round %d goes to side %d."), State->Round, Winner == ALarchGameState::NoSide ? 0 : Winner + 1);
	SetPhase(ELarchPhase::RoundOver, RoundOverSeconds);

	// A breath to see the last blow, then the winner stands down.
	FTimerHandle Handle;
	GetWorldTimerManager().SetTimer(Handle, FTimerDelegate::CreateWeakLambda(this, [this]()
	{
		for (ALarchCharacter* Fighter : GetFighters())
		{
			Fighter->SetFrozen(true);
		}
	}), 0.9f, false);
}

void ALarchGameMode::EndMatch(uint8 Winner)
{
	ALarchGameState* State = GetLarchState();
	State->LastWinner = Winner;
	SetPhase(ELarchPhase::MatchOver, 0.f);
	for (ALarchCharacter* Fighter : GetFighters())
	{
		const int32 Side = Fighter->GetSide();
		if (Starts.IsValidIndex(Side))
		{
			Fighter->ResetForRound(Starts[Side]->GetActorLocation(), Starts[Side]->GetActorRotation());
		}
		Fighter->SetFrozen(true);
		Fighter->PlayAct(Side == Winner ? ELarchAct::Win : ELarchAct::Lose);
	}
	UE_LOG(LogLarch, Log, TEXT("Side %d wins the match."), Winner + 1);
}

void ALarchGameMode::OnRematchWanted()
{
	const ALarchGameState* State = GetLarchState();
	if (!State || State->Phase != ELarchPhase::MatchOver)
	{
		return;
	}
	for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
	{
		const ALarchPlayerState* Player = It->Get() ? It->Get()->GetPlayerState<ALarchPlayerState>() : nullptr;
		if (Player && !Player->WantsRematch())
		{
			return;
		}
	}
	if (!State->GetDuellist(0) || !State->GetDuellist(1))
	{
		SetPhase(ELarchPhase::WaitingForPlayers, 0.f); // the other one has left; Tick starts the match when somebody comes
		return;
	}
	StartMatch();
}
