// The game's side of the stand-in engine: characters, abilities, controllers. The engine's side is
// tools/bot-bench/FakeEngine.h. The pieces, the zones, the combat rules and the bot are NOT stand-ins:
// their headers and functions come from Game/Larch/Source (see duel.py). README.md says what that proves.
#pragma once
#include "FakeEngine.h"

#define LARCH_API
#define UMETA(...)
#define GENERATED_BODY()
#define UE_SMALL_NUMBER 1e-8f
#define DOREPLIFETIME(...)
template <typename T> using TObjectPtr = T*;
using FVector_NetQuantize10 = FVector;
struct FLifetimeProperty;
struct FTableRowBase {};
class UDataTable;
struct FSubsystemCollectionBase;
class UGameInstanceSubsystem : public UObject { public: virtual void Initialize(FSubsystemCollectionBase&) {} };
struct FTransform { explicit FTransform(const FVector&) {} };
enum class ESpawnActorCollisionHandlingMethod { AlwaysSpawn };
enum ENetMode { NM_Standalone, NM_DedicatedServer };

/** Every live object of one class, for TActorIterator. */
template <typename T> struct TBenchList { static inline std::vector<T*> All; };
template <typename T> class TActorIterator
{
	size_t I = 0;
public:
	explicit TActorIterator(const UWorld*) {}
	explicit operator bool() const { return I < TBenchList<T>::All.size(); }
	void operator++() { ++I; }
	T* operator*() const { return TBenchList<T>::All[I]; }
	T* operator->() const { return TBenchList<T>::All[I]; }
};

/** An actor with a place, that can be taken away. */
class ABenchActor : public AActor
{
public:
	FVector Place;
	bool bDestroyed = false;
	FVector GetActorLocation() const { return Place; }
	void SetActorLocation(const FVector& P) { Place = P; }
	void Destroy() { bDestroyed = true; }
	void FinishSpawning(const FTransform&) {}
	bool HasAuthority() const { return true; }
	void ForceNetUpdate() {}
	ENetMode GetNetMode() const { return NM_DedicatedServer; } // draws nothing
	virtual void Tick(float) {}
	virtual void BeginPlay() {}
	static int StaticClass() { return 0; }
	template <typename... T> static void GetLifetimeReplicatedPropsOf(T&&...) {}
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>&) const {}
};
class UActorComponent : public UObject
{
public:
	AActor* Owner = nullptr;
	AActor* GetOwner() const { return Owner; }
	UWorld* GetWorld() const { return Owner->GetWorld(); }
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>&) const {}
};

#include "LarchTypes.h"
#include "Combat/LarchMoveData.h"

// ------------------------------------------------------------------------------------- abilities
enum class FGameplayTag { None, State_Attacking, State_Dashing, State_Stunned, State_Rooted, State_Guarding, State_Frozen, State_KnockedOut };
namespace LarchTags
{
	constexpr FGameplayTag State_Attacking = FGameplayTag::State_Attacking, State_Dashing = FGameplayTag::State_Dashing, State_Stunned = FGameplayTag::State_Stunned,
		State_Rooted = FGameplayTag::State_Rooted, State_Guarding = FGameplayTag::State_Guarding, State_Frozen = FGameplayTag::State_Frozen, State_KnockedOut = FGameplayTag::State_KnockedOut;
}
enum class FGameplayAttribute { Health, DashCharges, Charge };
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
class ALarchCharacter;
class ALarchZone;
class ALarchPiece;
class ULarchPieceSet;
class ULarchAttributeSet
{
public:
	static FGameplayAttribute GetHealthAttribute() { return FGameplayAttribute::Health; }
	static FGameplayAttribute GetDashChargesAttribute() { return FGameplayAttribute::DashCharges; }
	static FGameplayAttribute GetChargeAttribute() { return FGameplayAttribute::Charge; }
	TBenchDelegate<AActor*> OnOutOfHealth;
};

/** What Abilities/LarchAbilities.cpp does, as a list of times. Written after it by hand; the only imitated part of the rules. */
class UAbilitySystemComponent : public UObject
{
public:
	virtual ~UAbilitySystemComponent() = default;
	ALarchCharacter* Avatar = nullptr;
	float Health = 100.f, DashCharges = 2.f, Charge = 0.f;
	double DashEnd = -1, StunEnd = -1, ForceEnd = -1;
	FVector Force;
	bool bGuarding = false;
	ELarchAbilityInputID Doing = ELarchAbilityInputID::None; // an attack, a call or a trip to a piece
	FName Row = "Flick";
	double ReleaseAt = -1, EndAt = -1, PulledSince = -1;
	bool bHoldsCall = false;
	ELarchZoneKind ShapeKind = ELarchZoneKind::Circle;
	ALarchZone* Triangle = nullptr;
	std::vector<ALarchPiece*> Used;
	ALarchPiece* Goal = nullptr;
	ELarchAbilityInputID Buffered = ELarchAbilityInputID::None;
	double BufferedAt = -1;
	TBenchDelegate<const FOnAttributeChangeData&> HealthChanged;

