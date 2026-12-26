#pragma once

#include "CoreMinimal.h"
#include "Bot/LarchBotSkill.h"
#include "GameFramework/GameModeBase.h"
#include "LarchTypes.h"
#include "LarchGameMode.generated.h"

class ALarchCharacter;
class ALarchGameState;
class ALarchYard;
class ATargetPoint;

/**
 * Runs a match: builds the yard, gives everybody a side, counts rounds.
 *
 * There is one level (an empty one from the engine) and one game mode. What it does is in the options
 * after the level's name:
 *   none                                    the main menu
 *   ?Play=1                                 a match on this PC
 *   ?Play=1?listen                          a match others on the network can join
 *   ?Opponent=Bot, Dummy or None            who takes side two while no second player is there
 *   ?BotLevel=Easy, Normal or Hard
 *   ?Element=Burr or Coal                   the first player's element
 *   ?OpponentElement=Burr or Coal
 *   ?Training=1                             no rounds and no clock
 */
UCLASS()
class LARCH_API ALarchGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	ALarchGameMode();

	virtual void InitGame(const FString& MapName, const FString& Options, FString& ErrorMessage) override;
	virtual void StartPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void PreLogin(const FString& Options, const FString& Address, const FUniqueNetIdRepl& UniqueId, FString& ErrorMessage) override;
	virtual FString InitNewPlayer(APlayerController* NewPlayerController, const FUniqueNetIdRepl& UniqueId, const FString& Options, const FString& Portal = TEXT("")) override;
	virtual void Logout(AController* Exiting) override;
	virtual AActor* ChoosePlayerStart_Implementation(AController* Player) override;
	virtual void HandleStartingNewPlayer_Implementation(APlayerController* NewPlayer) override;

	/** Somebody's health is gone. */
	void OnFighterDown(ALarchCharacter* Loser);
	/** A player wants another match. It starts when everybody does. */
	void OnRematchWanted();

private:
	void SpawnOpponent();
	void SetPhase(ELarchPhase Phase, float Seconds);
	void StartMatch();
	void StartRound();
	void BeginFighting();
	void EndRound(uint8 Winner);
	void EndMatch(uint8 Winner);
	void OnTimeUp();
	TArray<ALarchCharacter*> GetFighters() const;
	ALarchGameState* GetLarchState() const;

	bool bMenu = true;
	bool bTraining = false;
	ELarchOpponent Opponent = ELarchOpponent::Bot;
	ELarchBotLevel BotLevel = ELarchBotLevel::Normal;
	ELarchElement FirstElement = ELarchElement::Burr;
	ELarchElement SecondElement = ELarchElement::Coal;

	UPROPERTY(Transient)
	TObjectPtr<ALarchYard> Yard;
	UPROPERTY(Transient)
	TArray<TObjectPtr<ATargetPoint>> Starts;
	UPROPERTY(Transient)
	TObjectPtr<ALarchCharacter> BotCharacter;
};
