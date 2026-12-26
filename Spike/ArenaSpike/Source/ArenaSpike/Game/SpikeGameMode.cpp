#include "Game/SpikeGameMode.h"
#include "Arena/SpikeArenaLayout.h"
#include "Arena/SpikeArenaPiece.h"
#include "Arena/SpikeArenaStart.h"
#include "ArenaSpike.h"
#include "Bot/SpikeBotController.h"
#include "Bot/SpikeBotRules.h"
#include "Character/SpikeCharacter.h"
#include "Components/CapsuleComponent.h"
#include "Engine/TargetPoint.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Game/SpikeHUD.h"
#include "GameFramework/Controller.h"
#include "GameFramework/PlayerStart.h"
#include "GameFramework/PlayerState.h"
#include "Player/SpikeDummyController.h"
#include "Player/SpikePlayerState.h"

ASpikeGameMode::ASpikeGameMode()
{
	DefaultPawnClass = ASpikeCharacter::StaticClass();
	PlayerStateClass = ASpikePlayerState::StaticClass();
	HUDClass = ASpikeHUD::StaticClass();
}

// ------------------------------------------------------------------------------------------------
// Building the arena
// ------------------------------------------------------------------------------------------------

void ASpikeGameMode::InitGame(const FString& MapName, const FString& Options, FString& ErrorMessage)
{
	Super::InitGame(MapName, Options, ErrorMessage);

	// Options are what follows the map's name when a match is started, for example
	// "MyMap?listen?Opponent=Bot". The engine hands them over here (UWorld::InitializeActorsForPlay).
	ReadOpponentOptions(Options);

	// Why here and not in StartPlay: the host of a listen server is given its character while the
	// level is still loading, before StartPlay runs. The arena and its start points must exist by
	// then. InitGame is the first thing a game mode is told, and actors may be spawned from it.

	bool bWantArena = bUseArena;
	const FString ArenaText = SpikeBotRules::GetOption(Options, TEXT("Arena"));
	if (!ArenaText.IsEmpty())
	{
		// ?Arena=0 turns it off for this run, anything else turns it on.
		bWantArena = (ArenaText != TEXT("0"));
	}

	if (!bWantArena)
	{
		UE_LOG(LogArenaSpike, Log, TEXT("Arena: switched off. Playing on the level as it is."));
		return;
	}

	const FString FilePath = FSpikeArenaLayout::GetProjectFilePath(ArenaLayoutFile);

	FSpikeArenaLayout Layout;
	TArray<FString> Problems;
	if (!FSpikeArenaLayout::LoadFile(FilePath, Layout, Problems))
	{
		UE_LOG(LogArenaSpike, Warning, TEXT("Arena: the layout %s cannot be used, so no arena is built. Playing on the level as it is. Reasons:"), *FilePath);
		for (const FString& Problem : Problems)
		{
			UE_LOG(LogArenaSpike, Warning, TEXT("Arena:   %s"), *Problem);
		}
		return;
	}

	BuildArena(Layout);
}

