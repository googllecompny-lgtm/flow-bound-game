// A very small stand-in for the parts of Unreal's Core that the game's pure sums use, so that the
// sums and their automation tests can be compiled and run without the engine. See run.py.
// It is not the engine: what it gets wrong, this check gets wrong.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <functional>
#include <string>
#include <vector>

using int32 = int32_t;
using uint8 = uint8_t;
using TCHAR = char;
#define TEXT(x) x
#define UENUM(...)
#define UMETA(...)
#define LARCH_API
#define WITH_DEV_AUTOMATION_TESTS 1

struct ESearchCase { enum Type { CaseSensitive, IgnoreCase }; };
struct FString
{
	std::string S;
	FString() = default;
	FString(const char* In) : S(In) {}
	FString(std::string In) : S(std::move(In)) {}
	const char* operator*() const { return S.c_str(); }
	bool operator==(const FString& O) const { return Equals(O, ESearchCase::IgnoreCase); } // as in Unreal
	bool IsEmpty() const { return S.empty(); }
	bool Equals(const FString& O, ESearchCase::Type Case = ESearchCase::CaseSensitive) const
	{
		return S.size() == O.S.size() && std::equal(S.begin(), S.end(), O.S.begin(), [Case](char A, char B) { return Case == ESearchCase::IgnoreCase ? tolower(A) == tolower(B) : A == B; });
	}
	FString Replace(const char* From, const char* To) const
	{
		std::string R = S;
		for (size_t At = 0; (At = R.find(From, At)) != std::string::npos; At += std::string(To).size()) { R.replace(At, std::string(From).size(), To); }
		return R;
	}
	FString TrimStartAndEnd() const
	{
		const size_t A = S.find_first_not_of(" \t"), B = S.find_last_not_of(" \t");
		return A == std::string::npos ? FString() : FString(S.substr(A, B - A + 1));
	}
	template <typename... T> static FString Printf(const char* Format, T... Args)
	{
		std::string R(snprintf(nullptr, 0, Format, Args...) + 1, '\0');
		snprintf(R.data(), R.size(), Format, Args...);
		R.pop_back();
		return R;
	}
};
struct UGameplayStatics
{
	/** "?A=1?B=2": the value of one key, as UGameplayStatics::ParseOption reads it. */
	static FString ParseOption(const FString& Options, const FString& Key)
	{
		size_t At = 0;
		while ((At = Options.S.find('?', At)) != std::string::npos)
		{
			const std::string Pair = Options.S.substr(At + 1, Options.S.find('?', At + 1) - At - 1);
			const size_t Is = Pair.find('=');
			if (FString(Pair.substr(0, Is)).Equals(Key, ESearchCase::IgnoreCase)) { return Is == std::string::npos ? FString() : FString(Pair.substr(Is + 1)); }
			++At;
		}
		return FString();
	}
};

struct FVector
{
	double X = 0, Y = 0, Z = 0;
	FVector() = default;
	FVector(double A, double B, double C) : X(A), Y(B), Z(C) {}
	static const FVector ZeroVector;
	FVector operator+(const FVector& O) const { return { X + O.X, Y + O.Y, Z + O.Z }; }
	FVector operator-(const FVector& O) const { return { X - O.X, Y - O.Y, Z - O.Z }; }
	FVector operator*(double F) const { return { X * F, Y * F, Z * F }; }
	FVector operator-() const { return { -X, -Y, -Z }; }
	bool Equals(const FVector& O, double T = 1e-4) const { return std::abs(X - O.X) <= T && std::abs(Y - O.Y) <= T && std::abs(Z - O.Z) <= T; }
	double SizeSquared() const { return X * X + Y * Y + Z * Z; }
	double Size() const { return std::sqrt(SizeSquared()); }
	FVector GetSafeNormal() const { const double L = Size(); return L > 1e-8 ? *this * (1 / L) : FVector(); }
	FString ToCompactString() const { return FString::Printf("(%g, %g, %g)", X, Y, Z); }
	static double DotProduct(const FVector& A, const FVector& B) { return A.X * B.X + A.Y * B.Y + A.Z * B.Z; }
	static double Dist(const FVector& A, const FVector& B) { return (A - B).Size(); }
	static double Dist2D(const FVector& A, const FVector& B) { return std::hypot(A.X - B.X, A.Y - B.Y); }
};
inline const FVector FVector::ZeroVector;
struct FVector2D
{
	double X = 0, Y = 0;
	FVector2D() = default;
	FVector2D(double A, double B) : X(A), Y(B) {}
	explicit FVector2D(const FVector& V) : X(V.X), Y(V.Y) {}
	FVector2D operator+(const FVector2D& O) const { return { X + O.X, Y + O.Y }; }
	FVector2D operator-(const FVector2D& O) const { return { X - O.X, Y - O.Y }; }
	FVector2D operator*(double F) const { return { X * F, Y * F }; }
	FVector2D operator-() const { return { -X, -Y }; }
	double SizeSquared() const { return X * X + Y * Y; }
	double Size() const { return std::sqrt(SizeSquared()); }
	FVector2D GetSafeNormal() const { const double L = Size(); return L > 1e-4 ? *this * (1 / L) : FVector2D(); }
	bool IsNearlyZero() const { return std::abs(X) < 1e-4 && std::abs(Y) < 1e-4; }
	static double DotProduct(const FVector2D& A, const FVector2D& B) { return A.X * B.X + A.Y * B.Y; }
};
struct FRotator
{
	double Pitch = 0, Yaw = 0, Roll = 0;
	FRotator() = default;
	FRotator(double P, double Y, double R) : Pitch(P), Yaw(Y), Roll(R) {}
	static double Axis(double A) { A = std::fmod(A, 360.0); return A > 180.0 ? A - 360.0 : A <= -180.0 ? A + 360.0 : A; }
	FRotator GetNormalized() const { return { Axis(Pitch), Axis(Yaw), Axis(Roll) }; }
	bool Equals(const FRotator& O, double T) const { return std::abs(Axis(Pitch - O.Pitch)) <= T && std::abs(Axis(Yaw - O.Yaw)) <= T && std::abs(Axis(Roll - O.Roll)) <= T; }
};