	double Now() const;
	float GetNumericAttribute(FGameplayAttribute A) const { return A == FGameplayAttribute::Health ? Health : A == FGameplayAttribute::DashCharges ? DashCharges : Charge; }
	auto& GetGameplayAttributeValueChangeDelegate(FGameplayAttribute) { return HealthChanged; }
	bool HasMatchingGameplayTag(FGameplayTag Tag) const;
	void CancelAll();
};
class ULarchAbilitySystemComponent : public UAbilitySystemComponent
{
public:
	void AbilityInputPressed(ELarchAbilityInputID InputID);
	void AbilityInputReleased(ELarchAbilityInputID InputID);
	bool TryActivate(ELarchAbilityInputID InputID);
	void Step();
};

// ------------------------------------------------------------------------- characters and controllers
class ALarchPlayerState : public AActor
{
public:
	ULarchAttributeSet Attributes;
	ULarchAttributeSet* GetAttributeSet() const { return const_cast<ULarchAttributeSet*>(&Attributes); }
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
	float GetMaxSpeed() const;
};
class AAIController;
class APawn : public ABenchActor
{
public:
	virtual void FaceRotation(FRotator R, float) { Yaw = R.Yaw; }
	double Yaw = 0;
	AAIController* Controller = nullptr;
};
class ALarchCharacter : public APawn
{
public:
	ALarchPlayerState State;
	ULarchAbilitySystemComponent Abilities;
	UCapsuleComponent Capsule;
	UCharacterMovementComponent Movement;
	ULarchPieceSet* Pieces = nullptr;
	FVector Velocity, Input, LastInput, StartLocation;
	double StartYaw = 0;
	uint8 Side = 0;
	ELarchElement Element = ELarchElement::Burr;
	bool bJumpPressed = false;
	int JumpCount = 0;
	std::map<std::string, float> DealtBy;
	std::map<std::string, int> Did;

	FRotator GetActorRotation() const { return { 0, Yaw, 0 }; }
	FVector GetActorForwardVector() const { return GetActorRotation().Vector(); }
	FVector GetActorRightVector() const { return FRotator(0, Yaw + 90, 0).Vector(); }
	FRotator GetBaseAimRotation() const;
	FVector GetVelocity() const { return Velocity; }
	FVector GetPawnViewLocation() const { return Place + FVector(0, 0, 64); }
	FVector GetMuzzleLocation(const FVector& Offset) const;
	void ComputeAim(float MaxRange, const FVector& Offset, FVector& OutMuzzle, FVector& OutDirection) const;
	FVector ComputeGroundAim(float MinRange, float MaxRange) const;
	static FVector ClampGroundAim(const FVector& Fighter, const FVector& Wanted, float MinRange, float MaxRange);
	UAbilitySystemComponent* GetAbilitySystemComponent() const { return const_cast<ULarchAbilitySystemComponent*>(&Abilities); }
	ULarchAbilitySystemComponent* GetLarchAbilitySystemComponent() const { return const_cast<ULarchAbilitySystemComponent*>(&Abilities); }
	UCharacterMovementComponent* GetCharacterMovement() const { return const_cast<UCharacterMovementComponent*>(&Movement); }
	const UCapsuleComponent* GetCapsuleComponent() const { return &Capsule; }
	ULarchPieceSet* GetPieces() const { return Pieces; }
	uint8 GetSide() const { return Side; }
	ELarchElement GetElement() const { return Element; }
	bool IsGuarding() const { return Abilities.bGuarding; }
	bool IsDashing() const { return Abilities.HasMatchingGameplayTag(LarchTags::State_Dashing); }
	bool IsCalling() const { return Abilities.Doing == ELarchAbilityInputID::Call; }
	bool IsKnockedOut() const { return Abilities.Health <= 0.f; }
	void ShowImpact(ELarchImpact Impact, const FVector&, const FVector&, uint8);
	void PlayImpactHere(ELarchImpact, const FVector&, const FVector&, uint8) {}
	void AddMovementInput(const FVector& D, float Scale) { Input += D * Scale; }
	FVector ConsumeMovementInputVector() { LastInput = Input; Input = FVector(); return LastInput; }
	bool CanJump() const { return JumpCount < 2 && Movement.GetMaxSpeed() > 0.f; }
	void Jump() { bJumpPressed = true; }
	void StopJumping() { bJumpPressed = false; }
};
class AAIController : public ABenchActor
{
	FRotator ControlRotation;
	APawn* Pawn = nullptr;
public:
	bool bWantsPlayerState = false;
	APawn* GetPawn() const { return Pawn; }
	void SetControlRotation(const FRotator& R) { ControlRotation = R; }
	FRotator GetControlRotation() const { return ControlRotation; }
	template <typename T> T* GetPlayerState() const { return &static_cast<ALarchCharacter*>(Pawn)->State; }
	void Possess(APawn* P) { P->Controller = this; Pawn = P; OnPossess(P); }
	virtual void Tick(float Dt) override { UpdateControlRotation(Dt); }
	virtual void UpdateControlRotation(float, bool = true) {}
protected:
	virtual void OnPossess(APawn*) {}
	virtual void OnUnPossess() {}
};
/** Only its choice of point, line or triangle is used, and that comes from the game's source. */
class ULarchAbility_Shape
{
public:
	static bool Choose(const ALarchCharacter* Fighter, const FVector& Look, ELarchZoneKind& OutKind, TArray<ALarchPiece*>& OutPieces);
};
struct FBenchStat;
