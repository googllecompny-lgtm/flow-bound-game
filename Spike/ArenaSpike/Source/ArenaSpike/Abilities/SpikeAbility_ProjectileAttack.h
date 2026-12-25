#pragma once

#include "CoreMinimal.h"
#include "Abilities/SpikeGameplayAbility.h"
#include "SpikeAbility_ProjectileAttack.generated.h"

class ASpikeProjectile;
class UAnimMontage;

/**
 * An aimed shot with a wind-up and a recovery, all read from the move table.
 *
 * Order of events:
 *  1. Button press. The owning machine starts the ability at once (predicted) and the server follows.
 *  2. Both machines count the wind-up on their own clocks.
 *  3. At release the owning machine aims through its camera, sends the muzzle position and direction
 *     to the server, and spawns a cosmetic twin so the shot is seen with no delay.
 *  4. The server checks the claim, waits for its own wind-up if the data came early, then spawns the
 *     real shot from a point relative to the capsule and moves it ahead by the shooter's one-way delay.
 *  5. Both machines count the recovery and end their own copy of the ability.
 *
 * The timings never depend on an animation. A montage, once one exists, is decoration.
 */
UCLASS(Abstract)
class ARENASPIKE_API USpikeAbility_ProjectileAttack : public USpikeGameplayAbility
{
	GENERATED_BODY()

public:
	USpikeAbility_ProjectileAttack();

	virtual bool CanActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayTagContainer* SourceTags = nullptr, const FGameplayTagContainer* TargetTags = nullptr, OUT FGameplayTagContainer* OptionalRelevantTags = nullptr) const override;
	virtual void ActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, const FGameplayEventData* TriggerEventData) override;

protected:
	virtual float GetMinReactivationInterval(const FGameplayAbilityActorInfo* ActorInfo) const override;
	virtual void OnClientTargetData(const FGameplayAbilityTargetDataHandle& Data) override;

	UPROPERTY(EditDefaultsOnly, Category = "Spike")
	TSubclassOf<ASpikeProjectile> ProjectileClass;

	/** Optional. Played for looks only; leave empty until the animator has one. */
	UPROPERTY(EditDefaultsOnly, Category = "Spike")
	TObjectPtr<UAnimMontage> Montage;

	/** After its own wind-up, how long the server keeps waiting for a remote player's aim. */
	UPROPERTY(EditDefaultsOnly, Category = "Spike|Server checks")
	float AimWaitSeconds = 0.25f;

	/** How far the claimed muzzle may be from where the server has it, before speed is allowed for. */
	UPROPERTY(EditDefaultsOnly, Category = "Spike|Server checks")
	float MuzzleTolerance = 120.f;

	/** Extra muzzle tolerance per cm/s of the shooter's speed, to cover movement during the trip. */
	UPROPERTY(EditDefaultsOnly, Category = "Spike|Server checks")
	float MuzzleToleranceSecondsOfTravel = 0.25f;

	/** Largest angle between the claimed direction and the view direction the server holds. */
	UPROPERTY(EditDefaultsOnly, Category = "Spike|Server checks")
	float MaxAimDeviationDegrees = 40.f;

	/** The real shot is moved ahead by the shooter's one-way delay, up to this many seconds. */
	UPROPERTY(EditDefaultsOnly, Category = "Spike|Server checks")
	float MaxLatencyAdvanceSeconds = 0.075f;

private:
	UFUNCTION()
	void OnStartupElapsed();

	UFUNCTION()
	void OnAimWaitElapsed();

	UFUNCTION()
	void OnRecoveryElapsed();

	void BeginRecovery();
	void ServerFire(const FVector& Muzzle, const FVector& Direction);
	void SpawnCosmeticTwin(const FVector& Muzzle, const FVector& Direction);
	ASpikeProjectile* SpawnProjectile(const FVector& Muzzle, const FVector& Direction, bool bCosmeticTwin);

	// Plain members, not replicated: each machine keeps its own.
	bool bStartupElapsed = false;
	bool bReleased = false;
	bool bHasPendingAim = false;
	FVector PendingMuzzle = FVector::ZeroVector;
	FVector PendingDirection = FVector::ForwardVector;
};

/** Quick shot. Reads the "LightShot" row. */
UCLASS()
class ARENASPIKE_API USpikeAbility_LightShot : public USpikeAbility_ProjectileAttack
{
	GENERATED_BODY()

public:
	USpikeAbility_LightShot();
};

/** Slow, strong shot with a readable wind-up. Reads the "HeavyShot" row. */
UCLASS()
class ARENASPIKE_API USpikeAbility_HeavyShot : public USpikeAbility_ProjectileAttack
{
	GENERATED_BODY()

public:
	USpikeAbility_HeavyShot();
};
