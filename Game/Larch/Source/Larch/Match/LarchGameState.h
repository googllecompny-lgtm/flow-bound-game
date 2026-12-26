#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameStateBase.h"
#include "LarchTypes.h"
#include "LarchGameState.generated.h"

/** What every machine must know about the match: which part it is in, until when, and who won what. */
UCLASS()
class LARCH_API ALarchGameState : public AGameStateBase
{
	GENERATED_BODY()

public:
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** Nobody, or a draw. */
	static constexpr uint8 NoSide = 255;
	static constexpr int32 RoundsToWin = 3;

	UPROPERTY(Replicated)
	ELarchPhase Phase = ELarchPhase::WaitingForPlayers;
	/** Server time at which this part ends. 0: it has no end. */
	UPROPERTY(Replicated)
	float PhaseEndsAt = 0.f;
	UPROPERTY(Replicated)
	uint8 Round = 0;
	UPROPERTY(Replicated)
	uint8 LastWinner = NoSide;
	/** No rounds and no clock; whoever is knocked out gets up again. */
	UPROPERTY(Replicated)
	bool bTraining = false;

	float GetSecondsLeft() const;
	/** The duellist on this side, or nullptr. */
	class ALarchPlayerState* GetDuellist(uint8 Side) const;
};
