#include "Arena/SpikeArenaStart.h"
#include "Components/SceneComponent.h"
#include "Net/UnrealNetwork.h"

ASpikeArenaStart::ASpikeArenaStart()
{
	PrimaryActorTick.bCanEverTick = false;
	SetCanBeDamaged(false);

	// Same network set-up as an arena piece (see ASpikeArenaPiece): sent once to each player, then dormant.
	bReplicates = true;
	bAlwaysRelevant = true;
	NetDormancy = DORM_DormantAll;
	SetReplicatingMovement(false);
	SetNetUpdateFrequency(1.f);

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Root->Mobility = EComponentMobility::Static;
	SetRootComponent(Root);
}

void ASpikeArenaStart::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME_CONDITION(ASpikeArenaStart, SpawnId, COND_InitialOnly);
	DOREPLIFETIME_CONDITION(ASpikeArenaStart, SpawnIndex, COND_InitialOnly);
	DOREPLIFETIME_CONDITION(ASpikeArenaStart, Slot, COND_InitialOnly);
	DOREPLIFETIME_CONDITION(ASpikeArenaStart, CapsuleHalfHeight, COND_InitialOnly);
}

void ASpikeArenaStart::InitStart(FName InSpawnId, int32 InSpawnIndex, int32 InSlot, float InCapsuleHalfHeight)
{
	SpawnId = InSpawnId;
	SpawnIndex = static_cast<uint8>(FMath::Clamp(InSpawnIndex, 0, 255));
	Slot = static_cast<uint8>(FMath::Clamp(InSlot, 0, 255));
	CapsuleHalfHeight = InCapsuleHalfHeight;
}
