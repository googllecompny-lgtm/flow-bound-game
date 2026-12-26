#pragma once

#include "CoreMinimal.h"
#include "LarchTypes.h"

class ALarchCharacter;
struct FLarchMoveRow;

/** One blow, as the server sees it. */
struct LARCH_API FLarchHit
{
	ALarchCharacter* Attacker = nullptr;
	ALarchCharacter* Victim = nullptr;
	FVector Location = FVector::ZeroVector;
	/** The way the blow travels. Decides whether a guard covers it, and which way the victim slides. */
	FVector Direction = FVector::ForwardVector;
	float Damage = 0.f;
	/** Heavy blows knock a piece out of a guard and interrupt everything. Light ones do not interrupt a throw, a call or a shape. */
	bool bHeavy = false;
	bool bGuardable = true;
	float PushDistance = 0.f;
	float PushTime = 0.f;
	float StunTime = 0.f;

	void TakePushFrom(const FLarchMoveRow& Row);
};

/** Everything that decides what a blow does. Server only, except ServerTime. */
namespace LarchCombat
{
	/** The server's clock, as well as this machine knows it. */
	LARCH_API float ServerTime(const UObject* WorldContext);

	/** False between rounds: the loser's circles do not knock out the winner. */
	LARCH_API bool IsRoundRunning(const UObject* WorldContext);

	/** Other side, alive, and the round is running. */
	LARCH_API bool CanBeHitBy(const ALarchCharacter* Victim, const ALarchCharacter* Attacker);

	/** Dodge, guard or damage, in that order. Shows the result on every machine. */
	LARCH_API ELarchImpact Apply(const FLarchHit& Hit);

	/** Damage from standing in a circle: no push, no stun, no guard. */
	LARCH_API void Burn(ALarchCharacter* Attacker, ALarchCharacter* Victim, float Damage);
}
