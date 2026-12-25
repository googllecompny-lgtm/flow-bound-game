#include "Abilities/SpikeAbility_ProjectileAttack.h"
#include "Abilities/SpikeGameplayEffects.h"
#include "Abilities/Tasks/AbilityTask_PlayMontageAndWait.h"
#include "Abilities/Tasks/AbilityTask_WaitDelay.h"
#include "AbilitySystemComponent.h"
#include "Animation/AnimMontage.h"
#include "Character/SpikeCharacter.h"
#include "Combat/SpikeMoveData.h"
#include "Combat/SpikeProjectile.h"
#include "Combat/SpikeTargetData.h"
#include "Engine/World.h"
#include "GameFramework/PlayerState.h"
#include "SpikeGameplayTags.h"

USpikeAbility_ProjectileAttack::USpikeAbility_ProjectileAttack()
{
	ProjectileClass = ASpikeProjectile::StaticClass();

	SetAssetTags(FGameplayTagContainer(SpikeTags::Ability_Attack.GetTag()));
	ActivationOwnedTags.AddTag(SpikeTags::State_Attacking);

	// One attack at a time. All attacks share one busy time on the server, and when the server
	// accepts a new attack it ends any other attack's leftover copy.
	ActivationGroup = SpikeTags::Ability_Attack;
	CancelAbilitiesWithTag.AddTag(SpikeTags::Ability_Attack);
}

bool USpikeAbility_ProjectileAttack::CanActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayTagContainer* SourceTags, const FGameplayTagContainer* TargetTags, FGameplayTagContainer* OptionalRelevantTags) const
{
	if (!Super::CanActivateAbility(Handle, ActorInfo, SourceTags, TargetTags, OptionalRelevantTags))
	{
		return false;
	}

	// On the machine that controls the character, an attack in wind-up or recovery blocks every
	// attack button; the input buffer retries the press when it ends. A blocking tag cannot be
	// used for this, because the server would then also refuse the next legitimate attack while
	// its own slightly late copy of the previous one is still running. For remote players the
	// server relies on the group's busy time in the base class instead.
	if (ActorInfo && ActorInfo->IsLocallyControlled())
	{
		const UAbilitySystemComponent* ASC = ActorInfo->AbilitySystemComponent.Get();
		if (ASC && ASC->HasMatchingGameplayTag(SpikeTags::State_Attacking))
		{
			return false;
		}
	}

	return true;
}

USpikeAbility_LightShot::USpikeAbility_LightShot()
{
	MoveRowName = TEXT("LightShot");
}

USpikeAbility_HeavyShot::USpikeAbility_HeavyShot()
{
	MoveRowName = TEXT("HeavyShot");
}

float USpikeAbility_ProjectileAttack::GetMinReactivationInterval(const FGameplayAbilityActorInfo* ActorInfo) const
{
	const FSpikeMoveRow* Row = GetMoveRow(ActorInfo);
	return Row ? Row->StartupTime + Row->RecoveryTime : 0.f;
}

void USpikeAbility_ProjectileAttack::ActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, const FGameplayEventData* TriggerEventData)
{
	bStartupElapsed = false;
	bReleased = false;
	bHasPendingAim = false;

	const FSpikeMoveRow* Row = GetMoveRow(ActorInfo);
	if (!Row || !GetSpikeCharacter() || !CommitAbility(Handle, ActorInfo, ActivationInfo))
	{
		EndAbility(Handle, ActorInfo, ActivationInfo, true, true);
		return;
	}

	MarkActivated();

	if (Montage)
	{
		UAbilityTask_PlayMontageAndWait* MontageTask = UAbilityTask_PlayMontageAndWait::CreatePlayMontageAndWaitProxy(this, NAME_None, Montage);
		MontageTask->ReadyForActivation();
	}

	// Server, for a remote player: the aim will arrive as target data.
	ListenForClientTargetData();

	UAbilityTask_WaitDelay* StartupTask = UAbilityTask_WaitDelay::WaitDelay(this, FMath::Max(Row->StartupTime, 0.01f));
	StartupTask->OnFinish.AddDynamic(this, &USpikeAbility_ProjectileAttack::OnStartupElapsed);
	StartupTask->ReadyForActivation();
}

