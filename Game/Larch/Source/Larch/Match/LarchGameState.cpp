#include "Match/LarchGameState.h"
#include "Match/LarchPlayerState.h"
#include "Net/UnrealNetwork.h"

void ALarchGameState::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ALarchGameState, Phase);
	DOREPLIFETIME(ALarchGameState, PhaseEndsAt);
	DOREPLIFETIME(ALarchGameState, Round);
	DOREPLIFETIME(ALarchGameState, LastWinner);
	DOREPLIFETIME(ALarchGameState, bTraining);
}

float ALarchGameState::GetSecondsLeft() const
{
	return PhaseEndsAt > 0.f ? FMath::Max(PhaseEndsAt - static_cast<float>(GetServerWorldTimeSeconds()), 0.f) : 0.f;
}

ALarchPlayerState* ALarchGameState::GetDuellist(uint8 Side) const
{
	for (APlayerState* State : PlayerArray)
	{
		ALarchPlayerState* Duellist = Cast<ALarchPlayerState>(State);
		if (Duellist && !Duellist->IsOnlyASpectator() && Duellist->GetSide() == Side)
		{
			return Duellist;
		}
	}
	return nullptr;
}
