"""A small frozen copy of the inputs, holding the numbers of 25 December 2026.

The tests work on this copy, written into a temporary folder, so that they keep
passing when the team tunes the real table. Each C++ text holds only the lines
the tool reads, in the shape the real file has them.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional

SPIKE = "Spike/ArenaSpike"
SOURCE = SPIKE + "/Source/ArenaSpike"

HEADER_CELLS = ("---,StartupTime,RecoveryTime,EnergyCost,Damage,ProjectileSpeed,ProjectileRadius,"
                "ProjectileGravityScale,MaxRange,MuzzleForward,MuzzleRight,MuzzleUp,PushbackDistance,"
                "PushbackDuration,HitStunTime,DashDistance,DashDuration")
LIGHT_LINE = "LightShot,0.13,0.24,6,7,5200,10,0,6000,60,22,38,45,0.12,0.14,0,0"
HEAVY_LINE = "HeavyShot,0.48,0.42,22,19,3400,22,0.25,5000,60,22,38,190,0.22,0.32,0,0"
DASH_LINE = "Dash,0,0,25,0,0,0,0,0,0,0,0,0,0,0,520,0.2"
CSV = "\n".join((HEADER_CELLS, LIGHT_LINE, HEAVY_LINE, DASH_LINE)) + "\n"

FIELDS = HEADER_CELLS.split(",")[1:]

MOVE_STRUCT = """#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "SpikeMoveData.generated.h"

/**
 * One move's numbers. Times are in seconds, distances in centimetres.
 */
USTRUCT(BlueprintType)
struct ARENASPIKE_API FSpikeMoveRow : public FTableRowBase
{
	GENERATED_BODY()

	/** Wind-up before the move releases. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Timing")
	float StartupTime = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Timing")
	float RecoveryTime = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Cost")
	float EnergyCost = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Hit")
	float Damage = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Projectile")
	float ProjectileSpeed = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Projectile")
	float ProjectileRadius = 0.f;

	/** 0 flies straight. 1 falls like a dropped object. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Projectile")
	float ProjectileGravityScale = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Projectile")
	float MaxRange = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Projectile")
	float MuzzleForward = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Projectile")
	float MuzzleRight = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Projectile")
	float MuzzleUp = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Hit")
	float PushbackDistance = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Hit")
	float PushbackDuration = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Hit")
	float HitStunTime = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dash")
	float DashDistance = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Dash")
	float DashDuration = 0.f;

	FVector GetMuzzleOffset() const { return FVector(MuzzleForward, MuzzleRight, MuzzleUp); }
};

UCLASS()
class ARENASPIKE_API USpikeMoveLibrary : public UGameInstanceSubsystem
{
	GENERATED_BODY()

private:
	void AddBuiltInDefaults();

	UPROPERTY(Transient)
	TObjectPtr<UDataTable> MoveTable;
};
"""

MOVE_FALLBACK = """#include "Combat/SpikeMoveData.h"

void USpikeMoveLibrary::Initialize(FSubsystemCollectionBase& Collection)
{
	if (MoveTable->GetRowMap().Num() == 0)
	{
		AddBuiltInDefaults();
	}
}

void USpikeMoveLibrary::AddBuiltInDefaults()
{
	// Kept equal to Content/Data/SpikeMoves.csv so the spike still runs if the file is missing.
	FSpikeMoveRow LightShot;
	LightShot.StartupTime = 0.13f;
	LightShot.RecoveryTime = 0.24f;
	LightShot.EnergyCost = 6.f;
	LightShot.Damage = 7.f;
	LightShot.ProjectileSpeed = 5200.f;
	LightShot.ProjectileRadius = 10.f;
	LightShot.MaxRange = 6000.f;
	LightShot.MuzzleForward = 60.f;
	LightShot.MuzzleRight = 22.f;
	LightShot.MuzzleUp = 38.f;
	LightShot.PushbackDistance = 45.f;
	LightShot.PushbackDuration = 0.12f;
	LightShot.HitStunTime = 0.14f;
	MoveTable->AddRow(TEXT("LightShot"), LightShot);

	FSpikeMoveRow HeavyShot;
	HeavyShot.StartupTime = 0.48f;
	HeavyShot.RecoveryTime = 0.42f;
	HeavyShot.EnergyCost = 22.f;
	HeavyShot.Damage = 19.f;
	HeavyShot.ProjectileSpeed = 3400.f;
	HeavyShot.ProjectileRadius = 22.f;
	HeavyShot.ProjectileGravityScale = 0.25f;
	HeavyShot.MaxRange = 5000.f;
	HeavyShot.MuzzleForward = 60.f;
	HeavyShot.MuzzleRight = 22.f;
	HeavyShot.MuzzleUp = 38.f;
	HeavyShot.PushbackDistance = 190.f;
	HeavyShot.PushbackDuration = 0.22f;
	HeavyShot.HitStunTime = 0.32f;
	MoveTable->AddRow(TEXT("HeavyShot"), HeavyShot);

	FSpikeMoveRow Dash;
	Dash.EnergyCost = 25.f;
	Dash.DashDistance = 520.f;
	Dash.DashDuration = 0.2f;
	MoveTable->AddRow(TEXT("Dash"), Dash);
}
"""

EFFECTS = """#include "Abilities/SpikeGameplayEffects.h"

namespace
{
	/** Energy returned per second by the regeneration effect. Tune freely. */
	const float EnergyRegenPerSecond = 12.f;
	const float EnergyRegenPeriod = 0.1f;
}