void USpikeAbility_ProjectileAttack::OnStartupElapsed()
{
	bStartupElapsed = true;

	const FSpikeMoveRow* Row = GetMoveRow();
	const ASpikeCharacter* Character = GetSpikeCharacter();
	if (!Row || !Character || !CurrentActorInfo)
	{
		EndSelf(true);
		return;
	}

	if (CurrentActorInfo->IsLocallyControlled())
	{
		// Owning player, listen-server host or bot: this machine has the real camera, so it aims.
		FVector Muzzle;
		FVector Direction;
		Character->ComputeAim(Row->MaxRange, Row->GetMuzzleOffset(), Muzzle, Direction);

		if (CurrentActorInfo->IsNetAuthority())
		{
			ServerFire(Muzzle, Direction);
		}
		else
		{
			FGameplayAbilityTargetDataHandle Data;
			FSpikeTargetData_Aim* Aim = new FSpikeTargetData_Aim();
			Aim->Origin = Muzzle;
			Aim->Direction = Direction;
			Data.Add(Aim);
			SendTargetDataToServer(Data);

			SpawnCosmeticTwin(Muzzle, Direction);
			bReleased = true;
		}

		BeginRecovery();
	}
	else if (bHasPendingAim)
	{
		// Server: the remote player's aim came in before our own wind-up finished.
		ServerFire(PendingMuzzle, PendingDirection);
		BeginRecovery();
	}
	else
	{
		// Server: wind-up done, aim not here yet. Wait a little, then give up.
		UAbilityTask_WaitDelay* AimWaitTask = UAbilityTask_WaitDelay::WaitDelay(this, FMath::Max(AimWaitSeconds, 0.01f));
		AimWaitTask->OnFinish.AddDynamic(this, &USpikeAbility_ProjectileAttack::OnAimWaitElapsed);
		AimWaitTask->ReadyForActivation();
	}
}

void USpikeAbility_ProjectileAttack::OnClientTargetData(const FGameplayAbilityTargetDataHandle& Data)
{
	if (bReleased || bHasPendingAim)
	{
		return; // one shot per activation
	}

	const FSpikeMoveRow* Row = GetMoveRow();
	const ASpikeCharacter* Character = GetSpikeCharacter();
	const FSpikeTargetData_Aim* Aim = SpikeTargetData::GetFirst<FSpikeTargetData_Aim>(Data);
	if (!Row || !Character || !Aim)
	{
		EndSelf(true);
		return;
	}

	// Everything the client sent is a claim. Where a part fails its check, use the server's own value.
	const FVector ServerMuzzle = Character->GetMuzzleLocation(Row->GetMuzzleOffset());
	const FVector ServerAim = Character->GetBaseAimRotation().Vector();

	FVector Muzzle = Aim->Origin;
	const float AllowedDistance = MuzzleTolerance + Character->GetVelocity().Size() * MuzzleToleranceSecondsOfTravel;
	if (Muzzle.ContainsNaN() || FVector::DistSquared(Muzzle, ServerMuzzle) > FMath::Square(AllowedDistance))
	{
		Muzzle = ServerMuzzle;
	}

	FVector Direction = Aim->Direction;
	const float MinDot = FMath::Cos(FMath::DegreesToRadians(MaxAimDeviationDegrees));
	if (Direction.ContainsNaN() || !Direction.Normalize() || FVector::DotProduct(Direction, ServerAim) < MinDot)
	{
		Direction = ServerAim;
	}

	if (bStartupElapsed)
	{
		ServerFire(Muzzle, Direction);
		BeginRecovery();
	}
	else
	{
		// Early: keep it until the server's own wind-up is over, so start-up can never be skipped.
		PendingMuzzle = Muzzle;
		PendingDirection = Direction;
		bHasPendingAim = true;
	}
}

