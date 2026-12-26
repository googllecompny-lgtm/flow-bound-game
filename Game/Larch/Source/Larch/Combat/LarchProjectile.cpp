#include "Combat/LarchProjectile.h"
#include "Character/LarchCharacter.h"
#include "Combat/LarchCombat.h"
#include "Combat/LarchMoveData.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Fx/LarchBurst.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/ProjectileMovementComponent.h"
#include "LarchTypes.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "Pieces/LarchPiece.h"
#include "World/LarchAssets.h"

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

	// The look is chosen in BeginPlay, when the side is known.
	Visual = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Visual"));
	Visual->SetupAttachment(Collision);
	Visual->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Visual->SetGenerateOverlapEvents(false);
	Visual->SetCastShadow(false);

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
	DOREPLIFETIME_CONDITION(ALarchProjectile, Side, COND_InitialOnly);
	DOREPLIFETIME_CONDITION(ALarchProjectile, LaunchRadius, COND_InitialOnly);
	DOREPLIFETIME_CONDITION(ALarchProjectile, LaunchServerTime, COND_InitialOnly);
}

void ALarchProjectile::InitLaunch(const FVector& Origin, const FVector& Direction, const FLarchMoveRow& Row, uint8 InSide, bool bInCosmeticTwin)
{
	LaunchOrigin = Origin;
	LaunchDirection = Direction.GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
	LaunchSpeed = FMath::Max(Row.Speed, 100.f);
	LaunchRadius = FMath::Max(Row.Radius, 2.f);
	MaxLifetime = FMath::Clamp(Row.MaxRange / LaunchSpeed, 0.1f, 10.f);
	Side = InSide;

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
	if (GetNetMode() != NM_DedicatedServer)
	{
		// A glowing splinter with a tapered tail, 100 cm long at scale 1, pointing the way it flies.
		UStaticMesh* Splinter = LarchAssets::EffectMesh(TEXT("SM_VFX_TrailCross"));
		Visual->SetStaticMesh(Splinter ? Splinter : LarchAssets::BasicShape(TEXT("Sphere")));
		Visual->SetRelativeScale3D(Splinter ? FVector(1.5, 1.1, 1.1) : FVector(0.7, 0.1, 0.1));
		UMaterialInterface* Parent = LarchAssets::Master(TEXT("M_Larch_Fx"));
		if (UMaterialInstanceDynamic* Look = UMaterialInstanceDynamic::Create(Parent ? Parent : LarchAssets::BasicMaterial(), this))
		{
			Look->SetVectorParameterValue(TEXT("Color"), LarchSides::Glow(Side));
			Look->SetScalarParameterValue(TEXT("Glow"), 6.f);
			Look->SetScalarParameterValue(TEXT("Erosion"), 0.12f);
			Visual->SetMaterial(0, Look);
		}
	}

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
	// Fighters and lying pieces of the other side are hit by overlap. Never the shooter's own.
	const ALarchPiece* Piece = Cast<ALarchPiece>(OtherActor);
	const ALarchCharacter* Fighter = Cast<ALarchCharacter>(OtherActor);
	if ((!Piece || Piece->GetSide() == Side) && (!Fighter || Fighter->GetSide() == Side || Fighter->IsKnockedOut()))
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

	if (HitActor && HitActor->IsA<APawn>() == false && GetNetMode() != NM_DedicatedServer && !IsHidden())
	{
		ALarchBurst::PlayImpact(this, ELarchImpact::ShotOnWall, ImpactLocation, TravelDirection, Side);
	}

	if (HasAuthority() && !bCosmeticTwin)
	{
		if (ALarchPiece* Piece = Cast<ALarchPiece>(HitActor))
		{
			Piece->TakeHit(false);
		}
		else if (ALarchCharacter* Victim = Cast<ALarchCharacter>(HitActor))
		{
			const FLarchMoveRow& Row = ULarchMoveLibrary::Get(this, TEXT("Flick"));
			FLarchHit Hit;
			Hit.Attacker = Cast<ALarchCharacter>(GetInstigator());
			Hit.Victim = Victim;
			Hit.Location = ImpactLocation;
			Hit.Direction = TravelDirection;
			Hit.Damage = Row.Damage;
			Hit.TakePushFrom(Row);
			LarchCombat::Apply(Hit);
		}
	}

	SetActorHiddenInGame(true);
	if (HasAuthority())
	{
		// Server copy or twin: remove shortly. A replicated copy stays hidden until the server removes it.
		SetLifeSpan(0.1f);
	}
}
