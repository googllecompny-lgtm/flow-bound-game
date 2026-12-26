#pragma once

#include "CoreMinimal.h"
#include "Abilities/GameplayAbility.h"
#include "LarchGameplayAbility.generated.h"

class ALarchCharacter;
struct FLarchMoveRow;

/**
 * Base class for every move.
 *
 * Set up the way the engineering notes ask: one instance per character, predicted on the owning
 * player's machine, no replicated variables inside. Numbers come from the move table, and a
 * dash charge is paid through a gameplay effect so that the owning machine can predict it.
 *
 * It also holds the two helpers that carry a direction from the owning machine to the server
 * as target data.
 */
UCLASS(Abstract)
class LARCH_API ULarchGameplayAbility : public UGameplayAbility
{
	GENERATED_BODY()

public:
	ULarchGameplayAbility();

	/** Row of the move table this ability reads its numbers from. */
	UPROPERTY(EditDefaultsOnly, Category = "Larch")
	FName MoveRowName;

	/**
	 * Abilities with the same group share one server-side busy time, so that a remote player cannot
	 * start one attack while another is still in its wind-up or recovery. Empty means no limit.
	 */
	UPROPERTY(EditDefaultsOnly, Category = "Larch")
	FGameplayTag ActivationGroup;

	virtual bool CanActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayTagContainer* SourceTags = nullptr, const FGameplayTagContainer* TargetTags = nullptr, OUT FGameplayTagContainer* OptionalRelevantTags = nullptr) const override;
	virtual bool CheckCost(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, OUT FGameplayTagContainer* OptionalRelevantTags = nullptr) const override;
	virtual void ApplyCost(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo) const override;
	virtual void EndAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, bool bReplicateEndAbility, bool bWasCancelled) override;

protected:
	virtual void PreActivate(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, FOnGameplayAbilityEnded::FDelegate* OnGameplayAbilityEndedDelegate, const FGameplayEventData* TriggerEventData = nullptr) override;

	/** The move's numbers. Pass ActorInfo when the ability is not running yet. */
	const FLarchMoveRow& GetMoveRow(const FGameplayAbilityActorInfo* ActorInfo = nullptr) const;

	ALarchCharacter* GetLarchCharacter() const;
	/** The character that would use the ability, for checks before it runs. */
	static ALarchCharacter* GetLarchCharacterFrom(const FGameplayAbilityActorInfo* ActorInfo);

	/** Calls Function after this many seconds, unless the ability has ended by then. */
	void After(float Seconds, void (ULarchGameplayAbility::*Function)());
	template <typename T>
	void After(float Seconds, void (T::*Function)())
	{
		After(Seconds, static_cast<void (ULarchGameplayAbility::*)()>(Function));
	}

	/** True on the server, for every character. */
	bool IsServer() const;
	/** True on the machine that controls the character: a player's own PC, or the server for a bot. */
	bool IsLocal() const;

	/**
	 * How long one use keeps this ability's group busy on the server, for a remote player.
	 * The base class subtracts a tolerance for network jitter. 0 means no limit.
	 */
	virtual float GetMinReactivationInterval(const FGameplayAbilityActorInfo* ActorInfo) const { return 0.f; }

	/** Call in ActivateAbility once the move is committed. On the server it marks the group as in use. */
	void MarkActivated();

	/** Ends the ability on this machine only. Each machine ends its own copy on its own clock. */
	void EndSelf(bool bWasCancelled);

	/** Owning player's machine: sends target data to the server. Does nothing on the server. */
	void SendTargetDataToServer(const FGameplayAbilityTargetDataHandle& Data);

	/** Server, for a remote player: starts waiting for that data. OnClientTargetData is called when it arrives. */
	void ListenForClientTargetData();

	/** Server: the remote player's data arrived. Everything in it is a claim to be checked. */
	virtual void OnClientTargetData(const FGameplayAbilityTargetDataHandle& Data) {}

	/** Jitter allowance for the server's check on how soon an ability may be used again. */
	UPROPERTY(EditDefaultsOnly, Category = "Larch")
	float ServerReactivationTolerance = 0.1f;

private:
	void HandleTargetDataSet(const FGameplayAbilityTargetDataHandle& Data, FGameplayTag ApplicationTag);

	FDelegateHandle TargetDataDelegateHandle;
	/** Goes up each time the ability starts, so a timer from an earlier use cannot reach into this one. */
	int32 UseCount = 0;
};
