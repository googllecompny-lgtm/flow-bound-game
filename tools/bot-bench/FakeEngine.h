// A very small stand-in for the parts of Unreal Engine that the practice bots' source files use, so
// that those files can be compiled and run without the engine. Used by the bench for the spike's bot
// (FakeUnreal.h, here) and by the bench for the game (tools/larch/duel-bench). It is not the engine:
// what it gets wrong, the benches get wrong.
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
	FString Left(int32 N) const { return FString(S.substr(0, N).c_str()); }
	static FString FromInt(int32 N) { return FString(std::to_string(N).c_str()); }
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
	FName() = default;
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
	FVector operator/(double S) const { return { X / S, Y / S, Z / S }; }
	FVector& operator+=(const FVector& O) { return *this = *this + O; }
	FVector& operator-=(const FVector& O) { return *this = *this - O; }
	bool ContainsNaN() const { return !(std::isfinite(X) && std::isfinite(Y) && std::isfinite(Z)); }
	double SizeSquared() const { return DotProduct(*this, *this); }
	static double DistSquared(const FVector& A, const FVector& B) { return (A - B).SizeSquared(); }
	bool IsNearlyZero() const { return std::fabs(X) < 1e-4 && std::fabs(Y) < 1e-4 && std::fabs(Z) < 1e-4; }
	FVector GetSafeNormal2D() const { return FVector(X, Y, 0).GetSafeNormal(); }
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
	/** Yaw only. */
	FVector UnrotateVector(const FVector& V) const { return V.RotateAngleAxis(-Yaw, FVector::UpVector); }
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
	FVector2D() = default;
	FVector2D(double InX, double InY) : X(InX), Y(InY) {}
	explicit FVector2D(const FVector& V) : X(V.X), Y(V.Y) {}
	static const FVector2D ZeroVector;
	FVector2D operator+(const FVector2D& O) const { return { X + O.X, Y + O.Y }; }
	FVector2D operator-(const FVector2D& O) const { return { X - O.X, Y - O.Y }; }
	FVector2D operator*(double S) const { return { X * S, Y * S }; }
	FVector2D operator-() const { return { -X, -Y }; }
	static double DotProduct(const FVector2D& A, const FVector2D& B) { return A.X * B.X + A.Y * B.Y; }
	double SizeSquared() const { return X * X + Y * Y; }
	double Size() const { return std::sqrt(SizeSquared()); }
	FVector2D GetSafeNormal() const { const double L = Size(); return L > 1e-4 ? *this * (1.0 / L) : FVector2D(); }
	bool IsNearlyZero() const { return std::fabs(X) < 1e-4 && std::fabs(Y) < 1e-4; }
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
	template <typename T> static T Min3(T A, T B, T C) { return std::min(A, std::min(B, C)); }
	template <typename T> static T Max3(T A, T B, T C) { return std::max(A, std::max(B, C)); }
	template <typename A> static A Lerp(const A& From, const A& To, double Alpha) { return From + (To - From) * Alpha; }
	static float Sin(double X) { return float(std::sin(X)); }
	static float Cos(double X) { return float(std::cos(X)); }
	static double Atan2(double Y, double X) { return std::atan2(Y, X); }
	static float DegreesToRadians(double X) { return float(X * M_PI / 180.0); }
	static int32 CeilToInt32(double X) { return int32(std::ceil(X)); }
	static int32 RoundToInt32(double X) { return int32(std::floor(X + 0.5)); }
	static float FInterpConstantTo(float C, float T, float Dt, float Speed) { return C + Clamp(T - C, -Speed * Dt, Speed * Dt); }
	static FVector VInterpTo(const FVector& C, const FVector& T, float Dt, float Speed) { return C + (T - C) * Clamp(Dt * Speed, 0.f, 1.f); }
	static FVector ClosestPointOnSegment(const FVector& P, const FVector& A, const FVector& B)
	{
		const double L = FVector::DistSquared(A, B);
		return L < 1e-9 ? A : A + (B - A) * Clamp(FVector::DotProduct(P - A, B - A) / L, 0.0, 1.0);
	}
	/** Closest points of two segments, found by going back and forth between them. Good to a millimetre for bodies and flights. */
	static void SegmentDistToSegmentSafe(const FVector& A1, const FVector& B1, const FVector& A2, const FVector& B2, FVector& P1, FVector& P2)
	{
		P1 = (A1 + B1) * 0.5;
		for (int Round = 0; Round < 60; ++Round) { P2 = ClosestPointOnSegment(P1, A2, B2); P1 = ClosestPointOnSegment(P2, A1, B1); }
	}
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
	TArray() = default;
	TArray(std::initializer_list<T> In) : V(In) {}
	int32 Num() const { return int32(V.size()); }
	bool IsEmpty() const { return V.empty(); }
	void Reset() { V.clear(); }
	void Add(const T& X) { V.push_back(X); }
	void RemoveAt(int32 I) { V.erase(V.begin() + I); }
	T& operator[](int32 I) { return V[I]; }
	const T& operator[](int32 I) const { return V[I]; }
	auto begin() const { return V.begin(); }
	auto end() const { return V.end(); }
	auto begin() { return V.begin(); }
	auto end() { return V.end(); }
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
	bool operator==(const T* O) const { return P == O; }
	bool operator<(const TWeakObjectPtr& O) const { return P < O.P; }
};
template <typename K, typename V> class TMap
{
	std::map<K, V> M;
public:
	V* Find(const K& Key) { const auto It = M.find(Key); return It == M.end() ? nullptr : &It->second; }
	void Add(const K& Key, const V& Value) { M[Key] = Value; }
};

