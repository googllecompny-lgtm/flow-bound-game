#pragma once

#include "CoreMinimal.h"
#include "Abilities/GameplayAbility.h"
#include "SpikeGameplayAbility.generated.h"

class ASpikeCharacter;
struct FSpikeMoveRow;

/**
 * Base class for the spike's abilities.
 *
 * Set up the way the engineering notes ask: one instance per character, predicted on the owning
 * player's machine, no replicated variables inside. Numbers come from the move table, and the
 * energy cost is paid through a gameplay effect so that the owning machine can predict it.
 *
 * It also holds the two helpers that carry a direction from the owning machine to the server
 * as target data.
 */
UCLASS(Abstract)
class ARENASPIKE_API USpikeGameplayAbility : public UGameplayAbility
{
	GENERATED_BODY()

public:
	USpikeGameplayAbility();

	/** Row of the move table this ability reads its numbers from. */
	UPROPERTY(EditDefaultsOnly, Category = "Spike")
	FName MoveRowName;

	/**
	 * Abilities with the same group share one server-side busy time, so that a remote player cannot
	 * start one attack while another is still in its wind-up or recovery. Empty means no limit.
	 */
	UPROPERTY(EditDefaultsOnly, Category = "Spike")
	FGameplayTag ActivationGroup;

	virtual bool CanActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayTagContainer* SourceTags = nullptr, const FGameplayTagContainer* TargetTags = nullptr, OUT FGameplayTagContainer* OptionalRelevantTags = nullptr) const override;
	virtual bool CheckCost(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, OUT FGameplayTagContainer* OptionalRelevantTags = nullptr) const override;
	virtual void ApplyCost(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo) const override;
	virtual void EndAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, bool bReplicateEndAbility, bool bWasCancelled) override;

protected:
	virtual void PreActivate(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, FOnGameplayAbilityEnded::FDelegate* OnGameplayAbilityEndedDelegate, const FGameplayEventData* TriggerEventData = nullptr) override;

	/** The move's numbers, or nullptr if the row is missing. Pass ActorInfo when the ability is not running yet. */
	const FSpikeMoveRow* GetMoveRow(const FGameplayAbilityActorInfo* ActorInfo = nullptr) const;

	ASpikeCharacter* GetSpikeCharacter() const;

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
	UPROPERTY(EditDefaultsOnly, Category = "Spike")
	float ServerReactivationTolerance = 0.1f;

private:
	void HandleTargetDataSet(const FGameplayAbilityTargetDataHandle& Data, FGameplayTag ApplicationTag);

	FDelegateHandle TargetDataDelegateHandle;
};
