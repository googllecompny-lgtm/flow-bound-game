#include "Game/SpikeGameMode.h"
#include "Character/SpikeCharacter.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Game/SpikeHUD.h"
#include "GameFramework/PlayerStart.h"
#include "Player/SpikeDummyController.h"
#include "Player/SpikePlayerState.h"

ASpikeGameMode::ASpikeGameMode()
{
	DefaultPawnClass = ASpikeCharacter::StaticClass();
	PlayerStateClass = ASpikePlayerState::StaticClass();
	HUDClass = ASpikeHUD::StaticClass();
}

void ASpikeGameMode::StartPlay()
{
	Super::StartPlay();

	if (bSpawnPracticeDummy)
	{
		SpawnPracticeDummy();
	}
}

void ASpikeGameMode::SpawnPracticeDummy()
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	// Stand the dummy in front of the first player start, facing back at it.
	FVector Location(DummyDistance, 0.f, 200.f);
	FRotator Rotation(0.f, 180.f, 0.f);
	const TActorIterator<APlayerStart> FirstStart(World);
	if (FirstStart)
	{
		const FRotator StartYaw(0.f, FirstStart->GetActorRotation().Yaw, 0.f);
		Location = FirstStart->GetActorLocation() + StartYaw.Vector() * DummyDistance;
		Rotation = FRotator(0.f, StartYaw.Yaw + 180.f, 0.f);
	}

	FActorSpawnParameters SpawnParameters;
	SpawnParameters.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;

	ASpikeCharacter* Dummy = World->SpawnActor<ASpikeCharacter>(ASpikeCharacter::StaticClass(), Location, Rotation, SpawnParameters);
	if (Dummy)
	{
		Dummy->AIControllerClass = ASpikeDummyController::StaticClass();
		Dummy->SpawnDefaultController();
	}
}
