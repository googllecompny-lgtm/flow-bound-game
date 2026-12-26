// A very small stand-in for the parts of Unreal Engine that the practice bot's source files use, so
// that those files can be compiled and run without the engine. See README.md. It is not the engine:
// what it gets wrong, the bench gets wrong.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <functional>
#include <initializer_list>
#include <limits>
#include <map>
#include <memory>
#include <random>
#include <string>
#include <vector>

using int32 = int32_t;
using uint8 = uint8_t;
using TCHAR = char;
#define TEXT(x) x
#define UCLASS(...)
#define USTRUCT(...)
#define UENUM(...)
#define UPROPERTY(...)
#define UFUNCTION(...)
#define ARENASPIKE_API
#define SCENE_QUERY_STAT(x) 0

// ------------------------------------------------------------------------------------------ text
struct ESearchCase { enum Type { CaseSensitive, IgnoreCase }; };
class FString
{
public:
	std::string S;
	FString() = default;
	FString(const char* In) : S(In) {}
	const char* operator*() const { return S.c_str(); }
	bool IsEmpty() const { return S.empty(); }
	bool Equals(const FString& O, ESearchCase::Type Case = ESearchCase::CaseSensitive) const
	{
		return S.size() == O.S.size() && std::equal(S.begin(), S.end(), O.S.begin(), [Case](char A, char B) { return Case == ESearchCase::IgnoreCase ? tolower(A) == tolower(B) : A == B; });
	}
	FString Replace(const char*, const char*) const { return *this; }
	FString TrimStartAndEnd() const { return *this; }
	template <typename... T> static FString Printf(const char* Format, T... Args)
	{
		const int N = snprintf(nullptr, 0, Format, Args...);
		FString R;
		R.S.resize(N);
		snprintf(R.S.data(), N + 1, Format, Args...);
		return R;
	}
};
struct FName
{
	std::string S;
	FName(const char* In) : S(In) {}
	bool operator<(const FName& O) const { return S < O.S; }
};
struct UGameplayStatics { static FString ParseOption(const FString&, const TCHAR*) { return FString(); } };

void BenchLog(const FString& Line);
#define UE_LOG(Category, Verbosity, ...) BenchLog(FString::Printf(__VA_ARGS__))

// ------------------------------------------------------------------------------------------ maths
struct FRotator;
struct FVector
{
	double X = 0, Y = 0, Z = 0;
	FVector() = default;
	FVector(double InX, double InY, double InZ) : X(InX), Y(InY), Z(InZ) {}
	static const FVector ZeroVector, UpVector, ForwardVector, RightVector;
	FVector operator+(const FVector& O) const { return { X + O.X, Y + O.Y, Z + O.Z }; }
	FVector operator-(const FVector& O) const { return { X - O.X, Y - O.Y, Z - O.Z }; }
	FVector operator-() const { return { -X, -Y, -Z }; }
	FVector operator*(double S) const { return { X * S, Y * S, Z * S }; }
	FVector& operator+=(const FVector& O) { return *this = *this + O; }
	static double DotProduct(const FVector& A, const FVector& B) { return A.X * B.X + A.Y * B.Y + A.Z * B.Z; }
	static FVector CrossProduct(const FVector& A, const FVector& B) { return { A.Y * B.Z - A.Z * B.Y, A.Z * B.X - A.X * B.Z, A.X * B.Y - A.Y * B.X }; }
	double Size() const { return std::sqrt(DotProduct(*this, *this)); }
	static double Dist(const FVector& A, const FVector& B) { return (A - B).Size(); }
	static double Dist2D(const FVector& A, const FVector& B) { return std::hypot(A.X - B.X, A.Y - B.Y); }
	bool Normalize()
	{
		const double L = Size();
		if (L < 1e-4) { return false; }
		*this = *this * (1.0 / L);
		return true;
	}
	FVector GetSafeNormal() const { FVector V = *this; return V.Normalize() ? V : FVector(); }
	FVector GetClampedToMaxSize(double Max) const { const double L = Size(); return L > Max ? *this * (Max / L) : *this; }
	FVector RotateAngleAxis(double Degrees, const FVector& Axis) const
	{
		const double A = Degrees * M_PI / 180.0;
		return *this * std::cos(A) + CrossProduct(Axis, *this) * std::sin(A) + Axis * (DotProduct(Axis, *this) * (1.0 - std::cos(A)));
	}
	FRotator Rotation() const;
	FString ToCompactString() const { return FString::Printf("V(X=%.0f, Y=%.0f, Z=%.0f)", X, Y, Z); }
};
inline const FVector FVector::ZeroVector{ 0, 0, 0 }, FVector::UpVector{ 0, 0, 1 }, FVector::ForwardVector{ 1, 0, 0 }, FVector::RightVector{ 0, 1, 0 };

