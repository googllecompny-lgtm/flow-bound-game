#pragma once

#include "CoreMinimal.h"
#include "Abilities/LarchGameplayAbility.h"
#include "LarchTypes.h"
#include "LarchAbilities.generated.h"

class ALarchPiece;
class ALarchZone;
struct FLarchTargetData_Aim;
enum class ELarchPace : uint8;

/**
 * The moves every fighter has. The machine that controls the fighter starts them at once and shows
 * them; the server runs its own copy, decides what happens to the pieces and who is hit.
 *
 * What a remote player aims at arrives as one message (FLarchTargetData_Aim) a little after the
 * move itself. ULarchAimedAbility holds the waiting that needs: the server acts when both its own
 * wind-up is over and the aim is there.
 */
UCLASS(Abstract)
class LARCH_API ULarchAimedAbility : public ULarchGameplayAbility
{
	GENERATED_BODY()

public:
	virtual void EndAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, bool bReplicateEndAbility, bool bWasCancelled) override;

protected:
	/** Commits, plays the act, sets the pace and starts the wind-up. False when the move cannot start (it has ended then). */
	bool Begin(ELarchAct Act, uint8 Variant, float WindUp, ELarchPace Pace);

	/** Controlling machine: where the player aims at the end of the wind-up. */
	virtual void ReadAim(FVector& OutPlace, FVector& OutLook) const;
	/** Server, for every fighter: wind-up done and aim known. */
	virtual void ServerRelease(const FVector& Place, const FVector& Look) {}
	/** Controlling machine, at the end of the wind-up. For pictures that cannot wait for the server. */
	virtual void LocalRelease(const FVector& Place, const FVector& Look) {}
	/** Every machine, right after the release. The base starts the recovery. */
	virtual void AfterRelease();

	void SetPace(ELarchPace Pace) const;
	void FinishRecovery();

private:
	void OnWindUpOver();
	void OnAimIsLate();
	void Release();
	virtual void OnClientTargetData(const FGameplayAbilityTargetDataHandle& Data) override;

	bool bWoundUp = false;
	bool bHasAim = false;
	bool bReleased = false;
	FVector AimPlace = FVector::ZeroVector;
	FVector AimLook = FVector::ForwardVector;
};

/** Light attack: a held piece snaps off a small fast shot. With empty hands it is a short push instead. */
UCLASS()
class LARCH_API ULarchAbility_Flick : public ULarchAimedAbility
{
	GENERATED_BODY()

public:
	ULarchAbility_Flick();
	virtual void ActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, const FGameplayEventData* TriggerEventData) override;
	virtual bool CanActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayTagContainer* SourceTags = nullptr, const FGameplayTagContainer* TargetTags = nullptr, OUT FGameplayTagContainer* OptionalRelevantTags = nullptr) const override;

protected:
	virtual float GetMinReactivationInterval(const FGameplayAbilityActorInfo* ActorInfo) const override;
	virtual void ReadAim(FVector& OutPlace, FVector& OutLook) const override;
	virtual void ServerRelease(const FVector& Place, const FVector& Look) override;
	virtual void LocalRelease(const FVector& Place, const FVector& Look) override;

private:
	void Fire(const FVector& Muzzle, const FVector& Direction, bool bTwin);

	uint8 Chain = 0;
	double LastUse = 0.0;
	bool bShove = false;
};

/** Heavy attack: one held piece is hurled at a place on the ground, and lies there. */
UCLASS()
class LARCH_API ULarchAbility_Throw : public ULarchAimedAbility
{
	GENERATED_BODY()

public:
	ULarchAbility_Throw();
	virtual void ActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, const FGameplayEventData* TriggerEventData) override;
	virtual bool CanActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayTagContainer* SourceTags = nullptr, const FGameplayTagContainer* TargetTags = nullptr, OUT FGameplayTagContainer* OptionalRelevantTags = nullptr) const override;
	virtual void EndAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, bool bReplicateEndAbility, bool bWasCancelled) override;

protected:
	virtual float GetMinReactivationInterval(const FGameplayAbilityActorInfo* ActorInfo) const override;
	virtual void ReadAim(FVector& OutPlace, FVector& OutLook) const override;
	virtual void ServerRelease(const FVector& Place, const FVector& Look) override;
	virtual void LocalRelease(const FVector& Place, const FVector& Look) override;
};