USpikeGE_EnergyRegen::USpikeGE_EnergyRegen()
{
	DurationPolicy = EGameplayEffectDurationType::Infinite;
	Period = FScalableFloat(EnergyRegenPeriod);
	bExecutePeriodicEffectOnApplication = false;

	FGameplayModifierInfo Modifier;
	Modifier.ModifierMagnitude = FGameplayEffectModifierMagnitude(FScalableFloat(EnergyRegenPerSecond * EnergyRegenPeriod));
	Modifiers.Add(Modifier);
}
"""

ATTRIBUTES = """#include "Abilities/SpikeAttributeSet.h"

USpikeAttributeSet::USpikeAttributeSet()
{
	// Starting values for the spike. Tune freely.
	InitHealth(100.f);
	InitMaxHealth(100.f);
	InitEnergy(100.f);
	InitMaxEnergy(100.f);
	InitUltimateCharge(0.f);
	InitMoveSpeed(620.f);
	InitDamage(0.f);
}
"""

CHARACTER = """#include "Character/SpikeCharacter.h"

ASpikeCharacter::ASpikeCharacter(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer.SetDefaultSubobjectClass<USpikeCharacterMovementComponent>(ACharacter::CharacterMovementComponentName))
{
	UCapsuleComponent* Capsule = GetCapsuleComponent();
	Capsule->InitCapsuleSize(38.f, 92.f);

	UCharacterMovementComponent* Move = GetCharacterMovement();
	Move->MaxWalkSpeed = 620.f;                // used only until the MoveSpeed attribute is linked
	Move->MaxAcceleration = 4200.f;            // reaches full speed in about 0.15 s
	Move->BrakingDecelerationWalking = 3400.f; // stops in about 0.18 s
	Move->GroundFriction = 9.f;
	Move->GravityScale = 2.f;
	Move->JumpZVelocity = 760.f;               // about 147 cm high, 0.39 s up and 0.39 s down
	Move->AirControl = 0.55f;
	Move->BrakingDecelerationFalling = 300.f;
	JumpMaxCount = 2;                          // double jump is built into the engine
	JumpMaxHoldTime = 0.f;                     // every jump is the same height
}