struct FMath
{
	template <typename A, typename B> static auto Max(A X, B Y) { return X > Y ? X : Y; }
	template <typename A, typename B> static auto Min(A X, B Y) { return X < Y ? X : Y; }
	template <typename T> static T Min3(T A, T B, T C) { return std::min(A, std::min(B, C)); }
	template <typename T> static T Max3(T A, T B, T C) { return std::max(A, std::max(B, C)); }
	template <typename T> static T Clamp(T X, T A, T B) { return X < A ? A : X > B ? B : X; }
	template <typename T> static T Abs(T X) { return std::abs(X); }
	static FVector Lerp(const FVector& A, const FVector& B, float Alpha) { return A + (B - A) * Alpha; }
	template <typename A, typename B> static bool IsNearlyEqual(A X, B Y, double T) { return std::abs(double(X) - double(Y)) <= T; }
	static FRotator RInterpConstantTo(const FRotator& C, const FRotator& T, float Dt, float Speed)
	{
		auto Step = [&](double From, double To) { const double D = FRotator::Axis(To - From), M = double(Speed) * Dt; return From + Clamp(D, -M, M); };
		return { Step(C.Pitch, T.Pitch), Step(C.Yaw, T.Yaw), Step(C.Roll, T.Roll) };
	}
	/** Closest points of two segments, found by going back and forth between them until nothing changes. */
	static void SegmentDistToSegmentSafe(FVector A1, FVector B1, FVector A2, FVector B2, FVector& P1, FVector& P2)
	{
		auto On = [](const FVector& P, const FVector& A, const FVector& B) { const FVector D = B - A; const double L = D.SizeSquared(); return L < 1e-9 ? A : A + D * Clamp(FVector::DotProduct(P - A, D) / L, 0.0, 1.0); };
		P1 = (A1 + B1) * 0.5;
		for (int Round = 0; Round < 5000; ++Round) { P2 = On(P1, A2, B2); P1 = On(P2, A1, B1); }
	}
};

// ------------------------------------------------------------------------------- automation tests
enum class EAutomationTestFlags { ProductFilter };
constexpr EAutomationTestFlags EAutomationTestFlags_ApplicationContextMask = EAutomationTestFlags::ProductFilter;
constexpr EAutomationTestFlags operator|(EAutomationTestFlags A, EAutomationTestFlags) { return A; }
struct FTest
{
	const char* Name;
	int Checks = 0, Bad = 0;
	static std::vector<FTest*>& All() { static std::vector<FTest*> List; return List; }
	explicit FTest(const char* N) : Name(N) { All().push_back(this); }
	virtual bool RunTest(const FString&) = 0;
	bool Note(bool bOk, const FString& What) { ++Checks; if (!bOk) { ++Bad; printf("    failed: %s\n", *What); } return bOk; }
	void AddError(const FString& What) { Note(false, What); }
	bool TestTrue(const FString& W, bool b) { return Note(b, W); }
	bool TestFalse(const FString& W, bool b) { return Note(!b, W); }
	bool TestEqual(const FString& W, float A, float B, float T = 1e-4f) { return Note(std::abs(A - B) <= T, FString::Printf("%s: %g, expected %g", *W, A, B)); }
	bool TestEqual(const FString& W, const FVector& A, const FVector& B) { return Note(A.Equals(B), W); }
	bool TestEqual(const FString& W, const FString& A, const char* B) { return Note(A == FString(B), W); }
};
#define IMPLEMENT_SIMPLE_AUTOMATION_TEST(Class, Title, Flags) struct Class : FTest { Class() : FTest(Title) {} bool RunTest(const FString& Parameters) override; } static Class##Instance;