/** Pulls pieces home along their tethers. Tap: the one looked at. Hold: all of them. */
UCLASS()
class LARCH_API ULarchAbility_Call : public ULarchAimedAbility
{
	GENERATED_BODY()

public:
	ULarchAbility_Call();
	virtual void ActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, const FGameplayEventData* TriggerEventData) override;
	virtual bool CanActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayTagContainer* SourceTags = nullptr, const FGameplayTagContainer* TargetTags = nullptr, OUT FGameplayTagContainer* OptionalRelevantTags = nullptr) const override;
	virtual void InputReleased(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo) override;

protected:
	virtual void ServerRelease(const FVector& Place, const FVector& Look) override;
	virtual void AfterRelease() override;

private:
	void CheckArrived();

	bool bHoldsButton = true;
	double PulledSince = 0.0;
};

/** Travels along a tether to a lying piece and picks it up. Costs a dash charge. */
UCLASS()
class LARCH_API ULarchAbility_Go : public ULarchAimedAbility
{
	GENERATED_BODY()

public:
	ULarchAbility_Go();
	virtual void ActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, const FGameplayEventData* TriggerEventData) override;
	virtual bool CanActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayTagContainer* SourceTags = nullptr, const FGameplayTagContainer* TargetTags = nullptr, OUT FGameplayTagContainer* OptionalRelevantTags = nullptr) const override;

protected:
	virtual void ServerRelease(const FVector& Place, const FVector& Look) override;
	virtual void LocalRelease(const FVector& Place, const FVector& Look) override;
	virtual void AfterRelease() override;

private:
	void Travel(const FVector& Look);
	UFUNCTION()
	void OnArrived();

	TWeakObjectPtr<ALarchPiece> Goal;
	bool bTravelling = false;
};

/** Held pieces close up in front. Lasts while the button is down and a piece is in hand. */
UCLASS()
class LARCH_API ULarchAbility_Guard : public ULarchGameplayAbility
{
	GENERATED_BODY()

public:
	ULarchAbility_Guard();
	virtual void ActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, const FGameplayEventData* TriggerEventData) override;
	virtual bool CanActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayTagContainer* SourceTags = nullptr, const FGameplayTagContainer* TargetTags = nullptr, OUT FGameplayTagContainer* OptionalRelevantTags = nullptr) const override;
	virtual void InputReleased(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo) override;
	virtual void EndAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, bool bReplicateEndAbility, bool bWasCancelled) override;
};

/** Five metres in a fifth of a second. Nothing can hit you meanwhile. */
UCLASS()
class LARCH_API ULarchAbility_Dash : public ULarchGameplayAbility
{
	GENERATED_BODY()

public:
	ULarchAbility_Dash();
	virtual void ActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, const FGameplayEventData* TriggerEventData) override;

protected:
	virtual float GetMinReactivationInterval(const FGameplayAbilityActorInfo* ActorInfo) const override;
	virtual void OnClientTargetData(const FGameplayAbilityTargetDataHandle& Data) override;

private:
	void StartDash(const FVector& Direction);
	void OnDirectionIsLate();
	UFUNCTION()
	void OnDashFinished();

	bool bStarted = false;
};

/** Uses the lying pieces: one hits its own circle, two the line between them, three the triangle. */
UCLASS()
class LARCH_API ULarchAbility_Shape : public ULarchAimedAbility
{
	GENERATED_BODY()

public:
	ULarchAbility_Shape();
	virtual void ActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, const FGameplayEventData* TriggerEventData) override;
	virtual bool CanActivateAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayTagContainer* SourceTags = nullptr, const FGameplayTagContainer* TargetTags = nullptr, OUT FGameplayTagContainer* OptionalRelevantTags = nullptr) const override;
	virtual void EndAbility(const FGameplayAbilitySpecHandle Handle, const FGameplayAbilityActorInfo* ActorInfo, const FGameplayAbilityActivationInfo ActivationInfo, bool bReplicateEndAbility, bool bWasCancelled) override;

	/** What the button would do right now, and with which pieces. The interface shows it too. False: nothing. */
	static bool Choose(const class ALarchCharacter* Fighter, const FVector& Look, ELarchZoneKind& OutKind, TArray<ALarchPiece*>& OutPieces);

protected:
	virtual void ServerRelease(const FVector& Place, const FVector& Look) override;

private:
	ELarchZoneKind Kind = ELarchZoneKind::Circle;
	/** Server: the triangle stands from the start of the wind-up, and falls when its caster is interrupted. */
	TWeakObjectPtr<ALarchZone> Triangle;
	TArray<TWeakObjectPtr<ALarchPiece>> TrianglePieces;
};