void ASpikeCharacter::Tick(float DeltaSeconds)
{
	// A number outside the constructor must not be picked up.
	GetCharacterMovement()->JumpZVelocity = 1.f;
}
"""

PROJECTILE = """#include "Combat/SpikeProjectile.h"

void ASpikeProjectile::InitLaunch(const FVector& Origin, const FVector& Direction, const FSpikeMoveRow& Row, bool bInCosmeticTwin)
{
	LaunchSpeed = FMath::Max(Row.ProjectileSpeed, 100.f);
	LaunchGravityScale = Row.ProjectileGravityScale;
	LaunchRadius = FMath::Max(Row.ProjectileRadius, 2.f);

	MaxLifetime = FMath::Clamp(Row.MaxRange / LaunchSpeed, 0.1f, 10.f);
}
"""

ATTACK = """#include "Abilities/SpikeAbility_ProjectileAttack.h"

USpikeAbility_ProjectileAttack::USpikeAbility_ProjectileAttack()
{
	ActivationGroup = SpikeTags::Ability_Attack;
	CancelAbilitiesWithTag.AddTag(SpikeTags::Ability_Attack);
}

USpikeAbility_LightShot::USpikeAbility_LightShot()
{
	MoveRowName = TEXT("LightShot");
}

USpikeAbility_HeavyShot::USpikeAbility_HeavyShot()
{
	MoveRowName = TEXT("HeavyShot");
}

void USpikeAbility_ProjectileAttack::ActivateAbility()
{
	UAbilityTask_WaitDelay* StartupTask = UAbilityTask_WaitDelay::WaitDelay(this, FMath::Max(Row->StartupTime, 0.01f));
}

void USpikeAbility_ProjectileAttack::BeginRecovery()
{
	const float Recovery = Row ? Row->RecoveryTime : 0.f;
	UAbilityTask_WaitDelay* RecoveryTask = UAbilityTask_WaitDelay::WaitDelay(this, FMath::Max(Recovery, 0.01f));
}
"""

ATTACK_HEADER = """#pragma once

UCLASS(Abstract)
class ARENASPIKE_API USpikeAbility_ProjectileAttack : public USpikeGameplayAbility
{
	GENERATED_BODY()

protected:
	/** The real shot is moved ahead by the shooter's one-way delay, up to this many seconds. */
	UPROPERTY(EditDefaultsOnly, Category = "Spike|Server checks")
	float MaxLatencyAdvanceSeconds = 0.075f;
};
"""

ABILITY_BASE = """#include "Abilities/SpikeGameplayAbility.h"

USpikeGameplayAbility::USpikeGameplayAbility()
{
	ActivationBlockedTags.AddTag(SpikeTags::State_Stunned);
}
"""

DASH = """#include "Abilities/SpikeAbility_Dash.h"

USpikeAbility_Dash::USpikeAbility_Dash()
{
	MoveRowName = TEXT("Dash");
}

void USpikeAbility_Dash::StartDash(const FVector& Direction)
{
	const float Duration = FMath::Max(Row->DashDuration, 0.05f);
	const float Speed = Row->DashDistance / Duration;

	UAbilityTask_ApplyRootMotionConstantForce* DashTask = UAbilityTask_ApplyRootMotionConstantForce::ApplyRootMotionConstantForce(
		this,
		TEXT("Dash"),
		Direction,
		Speed,
		Duration,
		false,                                        // not additive: the dash replaces normal movement
		nullptr,                                      // constant strength
		ERootMotionFinishVelocityMode::ClampVelocity,
		FVector::ZeroVector,
		SpeedAfterDash,
		false);                                       // no gravity: an air dash stays level
}
"""

HIT_REACT = """#include "Abilities/SpikeAbility_HitReact.h"