void ASpikeGameMode::BuildArena(const FSpikeArenaLayout& Layout)
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	// --- Pieces: one replicated actor per placement ------------------------------------------------
	int32 NumPieces = 0;
	for (const FSpikeArenaPlacement& Placement : Layout.Placements)
	{
		// The actor sits on the placement's pivot with the placement's yaw and a scale of 1.
		// Whole centimetres and quarter turns reach clients exactly (the spawn message carries
		// position to a tenth of a centimetre and each rotation angle as 16 bits).
		const FTransform PieceTransform(FRotator(0.f, Placement.Yaw, 0.f), ArenaOrigin + Placement.Location);

		// Deferred, so the piece can be told what it is before it is finished and replicated.
		ASpikeArenaPiece* Piece = World->SpawnActorDeferred<ASpikeArenaPiece>(ASpikeArenaPiece::StaticClass(), PieceTransform, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
		if (Piece)
		{
			Piece->InitPiece(Layout.Kit[Placement.KitIndex]);
			Piece->FinishSpawning(PieceTransform);
			++NumPieces;
		}
	}

	// --- Start points --------------------------------------------------------------------------------
	// The layout gives the floor under the feet. An actor's position is the middle of its capsule.
	float CapsuleHalfHeight = 92.f;
	if (const ACharacter* DefaultCharacter = DefaultPawnClass ? Cast<ACharacter>(DefaultPawnClass->GetDefaultObject()) : nullptr)
	{
		CapsuleHalfHeight = DefaultCharacter->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	}

	ArenaStarts.Reset();
	NumArenaSpawns = Layout.Spawns.Num();
	const int32 NumSlots = FMath::Clamp(ArenaStartsPerSpawn, 1, 9);

	for (int32 SpawnIndex = 0; SpawnIndex < Layout.Spawns.Num(); ++SpawnIndex)
	{
		const FSpikeArenaSpawn& Spawn = Layout.Spawns[SpawnIndex];
		const FRotator Facing(0.f, Spawn.Yaw, 0.f);
		const FVector Right = Facing.RotateVector(FVector::RightVector);

		for (int32 Slot = 0; Slot < NumSlots; ++Slot)
		{
			// Slot 0 is the spawn point. Then one step right, one step left, two steps right, and so on.
			const int32 Steps = (Slot + 1) / 2;
			const float Side = (Slot % 2 == 1) ? 1.f : -1.f;
			const FVector SideOffset = Right * (Side * Steps * ArenaStartSideStep);

			const FVector Location = ArenaOrigin + Spawn.FloorLocation + SideOffset + FVector(0.0, 0.0, CapsuleHalfHeight + ArenaStartLift);
			const FTransform StartTransform(Facing, Location);

			ASpikeArenaStart* Start = World->SpawnActorDeferred<ASpikeArenaStart>(ASpikeArenaStart::StaticClass(), StartTransform, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
			if (Start)
			{
				Start->InitStart(FName(*Spawn.Id), SpawnIndex, Slot, CapsuleHalfHeight);
				Start->FinishSpawning(StartTransform);
			}
			// Kept even when null, so that the list stays a clean table of spawn points by slots.
			ArenaStarts.Add(Start);
		}
	}

	bArenaBuilt = ArenaStarts.Num() > 0 && !ArenaStarts.Contains(nullptr);
	UE_LOG(LogArenaSpike, Log, TEXT("Arena: built %s from %s. %d pieces, %d spawn points with %d places each, origin %s."),
		*Layout.Name, *ArenaLayoutFile, NumPieces, NumArenaSpawns, NumSlots, *ArenaOrigin.ToString());
}

// ------------------------------------------------------------------------------------------------
// Start points
// ------------------------------------------------------------------------------------------------

AActor* ASpikeGameMode::ChoosePlayerStart_Implementation(AController* Player)
{
	// The engine remembers the answer on the controller (AController::StartSpot) and asks again only
	// if that is empty. So this decides a player's side once, when they join, and the knockout reset
	// in ASpikeCharacter sends them back to the same place.
	if (ASpikeArenaStart* Start = ChooseArenaStart(Player, false))
	{
		return Start;
	}

	// No arena: the level's own Player Starts, as before.
	return Super::ChoosePlayerStart_Implementation(Player);
}

ASpikeArenaStart* ASpikeGameMode::ChooseArenaStart(const AController* ForController, bool bPreferLastSide) const
{
	const UWorld* World = GetWorld();
	if (!bArenaBuilt || !World || NumArenaSpawns <= 0)
	{
		return nullptr;
	}

	// Who already holds which start? Players are counted apart from the dummy or bot, because
	// two players should end up on opposite sides even when a bot stands on one of them.
	TArray<int32> PlayersOnSide;
	TArray<int32> OthersOnSide;
	PlayersOnSide.SetNumZeroed(NumArenaSpawns);
	OthersOnSide.SetNumZeroed(NumArenaSpawns);
	TSet<const ASpikeArenaStart*> Taken;

	for (FConstControllerIterator It = World->GetControllerIterator(); It; ++It)
	{
		const AController* Other = It->Get();
		if (!Other || Other == ForController)
		{
			continue;
		}
		if (Other->PlayerState && Other->PlayerState->IsOnlyASpectator())
		{
			continue; // somebody who only watches needs no place
		}

		const ASpikeArenaStart* Held = Cast<ASpikeArenaStart>(Other->StartSpot.Get());
		if (!Held || !PlayersOnSide.IsValidIndex(Held->GetSpawnIndex()))
		{
			continue;
		}

		Taken.Add(Held);
		if (Other->IsPlayerController())
		{
			++PlayersOnSide[Held->GetSpawnIndex()];
		}
		else
		{
			++OthersOnSide[Held->GetSpawnIndex()];
		}
	}

	// The side with the fewest players. If equal, the side with the fewest characters of any kind.
	// If still equal, the first side of the layout, or the last one when the caller asks for that.
	int32 BestSide = INDEX_NONE;
	for (int32 Step = 0; Step < NumArenaSpawns; ++Step)
	{
		const int32 Side = bPreferLastSide ? (NumArenaSpawns - 1 - Step) : Step;
		if (BestSide == INDEX_NONE)
		{
			BestSide = Side;
			continue;
		}

		const int32 Players = PlayersOnSide[Side];
		const int32 Everyone = Players + OthersOnSide[Side];
		const int32 BestPlayers = PlayersOnSide[BestSide];
		const int32 BestEveryone = BestPlayers + OthersOnSide[BestSide];
		if (Players < BestPlayers || (Players == BestPlayers && Everyone < BestEveryone))
		{
			BestSide = Side;
		}
	}

	// The first place on that side nobody holds: the spawn point itself, then the places beside it.
	const int32 NumSlots = ArenaStarts.Num() / NumArenaSpawns;
	for (int32 Slot = 0; Slot < NumSlots; ++Slot)
	{
		ASpikeArenaStart* Candidate = ArenaStarts[BestSide * NumSlots + Slot];
		if (Candidate && !Taken.Contains(Candidate))
		{
			return Candidate;
		}
	}

	// Every place is held. Share the spawn point; characters do not block each other.
	return ArenaStarts[BestSide * NumSlots];
}

// ------------------------------------------------------------------------------------------------
// The opponent
// ------------------------------------------------------------------------------------------------

void ASpikeGameMode::ReadOpponentOptions(const FString& Options)
{
	const FString OpponentText = SpikeBotRules::GetOption(Options, TEXT("Opponent"));
	if (!OpponentText.IsEmpty() && !SpikeBotRules::ParseOpponent(OpponentText, Opponent))
	{
		UE_LOG(LogArenaSpike, Warning, TEXT("Opponent: \"%s\" is not one of None, Dummy, Bot. Keeping %s."), *OpponentText, SpikeBotRules::OpponentToText(Opponent));
	}

	const FString LevelText = SpikeBotRules::GetOption(Options, TEXT("BotLevel"));
	if (!LevelText.IsEmpty() && !SpikeBotRules::ParseLevel(LevelText, BotLevel))
	{
		UE_LOG(LogArenaSpike, Warning, TEXT("BotLevel: \"%s\" is not one of Easy, Normal, Hard. Keeping %s."), *LevelText, SpikeBotRules::LevelToText(BotLevel));
	}

	const FString CountText = SpikeBotRules::GetOption(Options, TEXT("OpponentCount"));
	if (!CountText.IsEmpty())
	{
		OpponentCount = FCString::Atoi(*CountText);
	}
	OpponentCount = FMath::Clamp(OpponentCount, 1, 4);

	UE_LOG(LogArenaSpike, Log, TEXT("Opponent: %s, bot level %s, count %d."), SpikeBotRules::OpponentToText(Opponent), SpikeBotRules::LevelToText(BotLevel), OpponentCount);
}

void ASpikeGameMode::StartPlay()
{
	Super::StartPlay();

	if (Opponent != ESpikeOpponent::None)
	{
		for (int32 Index = 0; Index < OpponentCount; ++Index)
		{
			SpawnOpponent();
		}
	}
}

void ASpikeGameMode::SpawnOpponent()
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	FVector Location(OpponentDistance, 0.f, 200.f);
	FRotator Rotation(0.f, 180.f, 0.f);

	// With the arena: the spawn point of the side no player is on, facing as the layout says.
	// The host of a listen server already has side A by now, so this is side B. On a dedicated
	// server nobody has joined yet; preferring the last side there too leaves side A for the
	// first player, so every net mode gives the same picture.
	ASpikeArenaStart* ArenaStart = ChooseArenaStart(nullptr, true);
	if (ArenaStart)
	{
		Location = ArenaStart->GetActorLocation();
		Rotation = ArenaStart->GetActorRotation();
	}
	else
	{
		// Without the arena: in front of the first player start, facing back at it.
		const TActorIterator<APlayerStart> FirstStart(World);
		if (FirstStart)
		{
			const FRotator StartYaw(0.f, FirstStart->GetActorRotation().Yaw, 0.f);
			Location = FirstStart->GetActorLocation() + StartYaw.Vector() * OpponentDistance;
			Rotation = FRotator(0.f, StartYaw.Yaw + 180.f, 0.f);
		}
	}

	FActorSpawnParameters SpawnParameters;
	SpawnParameters.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;

	// Dummy and bot are the same character, the one players have. Only the controller differs.
	ASpikeCharacter* Character = World->SpawnActor<ASpikeCharacter>(ASpikeCharacter::StaticClass(), Location, Rotation, SpawnParameters);
	if (!Character)
	{
		return;
	}

	const bool bBot = (Opponent == ESpikeOpponent::Bot);
	Character->AIControllerClass = bBot ? ASpikeBotController::StaticClass() : ASpikeDummyController::StaticClass();
	Character->SpawnDefaultController();

	if (ASpikeBotController* BotController = Cast<ASpikeBotController>(Character->GetController()))
	{
		BotController->SetLevel(BotLevel);
	}

	// Remember the opponent's place the way the engine does for players. Two things use it: a
	// player who joins later is not put on top of it, and after a knockout it goes home.
	// Without the arena there is no start actor here, so one is made. Otherwise the engine would
	// send a knocked-out opponent to the level's only Player Start, which is the player's own.
	if (AController* OpponentController = Character->GetController())
	{
		OpponentController->StartSpot = ArenaStart ? static_cast<AActor*>(ArenaStart) : World->SpawnActor<ATargetPoint>(Location, Rotation);
	}
}