// ------------------------------------------------------------------------------------- the world
class UWorld;
class UObject {};
struct FLifetimeProperty;
struct FTransform { explicit FTransform(const FVector&) {} };
enum ENetMode { NM_Standalone, NM_DedicatedServer };
class AActor : public UObject
{
public:
	virtual ~AActor() = default;
	FString Name;
	UWorld* World = nullptr;
	FVector Place;
	bool bDestroyed = false;
	UWorld* GetWorld() const { return World; }
	FVector GetActorLocation() const { return Place; }
	void SetActorLocation(const FVector& P) { Place = P; }
	void Destroy() { bDestroyed = true; }
	void FinishSpawning(const FTransform&) {}
	bool HasAuthority() const { return true; }
	void ForceNetUpdate() {}
	ENetMode GetNetMode() const { return NM_DedicatedServer; } // draws nothing
	static int StaticClass() { return 0; }
	virtual void Tick(float) {}
	virtual void BeginPlay() {}
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>&) const {}
};
inline bool IsValid(const AActor* A) { return A != nullptr; }
inline FString GetNameSafe(const AActor* A) { return A ? A->Name : FString("None"); }
template <typename To, typename From> To* Cast(From* X) { return dynamic_cast<To*>(X); }

enum ECollisionChannel { ECC_WorldStatic, ECC_WorldDynamic, ECC_Pawn, ECC_GameTraceChannel1, ECC_GameTraceChannel2 };
struct FCollisionObjectQueryParams { FCollisionObjectQueryParams() = default; explicit FCollisionObjectQueryParams(ECollisionChannel) {} void AddObjectTypesToQuery(ECollisionChannel) {} };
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
	FVector ImpactPoint, ImpactNormal, Location;
	bool bStartPenetrating = false;
};
/** Every live object of one class that was made with SpawnActorDeferred. */
template <typename T> struct TBenchList { static inline std::vector<T*> All; };
class UWorld
{
public:
	double Time = 0;
	template <typename T, typename... Rest> T* SpawnActorDeferred(Rest&&...)
	{
		T* Made = new T();
		Made->World = this;
		TBenchList<T>::All.push_back(Made);
		return Made;
	}
	double GetTimeSeconds() const { return Time; }
	float GetGravityZ() const { return -980.f; }
	/** Level geometry only. Shape: an upright capsule; radius 0 is a line. In bench.cpp. */
	bool Sweep(FHitResult& Hit, const FVector& From, const FVector& To, double Radius, double HalfHeight) const;
	bool SweepSingleByObjectType(FHitResult& H, const FVector& A, const FVector& B, const FQuat&, const FCollisionObjectQueryParams&, const FCollisionShape& S, const FCollisionQueryParams&) const { return Sweep(H, A, B, S.Radius, S.HalfHeight); }
	bool SweepSingleByChannel(FHitResult& H, const FVector& A, const FVector& B, const FQuat&, ECollisionChannel, const FCollisionShape& S, const FCollisionQueryParams&) const { return Sweep(H, A, B, S.Radius, S.HalfHeight); }
	bool LineTraceSingleByObjectType(FHitResult& H, const FVector& A, const FVector& B, const FCollisionObjectQueryParams&, const FCollisionQueryParams&) const { return Sweep(H, A, B, 0, 0); }
	bool LineTraceSingleByChannel(FHitResult& H, const FVector& A, const FVector& B, ECollisionChannel, const FCollisionQueryParams&) const { return Sweep(H, A, B, 0, 0); }
};
