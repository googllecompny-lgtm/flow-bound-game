#include "Combat/LarchProjectile.h"
#include "Abilities/GameplayAbilityTypes.h"
#include "AbilitySystemComponent.h"
#include "AbilitySystemGlobals.h"
#include "Combat/LarchMoveData.h"
#include "Combat/LarchTargetData.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "DrawDebugHelpers.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/ProjectileMovementComponent.h"
#include "Net/UnrealNetwork.h"
#include "LarchGameplayTags.h"
#include "LarchTypes.h"
#include "UObject/ConstructorHelpers.h"

ALarchProjectile::ALarchProjectile()
{
	PrimaryActorTick.bCanEverTick = false;
	bReplicates = true;

	Collision = CreateDefaultSubobject<USphereComponent>(TEXT("Collision"));
	Collision->InitSphereRadius(10.f);
	Collision->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Collision->SetCollisionObjectType(LARCH_ECC_Projectile);
	Collision->SetCollisionResponseToAllChannels(ECR_Block);
	Collision->SetCollisionResponseToChannel(ECC_Pawn, ECR_Overlap);            // characters are hit by overlap
	Collision->SetCollisionResponseToChannel(LARCH_ECC_Projectile, ECR_Ignore); // shots pass through shots
	Collision->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);           // never push the camera
	Collision->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);       // never block an aim trace
	Collision->SetGenerateOverlapEvents(true);
	Collision->SetCanEverAffectNavigation(false);
	SetRootComponent(Collision);

	// Placeholder look: an engine sphere. The effects artist replaces this.
	Visual = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Visual"));
	Visual->SetupAttachment(Collision);
	Visual->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Visual->SetGenerateOverlapEvents(false);
	Visual->SetCastShadow(false);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> SphereMesh(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	if (SphereMesh.Succeeded())
	{
		Visual->SetStaticMesh(SphereMesh.Object);
	}

	Movement = CreateDefaultSubobject<UProjectileMovementComponent>(TEXT("Movement"));
	Movement->SetUpdatedComponent(Collision);
	Movement->InitialSpeed = 0.f; // velocity is set in BeginPlay from the launch values
	Movement->MaxSpeed = 0.f;     // no limit
	Movement->bRotationFollowsVelocity = true;
	Movement->bShouldBounce = false;
	Movement->ProjectileGravityScale = 0.f;
}

void ALarchProjectile::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME_CONDITION(ALarchProjectile, LaunchOrigin, COND_InitialOnly);
	DOREPLIFETIME_CONDITION(ALarchProjectile, LaunchDirection, COND_InitialOnly);
	DOREPLIFETIME_CONDITION(ALarchProjectile, LaunchSpeed, COND_InitialOnly);
	DOREPLIFETIME_CONDITION(ALarchProjectile, LaunchGravityScale, COND_InitialOnly);
	DOREPLIFETIME_CONDITION(ALarchProjectile, LaunchRadius, COND_InitialOnly);
	DOREPLIFETIME_CONDITION(ALarchProjectile, LaunchServerTime, COND_InitialOnly);
}

void ALarchProjectile::InitLaunch(const FVector& Origin, const FVector& Direction, const FLarchMoveRow& Row, bool bInCosmeticTwin)
{
	LaunchOrigin = Origin;
	LaunchDirection = Direction.GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
	LaunchSpeed = FMath::Max(Row.ProjectileSpeed, 100.f);
	LaunchGravityScale = Row.ProjectileGravityScale;
	LaunchRadius = FMath::Max(Row.ProjectileRadius, 2.f);

	MaxLifetime = FMath::Clamp(Row.MaxRange / LaunchSpeed, 0.1f, 10.f);
	PushbackDistance = Row.PushbackDistance;
	PushbackDuration = Row.PushbackDuration;
	HitStunTime = Row.HitStunTime;

	bCosmeticTwin = bInCosmeticTwin;
	if (bCosmeticTwin)
	{
		// The twin exists on the shooter's machine only.
		SetReplicates(false);
	}

	const UWorld* World = GetWorld();
	const AGameStateBase* GameState = World ? World->GetGameState() : nullptr;
	LaunchServerTime = GameState ? GameState->GetServerWorldTimeSeconds() : 0.0;
}

void ALarchProjectile::BeginPlay()
{
	Super::BeginPlay();

	Collision->SetSphereRadius(LaunchRadius);
	Visual->SetRelativeScale3D(FVector(LaunchRadius / 50.f)); // the engine sphere has a 50 cm radius
	Movement->ProjectileGravityScale = LaunchGravityScale;

	Movement->OnProjectileStop.AddDynamic(this, &ALarchProjectile::HandleProjectileStop);
	Collision->OnComponentBeginOverlap.AddDynamic(this, &ALarchProjectile::HandleBeginOverlap);

	if (APawn* Shooter = GetInstigator())
	{
		Collision->IgnoreActorWhenMoving(Shooter, true);
	}
	HideRealShotFromShooter();

	// A copy that arrived by replication starts from the launch point, whatever position came with it.
	const bool bReplicatedCopy = !HasAuthority();
	if (bReplicatedCopy)
	{
		SetActorLocation(LaunchOrigin, false, nullptr, ETeleportType::TeleportPhysics);
	}

	Movement->Velocity = FVector(LaunchDirection) * LaunchSpeed;
	Movement->UpdateComponentVelocity();

	if (HasAuthority())
	{
		// Server copy and the cosmetic twin end themselves. Replicated copies end when the server's does.
		SetLifeSpan(MaxLifetime);
	}
	else
	{
		// Catch up the time that passed on the server since launch.
		const AGameStateBase* GameState = GetWorld()->GetGameState();
		const double Elapsed = GameState ? GameState->GetServerWorldTimeSeconds() - LaunchServerTime : 0.0;
		const float CatchUp = static_cast<float>(FMath::Clamp(Elapsed, 0.0, 0.5));
		if (CatchUp > KINDA_SMALL_NUMBER)
		{
			Movement->TickComponent(CatchUp, LEVELTICK_All, nullptr);
		}
	}
}

