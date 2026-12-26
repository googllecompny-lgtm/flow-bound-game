#include "Combat/LarchCombat.h"
#include "Abilities/LarchAbilitySystemComponent.h"
#include "Abilities/LarchAttributeSet.h"
#include "Abilities/LarchGameplayEffects.h"
#include "Character/LarchCharacter.h"
#include "Combat/LarchMoveData.h"
#include "Combat/LarchRules.h"
#include "Combat/LarchTargetData.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "LarchGameplayTags.h"
#include "Match/LarchGameState.h"
#include "Pieces/LarchPieceSet.h"

void FLarchHit::TakePushFrom(const FLarchMoveRow& Row)
{
	PushDistance = Row.PushbackDistance;
	PushTime = Row.PushbackDuration;
	StunTime = Row.HitStunTime;
}

namespace
{
	void AddCharge(ALarchCharacter* Character, float Amount)
	{
		if (ULarchAbilitySystemComponent* ASC = Character ? Character->GetLarchAbilitySystemComponent() : nullptr)
		{
			ASC->ApplyModToAttribute(ULarchAttributeSet::GetChargeAttribute(), EGameplayModOp::Additive, Amount);
		}
	}

	void DealDamage(ALarchCharacter* Attacker, ALarchCharacter* Victim, float Damage)
	{
		ULarchAbilitySystemComponent* VictimASC = Victim->GetLarchAbilitySystemComponent();
		ULarchAbilitySystemComponent* AttackerASC = Attacker ? Attacker->GetLarchAbilitySystemComponent() : nullptr;
		if (!VictimASC || !AttackerASC || Damage <= 0.f)
		{
			return;
		}
		const FGameplayEffectSpecHandle Spec = AttackerASC->MakeOutgoingSpec(ULarchGE_Damage::StaticClass(), 1.f, AttackerASC->MakeEffectContext());
		if (Spec.IsValid())
		{
			Spec.Data->SetSetByCallerMagnitude(LarchTags::Data_Damage.GetTag(), Damage);
			VictimASC->ApplyGameplayEffectSpecToSelf(*Spec.Data.Get());
		}
		AddCharge(Attacker, Damage * 0.8f);
		AddCharge(Victim, Damage * 0.5f);
	}

	/** Starts the hit reaction every fighter owns: a slide and a moment of not being able to act. */
	void SendPush(ALarchCharacter* Attacker, ALarchCharacter* Victim, const FVector& Direction, float Distance, float Time, float Stun)
	{
		ULarchAbilitySystemComponent* ASC = Victim->GetLarchAbilitySystemComponent();
		if (!ASC || (Distance <= 0.f && Stun <= 0.f))
		{
			return;
		}
		FVector Flat(Direction.X, Direction.Y, 0.0);
		if (!Flat.Normalize())
		{
			Flat = -Victim->GetActorForwardVector();
		}
		FLarchTargetData_Pushback* Push = new FLarchTargetData_Pushback();
		Push->Direction = Flat;
		Push->Distance = Distance;
		Push->Duration = Time;
		Push->StunTime = Stun;

		FGameplayEventData Payload;
		Payload.EventTag = LarchTags::Event_HitReact;
		Payload.Instigator = Attacker;
		Payload.Target = Victim;
		Payload.TargetData.Add(Push);
		ASC->HandleGameplayEvent(Payload.EventTag, &Payload);
	}
}

namespace LarchCombat
{
	float ServerTime(const UObject* WorldContext)
	{
		const UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
		const AGameStateBase* GameState = World ? World->GetGameState() : nullptr;
		return static_cast<float>(GameState ? GameState->GetServerWorldTimeSeconds() : World ? World->GetTimeSeconds() : 0.0);
	}

	bool IsRoundRunning(const UObject* WorldContext)
	{
		const UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
		const ALarchGameState* State = World ? World->GetGameState<ALarchGameState>() : nullptr;
		return !State || State->Phase == ELarchPhase::Fighting;
	}

	bool CanBeHitBy(const ALarchCharacter* Victim, const ALarchCharacter* Attacker)
	{
		if (!Victim || !Attacker || Victim == Attacker || Victim->GetSide() == Attacker->GetSide() || Victim->IsKnockedOut() || !IsRoundRunning(Victim))
		{
			return false;
		}
		const UAbilitySystemComponent* ASC = Victim->GetAbilitySystemComponent();
		return ASC && !ASC->HasMatchingGameplayTag(LarchTags::State_Frozen);
	}

	ELarchImpact Apply(const FLarchHit& Hit)
	{
		if (!CanBeHitBy(Hit.Victim, Hit.Attacker))
		{
			return ELarchImpact::Dodged;
		}
		const uint8 Side = Hit.Attacker->GetSide();
		if (Hit.Victim->IsDashing())
		{
			Hit.Victim->ShowImpact(ELarchImpact::Dodged, Hit.Location, Hit.Direction, Side);
			return ELarchImpact::Dodged;
		}

		ULarchPieceSet* Pieces = Hit.Victim->GetPieces();
		if (Hit.bGuardable && Hit.Victim->IsGuarding() && Pieces && Pieces->NumHeld() > 0 && LarchRules::GuardCovers(Hit.Victim->GetActorForwardVector(), Hit.Direction))
		{
			if (!Hit.bHeavy)
			{
				Hit.Victim->ShowImpact(ELarchImpact::Guarded, Hit.Location, Hit.Direction, Side);
				return ELarchImpact::Guarded;
			}
			// A heavy blow costs a piece. The last one gone opens the guard.
			Pieces->KnockOneOut(Hit.Direction);
			const bool bBroken = Pieces->NumHeld() == 0;
			const FLarchMoveRow& Guard = ULarchMoveLibrary::Get(Hit.Victim, TEXT("Guard"));
			if (bBroken)
			{
				SendPush(Hit.Attacker, Hit.Victim, Hit.Direction, Guard.PushbackDistance * 2.f, Guard.PushbackDuration, Guard.HitStunTime);
			}
			Hit.Victim->ShowImpact(bBroken ? ELarchImpact::GuardBroken : ELarchImpact::GuardedHeavy, Hit.Location, Hit.Direction, Side);
			return bBroken ? ELarchImpact::GuardBroken : ELarchImpact::GuardedHeavy;
		}

		DealDamage(Hit.Attacker, Hit.Victim, Hit.Damage);
		Hit.Victim->ShowImpact(Hit.bHeavy ? ELarchImpact::Heavy : ELarchImpact::Light, Hit.Location, Hit.Direction, Side);
		// A light hit never stops a throw, a call or a shape. Otherwise the smallest shot would rule the game.
		const bool bGoesOn = !Hit.bHeavy && Hit.Victim->IsCommitted();
		if (!Hit.Victim->IsKnockedOut() && !bGoesOn)
		{
			SendPush(Hit.Attacker, Hit.Victim, Hit.Direction, Hit.PushDistance, Hit.PushTime, Hit.StunTime);
		}
		return Hit.bHeavy ? ELarchImpact::Heavy : ELarchImpact::Light;
	}

	void Burn(ALarchCharacter* Attacker, ALarchCharacter* Victim, float Damage)
	{
		if (CanBeHitBy(Victim, Attacker) && !Victim->IsDashing())
		{
			DealDamage(Attacker, Victim, Damage);
			Victim->ShowImpact(ELarchImpact::Burn, Victim->GetActorLocation() - FVector(0.0, 0.0, 70.0), FVector::UpVector, Attacker->GetSide());
		}
	}
}