void USpikeAbility_HitReact::ActivateAbility()
{
	const float PushDuration = FMath::Max(Pushback->Duration, 0.f);
	const float TotalTime = FMath::Max3(PushDuration, Pushback->StunTime, 0.05f);

	if (Pushback->Distance > 1.f && PushDuration > 0.01f && Direction.Normalize())
	{
	}
}
"""

ENGINE_CONFIG = """[/Script/EngineSettings.GameMapsSettings]
GlobalDefaultGameMode=/Script/ArenaSpike.SpikeGameMode

[/Script/OnlineSubsystemUtils.IpNetDriver]
; A dedicated server ticks at 30 by default.
NetServerMaxTickRate=60
"""

PLAN = """# Plan

Starting timings, to tune by playtest: a light attack starts in about 100 to 170 ms and recovers in 200 to 300 ms. A heavy attack starts in about 330 to 670 ms and recovers for longer. A close-range attack that the opponent is meant to block on reaction needs roughly 400 ms or more of readable wind-up, because a defender needs 200 to 250 ms to react plus the network delay between the two players.
"""

NOTES = """# Engineering notes

- **Hiding latency.** The server spawns the real projectile and advances it by the shooter's one-way latency, capped at about 60 to 75 ms.
"""

FILES: Dict[str, str] = {
    "csv": SPIKE + "/Content/Data/SpikeMoves.csv",
    "move_struct": SOURCE + "/Combat/SpikeMoveData.h",
    "move_fallback": SOURCE + "/Combat/SpikeMoveData.cpp",
    "effects": SOURCE + "/Abilities/SpikeGameplayEffects.cpp",
    "attributes": SOURCE + "/Abilities/SpikeAttributeSet.cpp",
    "character": SOURCE + "/Character/SpikeCharacter.cpp",
    "projectile": SOURCE + "/Combat/SpikeProjectile.cpp",
    "attack": SOURCE + "/Abilities/SpikeAbility_ProjectileAttack.cpp",
    "attack_header": SOURCE + "/Abilities/SpikeAbility_ProjectileAttack.h",
    "ability_base": SOURCE + "/Abilities/SpikeGameplayAbility.cpp",
    "dash": SOURCE + "/Abilities/SpikeAbility_Dash.cpp",
    "hit_react": SOURCE + "/Abilities/SpikeAbility_HitReact.cpp",
    "engine_config": SPIKE + "/Config/DefaultEngine.ini",
    "plan": "docs/build-plan/01-plan.md",
    "engineering_notes": "docs/build-plan/02-engineering-notes.md",
}

TEXTS: Dict[str, str] = {
    "csv": CSV,
    "move_struct": MOVE_STRUCT,
    "move_fallback": MOVE_FALLBACK,
    "effects": EFFECTS,
    "attributes": ATTRIBUTES,
    "character": CHARACTER,
    "projectile": PROJECTILE,
    "attack": ATTACK,
    "attack_header": ATTACK_HEADER,
    "ability_base": ABILITY_BASE,
    "dash": DASH,
    "hit_react": HIT_REACT,
    "engine_config": ENGINE_CONFIG,
    "plan": PLAN,
    "engineering_notes": NOTES,
}


def write_project(root: Path, **changed: Optional[str]) -> Path:
    """Writes the sample project under root. A keyword replaces one file's text; None leaves the file out."""
    for key in changed:
        assert key in FILES, key
    for key, relative in FILES.items():
        text = changed.get(key, TEXTS[key])
        if text is None:
            continue
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
    return root


def csv_with(light: str = LIGHT_LINE, heavy: str = HEAVY_LINE, dash: str = DASH_LINE,
             header: str = HEADER_CELLS, extra: str = "") -> str:
    """The sample table with some of its lines replaced."""
    lines = [header, light, heavy, dash]
    if extra:
        lines.append(extra)
    return "\n".join(lines) + "\n"


def set_cell(line: str, column: str, value: str) -> str:
    """One row line with the cell under ``column`` replaced."""
    cells = line.split(",")
    cells[FIELDS.index(column) + 1] = value
    return ",".join(cells)
