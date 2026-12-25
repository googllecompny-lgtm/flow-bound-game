#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GameplayEffectTypes.h"
#include "Engine/NetSerialization.h"
#include "SpikeProjectile.generated.h"

class UProjectileMovementComponent;
class USphereComponent;
class UStaticMeshComponent;
struct FSpikeMoveRow;

/**
 * An aimed shot. Flight is rule-driven by the Projectile Movement Component, never by the physics solver.
 *
 * Network model:
 *  - The server spawns the real shot and is the only machine that deals damage.
 *  - Only the launch is replicated (origin, direction, speed, launch time). Every machine then flies
 *    its own copy, so no position updates are sent while the shot is in the air.
 *  - The shooter's machine also spawns a "cosmetic twin" at the moment of release, so the shot
 *    appears with no delay. The twin never deals damage, and the real shot is hidden for the shooter.
 *  - Characters are hit by overlap, world geometry by blocking hit.
 */
UCLASS()
class ARENASPIKE_API ASpikeProjectile : public AActor
{
	GENERATED_BODY()

public:
	ASpikeProjectile();

	/** Call between SpawnActorDeferred and FinishSpawning. */
	void InitLaunch(const FVector& Origin, const FVector& Direction, const FSpikeMoveRow& Row, bool bInCosmeticTwin);

	/** Server only: move the shot ahead by the shooter's one-way delay, hitting anything on the way. */
	void AdvanceForLatency(float Seconds);

	/** Server only: the damage this shot applies. */
	FGameplayEffectSpecHandle DamageSpec;

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void OnRep_Instigator() override;

protected:
	virtual void BeginPlay() override;

	UFUNCTION()
	void HandleProjectileStop(const FHitResult& ImpactResult);

	UFUNCTION()
	void HandleBeginOverlap(UPrimitiveComponent* OverlappedComponent, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult);

	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<USphereComponent> Collision;

	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<UStaticMeshComponent> Visual;

	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<UProjectileMovementComponent> Movement;

private:
	void HandleImpact(AActor* HitActor, const FVector& ImpactLocation);
	void ApplyHitToTarget(AActor* HitActor, const FVector& ImpactLocation, const FVector& TravelDirection);
	void HideRealShotFromShooter();

	// The launch, replicated once when the actor is created on each machine.
	UPROPERTY(Replicated)
	FVector_NetQuantize10 LaunchOrigin = FVector::ZeroVector;

	UPROPERTY(Replicated)
	FVector_NetQuantizeNormal LaunchDirection = FVector::ForwardVector;

	UPROPERTY(Replicated)
	float LaunchSpeed = 0.f;

	UPROPERTY(Replicated)
	float LaunchGravityScale = 0.f;

	UPROPERTY(Replicated)
	float LaunchRadius = 10.f;

	/** Server clock at launch, so a machine that learns of the shot late can catch it up. */
	UPROPERTY(Replicated)
	double LaunchServerTime = 0.0;

	// Server only.
	float MaxLifetime = 2.f;
	float PushbackDistance = 0.f;
	float PushbackDuration = 0.f;
	float HitStunTime = 0.f;

	bool bCosmeticTwin = false;
	bool bImpacted = false;
};
