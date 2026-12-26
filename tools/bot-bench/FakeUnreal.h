// The spike's side of the stand-in: its abilities, characters and controllers. The engine's side is in
// FakeEngine.h. See README.md. What it gets wrong, the bench gets wrong.
#pragma once
#include "FakeEngine.h"

// ------------------------------------------------------------------------------------- abilities
enum class FGameplayTag { None, State_Attacking, State_Dashing, State_Stunned };
namespace SpikeTags
{
	constexpr FGameplayTag State_Attacking = FGameplayTag::State_Attacking, State_Dashing = FGameplayTag::State_Dashing, State_Stunned = FGameplayTag::State_Stunned;
}
enum class FGameplayAttribute { Health, Energy };
struct FOnAttributeChangeData { float NewValue, OldValue; };
struct FDelegateHandle { int Id = 0; void Reset() { Id = 0; } };
template <typename Arg> class TBenchDelegate
{
	std::map<int, std::pair<const void*, std::function<void(Arg)>>> Bound;
	int Next = 1;
public:
	template <typename C> FDelegateHandle AddUObject(C* Object, void (C::*Method)(Arg))
	{
		Bound[Next] = { Object, [Object, Method](Arg A) { (Object->*Method)(A); } };
		return { Next++ };
	}
	void Remove(FDelegateHandle H) { Bound.erase(H.Id); }
	void RemoveAll(const void* Object) { std::erase_if(Bound, [Object](const auto& E) { return E.second.first == Object; }); }
	void Broadcast(Arg A) { const auto Copy = Bound; for (const auto& E : Copy) { E.second.second(A); } }
};

enum class ESpikeAbilityInputID : uint8;
class ASpikeCharacter;
class USpikeAttributeSet
{
public:
	static FGameplayAttribute GetHealthAttribute() { return FGameplayAttribute::Health; }
	static FGameplayAttribute GetEnergyAttribute() { return FGameplayAttribute::Energy; }
	TBenchDelegate<AActor*> OnOutOfHealth;
};
class UAbilitySystemComponent
{
public:
	virtual ~UAbilitySystemComponent() = default;
	float Health = 100.f, Energy = 100.f;
	double AttackEnd = -1, FireAt = -1, DashEnd = -1, StunEnd = -1;
	FVector Force; double ForceEnd = -1;
	bool bHeavy = false;
	const UWorld* World = nullptr;
	TBenchDelegate<const FOnAttributeChangeData&> HealthChanged;
	float GetNumericAttribute(FGameplayAttribute A) const { return A == FGameplayAttribute::Health ? Health : Energy; }
	auto& GetGameplayAttributeValueChangeDelegate(FGameplayAttribute) { return HealthChanged; }
	bool HasMatchingGameplayTag(FGameplayTag Tag) const
	{
		const double Now = World->GetTimeSeconds();
		return Now < (Tag == SpikeTags::State_Attacking ? AttackEnd : Tag == SpikeTags::State_Dashing ? DashEnd : StunEnd);
	}
};
class USpikeAbilitySystemComponent : public UAbilitySystemComponent
{
public:
	ASpikeCharacter* Avatar = nullptr;
	void AbilityInputPressed(ESpikeAbilityInputID InputID);
	void AbilityInputReleased(ESpikeAbilityInputID) {}
};
struct FTableRowBase {};
class UDataTable;
struct FSubsystemCollectionBase;
template <typename T> using TObjectPtr = T*;
class UGameInstanceSubsystem { public: virtual void Initialize(FSubsystemCollectionBase&) {} };
#define GENERATED_BODY()
#include "Combat/SpikeMoveData.h"