struct FRotator
{
	double Pitch = 0, Yaw = 0, Roll = 0;
	FRotator() = default;
	FRotator(double P, double Y, double R) : Pitch(P), Yaw(Y), Roll(R) {}
	static const FRotator ZeroRotator;
	static double Axis(double A) { A = std::fmod(A, 360.0); return A > 180.0 ? A - 360.0 : A <= -180.0 ? A + 360.0 : A; }
	FRotator GetNormalized() const { return { Axis(Pitch), Axis(Yaw), Axis(Roll) }; }
	FRotator operator-(const FRotator& O) const { return { Pitch - O.Pitch, Yaw - O.Yaw, Roll - O.Roll }; }
	bool operator==(const FRotator& O) const { return Pitch == O.Pitch && Yaw == O.Yaw && Roll == O.Roll; }
	FVector Vector() const
	{
		const double P = Pitch * M_PI / 180.0, Y = Yaw * M_PI / 180.0;
		return { std::cos(P) * std::cos(Y), std::cos(P) * std::sin(Y), std::sin(P) };
	}
	/** Yaw and pitch only; nothing here rolls. */
	FVector RotateVector(const FVector& V) const
	{
		const FVector Pitched(V.X * std::cos(Pitch * M_PI / 180.0) - V.Z * std::sin(Pitch * M_PI / 180.0), V.Y, V.X * std::sin(Pitch * M_PI / 180.0) + V.Z * std::cos(Pitch * M_PI / 180.0));
		return Pitched.RotateAngleAxis(Yaw, FVector::UpVector);
	}
};
inline const FRotator FRotator::ZeroRotator{ 0, 0, 0 };
inline FRotator FVector::Rotation() const { return { std::atan2(Z, std::hypot(X, Y)) * 180.0 / M_PI, std::atan2(Y, X) * 180.0 / M_PI, 0 }; }

struct FVector2D
{
	double X = 0, Y = 0;
	static const FVector2D ZeroVector;
};
inline const FVector2D FVector2D::ZeroVector{ 0, 0 };

extern std::mt19937 BenchRandom;
struct FMath
{
	template <typename A, typename B> static auto Max(A X, B Y) { return X > Y ? X : Y; }
	template <typename A, typename B> static auto Min(A X, B Y) { return X < Y ? X : Y; }
	template <typename T, typename A, typename B> static T Clamp(T X, A Lo, B Hi) { return X < Lo ? T(Lo) : X > Hi ? T(Hi) : X; }
	template <typename T> static T Abs(T X) { return X < 0 ? -X : X; }
	template <typename T> static T Square(T X) { return X * X; }
	static double Acos(double X) { return std::acos(X); }
	static double RadiansToDegrees(double X) { return X * 180.0 / M_PI; }
	static float FRand() { return std::uniform_real_distribution<float>(0.f, 1.f)(BenchRandom); }
	static bool RandBool() { return FRand() < 0.5f; }
	static float FRandRange(float A, float B) { return A + (B - A) * FRand(); }
	static FVector2D RandPointInCircle(float R)
	{
		const double L = R * std::sqrt(FRand()), A = FRand() * 2.0 * M_PI;
		return { L * std::cos(A), L * std::sin(A) };
	}
	static FVector2D Vector2DInterpTo(const FVector2D& C, const FVector2D& T, float Dt, float Speed)
	{
		const double Alpha = Clamp(Dt * Speed, 0.f, 1.f);
		return { C.X + (T.X - C.X) * Alpha, C.Y + (T.Y - C.Y) * Alpha };
	}
	/** As in the engine's UnrealMath.cpp. */
	static FRotator RInterpConstantTo(const FRotator& C, const FRotator& T, float Dt, float Speed)
	{
		if (Dt == 0.f || C == T) { return C; }
		const double Step = Speed * Dt;
		const FRotator D = (T - C).GetNormalized();
		return FRotator(C.Pitch + Clamp(D.Pitch, -Step, Step), C.Yaw + Clamp(D.Yaw, -Step, Step), 0).GetNormalized();
	}
};
template <typename T> struct TNumericLimits { static T Max() { return std::numeric_limits<T>::max(); } };