void USpikeAbility_ProjectileAttack::OnAimWaitElapsed()
{
	if (!bReleased)
	{
		EndSelf(true);
	}
}

void USpikeAbility_ProjectileAttack::BeginRecovery()
{
	const FSpikeMoveRow* Row = GetMoveRow();
	const float Recovery = Row ? Row->RecoveryTime : 0.f;

	UAbilityTask_WaitDelay* RecoveryTask = UAbilityTask_WaitDelay::WaitDelay(this, FMath::Max(Recovery, 0.01f));
	RecoveryTask->OnFinish.AddDynamic(this, &USpikeAbility_ProjectileAttack::OnRecoveryElapsed);
	RecoveryTask->ReadyForActivation();
}

void USpikeAbility_ProjectileAttack::OnRecoveryElapsed()
{
	EndSelf(false);
}

void USpikeAbility_ProjectileAttack::ServerFire(const FVector& Muzzle, const FVector& Direction)
{
	if (bReleased || !CurrentActorInfo || !CurrentActorInfo->IsNetAuthority())
	{
		return;
	}
	bReleased = true;

	const FSpikeMoveRow* Row = GetMoveRow();
	ASpikeCharacter* Character = GetSpikeCharacter();
	if (!Row || !Character)
	{
		return;
	}

	// The shooter's one-way delay, measured before the spawn so nothing is read from a removed actor.
	float LatencyAdvance = 0.f;
	if (!CurrentActorInfo->IsLocallyControlled())
	{
		const APlayerState* ShooterState = Character->GetPlayerState();
		const float OneWaySeconds = ShooterState ? ShooterState->GetPingInMilliseconds() * 0.5f * 0.001f : 0.f;
		LatencyAdvance = FMath::Clamp(OneWaySeconds, 0.f, MaxLatencyAdvanceSeconds);
	}

	ASpikeProjectile* Projectile = SpawnProjectile(Muzzle, Direction, false);
	if (Projectile)
	{
		Projectile->AdvanceForLatency(LatencyAdvance);
	}
}

void USpikeAbility_ProjectileAttack::SpawnCosmeticTwin(const FVector& Muzzle, const FVector& Direction)
{
	SpawnProjectile(Muzzle, Direction, true);
}

ASpikeProjectile* USpikeAbility_ProjectileAttack::SpawnProjectile(const FVector& Muzzle, const FVector& Direction, bool bCosmeticTwin)
{
	const FSpikeMoveRow* Row = GetMoveRow();
	ASpikeCharacter* Character = GetSpikeCharacter();
	UWorld* World = GetWorld();
	if (!Row || !Character || !World || !ProjectileClass)
	{
		return nullptr;
	}

	const FTransform SpawnTransform(Direction.Rotation(), Muzzle);
	ASpikeProjectile* Projectile = World->SpawnActorDeferred<ASpikeProjectile>(ProjectileClass, SpawnTransform, Character, Character, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (!Projectile)
	{
		return nullptr;
	}

	Projectile->InitLaunch(Muzzle, Direction, *Row, bCosmeticTwin);

	if (!bCosmeticTwin && Row->Damage > 0.f)
	{
		FGameplayEffectSpecHandle DamageSpec = MakeOutgoingGameplayEffectSpec(USpikeGE_Damage::StaticClass(), 1.f);
		if (DamageSpec.IsValid())
		{
			DamageSpec.Data->SetSetByCallerMagnitude(SpikeTags::Data_Damage.GetTag(), Row->Damage);
			Projectile->DamageSpec = DamageSpec;
		}
	}

	Projectile->FinishSpawning(SpawnTransform);
	return Projectile;
}