// ------------------------------------------------------------------------- characters and controllers
class ASpikePlayerState : public AActor
{
public:
	USpikeAbilitySystemComponent Abilities;
	USpikeAttributeSet Attributes;
	USpikeAttributeSet* GetAttributeSet() const { return const_cast<USpikeAttributeSet*>(&Attributes); }
};
class UCapsuleComponent
{
public:
	float GetScaledCapsuleHalfHeight() const { return 92.f; }
	float GetScaledCapsuleRadius() const { return 38.f; }
};
class UCharacterMovementComponent
{
public:
	bool bFalling = false;
	const UAbilitySystemComponent* Abilities = nullptr;
	float MaxStepHeight = 45.f;
	bool IsFalling() const { return bFalling; }
	float GetWalkableFloorZ() const { return 0.71f; }
	float GetMaxSpeed() const { return Abilities->HasMatchingGameplayTag(SpikeTags::State_Stunned) ? 0.f : 620.f; }
};
class AAIController;
class APawn : public AActor
{
public:
	virtual void FaceRotation(FRotator R, float) { Yaw = R.Yaw; }
	double Yaw = 0;
	AAIController* Controller = nullptr;
};
class ASpikeCharacter : public APawn
{
public:
	ASpikePlayerState State;
	UCapsuleComponent Capsule;
	UCharacterMovementComponent Movement;
	FVector Location, Velocity, Input, LastInput, StartLocation;
	FRotator View;
	bool bJumpPressed = false, bResetPending = false;
	int JumpCount = 0;
	int KnockedOut = 0, ShotsFired = 0, ShotsHit = 0;

	FVector GetActorLocation() const { return Location; }
	FRotator GetActorRotation() const { return { 0, Yaw, 0 }; }
	FVector GetActorForwardVector() const { return GetActorRotation().Vector(); }
	FVector GetVelocity() const { return Velocity; }
	FVector GetPawnViewLocation() const { return Location + FVector(0, 0, 64); }
	FVector GetMuzzleLocation(const FVector& Offset) const;
	void ComputeAim(float MaxRange, const FVector& Offset, FVector& OutMuzzle, FVector& OutDirection) const;
	UAbilitySystemComponent* GetAbilitySystemComponent() const { return const_cast<USpikeAbilitySystemComponent*>(&State.Abilities); }
	USpikeAbilitySystemComponent* GetSpikeAbilitySystemComponent() const { return const_cast<USpikeAbilitySystemComponent*>(&State.Abilities); }
	UCharacterMovementComponent* GetCharacterMovement() const { return const_cast<UCharacterMovementComponent*>(&Movement); }
	const UCapsuleComponent* GetCapsuleComponent() const { return &Capsule; }
	void AddMovementInput(const FVector& D, float Scale) { Input += D * Scale; }
	FVector ConsumeMovementInputVector() { LastInput = Input; Input = FVector(); return LastInput; }
	bool CanJump() const { return JumpCount < 2 && !State.Abilities.HasMatchingGameplayTag(SpikeTags::State_Stunned); }
	void Jump() { bJumpPressed = true; }
	void StopJumping() { bJumpPressed = false; }
};
class AAIController : public AActor
{
	FRotator ControlRotation;
	APawn* Pawn = nullptr;
public:
	bool bWantsPlayerState = false;
	APawn* GetPawn() const { return Pawn; }
	void SetControlRotation(const FRotator& R) { ControlRotation = R; }
	FRotator GetControlRotation() const { return ControlRotation; }
	template <typename T> T* GetPlayerState() const { return &static_cast<ASpikeCharacter*>(Pawn)->State; }
	void Possess(APawn* P) { P->Controller = this; Pawn = P; OnPossess(P); }
	virtual void Tick(float Dt) { UpdateControlRotation(Dt); }
	virtual void UpdateControlRotation(float, bool = true) {}
protected:
	virtual void OnPossess(APawn*) {}
	virtual void OnUnPossess() {}
};

extern std::vector<ASpikeCharacter*> BenchCharacters;
template <typename T> class TActorIterator
{
	size_t I = 0;
public:
	explicit TActorIterator(UWorld*) {}
	explicit operator bool() const { return I < BenchCharacters.size(); }
	void operator++() { ++I; }
	T* operator*() const { return BenchCharacters[I]; }
	T* operator->() const { return BenchCharacters[I]; }
};
#undef GENERATED_BODY