// ------------------------------------------------------------------------------------- containers
template <typename T> class TArray
{
public:
	std::vector<T> V;
	int32 Num() const { return int32(V.size()); }
	void Add(const T& X) { V.push_back(X); }
	void RemoveAt(int32 I) { V.erase(V.begin() + I); }
	T& operator[](int32 I) { return V[I]; }
	auto begin() const { return V.begin(); }
	auto end() const { return V.end(); }
};
template <typename T> class TWeakObjectPtr
{
	T* P = nullptr;
public:
	TWeakObjectPtr() = default;
	TWeakObjectPtr(T* In) : P(In) {}
	bool IsValid() const { return P != nullptr; }
	T* Get() const { return P; }
	T* operator->() const { return P; }
};

// ------------------------------------------------------------------------------------- the world
class UWorld;
class UObject {};
class AActor : public UObject
{
public:
	virtual ~AActor() = default;
	FString Name;
	UWorld* World = nullptr;
	UWorld* GetWorld() const { return World; }
};
inline bool IsValid(const AActor* A) { return A != nullptr; }
inline FString GetNameSafe(const AActor* A) { return A ? A->Name : FString("None"); }
template <typename To, typename From> To* Cast(From* X) { return dynamic_cast<To*>(X); }

enum ECollisionChannel { ECC_WorldStatic, ECC_WorldDynamic, ECC_Pawn, ECC_GameTraceChannel1, ECC_GameTraceChannel2 };
struct FCollisionObjectQueryParams { void AddObjectTypesToQuery(ECollisionChannel) {} };
struct FCollisionQueryParams { FCollisionQueryParams(int, bool, const AActor*) {} };
struct FCollisionShape
{
	double Radius = 0, HalfHeight = 0;
	static FCollisionShape MakeSphere(float R) { return { R, R }; }
	static FCollisionShape MakeCapsule(float R, float H) { return { R, H }; }
};
struct FQuat { static const FQuat Identity; };
inline const FQuat FQuat::Identity{};
struct FHitResult
{
	double Distance = 0;
	FVector ImpactPoint, ImpactNormal;
	bool bStartPenetrating = false;
};
class UWorld
{
public:
	double Time = 0;
	double GetTimeSeconds() const { return Time; }
	float GetGravityZ() const { return -980.f; }
	/** Level geometry only. Shape: an upright capsule; radius 0 is a line. In bench.cpp. */
	bool Sweep(FHitResult& Hit, const FVector& From, const FVector& To, double Radius, double HalfHeight) const;
	bool SweepSingleByObjectType(FHitResult& H, const FVector& A, const FVector& B, const FQuat&, const FCollisionObjectQueryParams&, const FCollisionShape& S, const FCollisionQueryParams&) const { return Sweep(H, A, B, S.Radius, S.HalfHeight); }
	bool SweepSingleByChannel(FHitResult& H, const FVector& A, const FVector& B, const FQuat&, ECollisionChannel, const FCollisionShape& S, const FCollisionQueryParams&) const { return Sweep(H, A, B, S.Radius, S.HalfHeight); }
	bool LineTraceSingleByObjectType(FHitResult& H, const FVector& A, const FVector& B, const FCollisionObjectQueryParams&, const FCollisionQueryParams&) const { return Sweep(H, A, B, 0, 0); }
	bool LineTraceSingleByChannel(FHitResult& H, const FVector& A, const FVector& B, ECollisionChannel, const FCollisionQueryParams&) const { return Sweep(H, A, B, 0, 0); }
};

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