void ALarchProjectile::OnRep_Instigator()
{
	Super::OnRep_Instigator();
	HideRealShotFromShooter();
}

void ALarchProjectile::HideRealShotFromShooter()
{
	// The shooter watches the cosmetic twin instead of the real shot.
	if (!bCosmeticTwin && GetNetMode() == NM_Client)
	{
		const APawn* Shooter = GetInstigator();
		if (Shooter && Shooter->IsLocallyControlled())
		{
			SetActorHiddenInGame(true);
		}
	}
}

void ALarchProjectile::AdvanceForLatency(float Seconds)
{
	if (!HasAuthority() || bCosmeticTwin || bImpacted || Seconds <= KINDA_SMALL_NUMBER)
	{
		return;
	}

	// Other machines catch up from the launch time, so move that back by the same amount.
	LaunchServerTime -= Seconds;
	Movement->TickComponent(Seconds, LEVELTICK_All, nullptr);
}

void ALarchProjectile::HandleProjectileStop(const FHitResult& ImpactResult)
{
	HandleImpact(ImpactResult.GetActor(), ImpactResult.ImpactPoint);
}

void ALarchProjectile::HandleBeginOverlap(UPrimitiveComponent* OverlappedComponent, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult)
{
	// Only characters are hit by overlap, and never the shooter.
	if (!OtherActor || OtherActor == this || OtherActor == GetInstigator() || !OtherActor->IsA<APawn>())
	{
		return;
	}

	HandleImpact(OtherActor, bFromSweep ? FVector(SweepResult.ImpactPoint) : GetActorLocation());
}

void ALarchProjectile::HandleImpact(AActor* HitActor, const FVector& ImpactLocation)
{
	if (bImpacted)
	{
		return;
	}
	bImpacted = true;

	FVector TravelDirection = Movement->Velocity.GetSafeNormal();
	if (TravelDirection.IsNearlyZero())
	{
		TravelDirection = LaunchDirection;
	}

	Movement->StopMovementImmediately();
	SetActorEnableCollision(false);

#if ENABLE_DRAW_DEBUG
	// Placeholder impact effect, drawn on machines that can see the shot.
	if (GetNetMode() != NM_DedicatedServer && !IsHidden())
	{
		DrawDebugSphere(GetWorld(), ImpactLocation, LaunchRadius * 2.5f, 12, FColor::Orange, false, 0.25f);
	}
#endif

	const bool bRealShotOnServer = HasAuthority() && !bCosmeticTwin;
	if (bRealShotOnServer)
	{
		ApplyHitToTarget(HitActor, ImpactLocation, TravelDirection);
	}

	SetActorHiddenInGame(true);
	if (HasAuthority())
	{
		// Server copy or twin: remove shortly. A replicated copy stays hidden until the server removes it.
		SetLifeSpan(0.1f);
	}
}

void ALarchProjectile::ApplyHitToTarget(AActor* HitActor, const FVector& ImpactLocation, const FVector& TravelDirection)
{
	UAbilitySystemComponent* TargetASC = HitActor ? UAbilitySystemGlobals::GetAbilitySystemComponentFromActor(HitActor) : nullptr;
	if (!TargetASC)
	{
		return; // hit a wall or the floor
	}

	// 1. Damage.
	if (DamageSpec.IsValid())
	{
		TargetASC->ApplyGameplayEffectSpecToSelf(*DamageSpec.Data.Get());
	}

	// 2. Pushback and hit-stun, through the hit-reaction ability every character owns.
	if (PushbackDistance > 0.f || HitStunTime > 0.f)
	{
		FVector PushDirection = TravelDirection;
		PushDirection.Z = 0.0;
		if (!PushDirection.Normalize())
		{
			PushDirection = HitActor->GetActorForwardVector() * -1.0;
		}

		FLarchTargetData_Pushback* Pushback = new FLarchTargetData_Pushback();
		Pushback->Direction = PushDirection;
		Pushback->Distance = PushbackDistance;
		Pushback->Duration = PushbackDuration;
		Pushback->StunTime = HitStunTime;

		FGameplayEventData Payload;
		Payload.EventTag = LarchTags::Event_HitReact;
		Payload.Instigator = GetInstigator();
		Payload.Target = HitActor;
		Payload.TargetData.Add(Pushback);
		TargetASC->HandleGameplayEvent(Payload.EventTag, &Payload);
	}

	// 3. The one cue for this hit. Plays nothing until a cue asset is made for the tag.
	FGameplayCueParameters CueParameters;
	CueParameters.Location = ImpactLocation;
	CueParameters.Normal = -TravelDirection;
	CueParameters.Instigator = GetInstigator();
	TargetASC->ExecuteGameplayCue(LarchTags::GameplayCue_Hit_Impact.GetTag(), CueParameters);
}
