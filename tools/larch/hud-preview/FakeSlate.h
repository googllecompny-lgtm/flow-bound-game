// A stand-in for the parts of Slate that Game/Larch/Source/Larch/UI/SLarchHud.cpp uses. Instead of
// drawing, it writes the shapes down, and hud.py makes a picture of them. See hud.py.
#pragma once
#include "FakeLarch.h"
#include <cstring>
#ifdef HUD_BENCH
#define private public
#endif
#include "Pieces/LarchPiece.h"
#include "Pieces/LarchPieceSet.h"
#undef private

struct FVector2f
{
	float X = 0, Y = 0;
	FVector2f() = default;
	FVector2f(float A, float B) : X(A), Y(B) {}
	explicit FVector2f(const FVector2D& V) : X(float(V.X)), Y(float(V.Y)) {}
	static const FVector2f ZeroVector;
	FVector2f operator+(const FVector2f& O) const { return { X + O.X, Y + O.Y }; }
	FVector2f operator-(const FVector2f& O) const { return { X - O.X, Y - O.Y }; }
	FVector2f operator*(float S) const { return { X * S, Y * S }; }
	FVector2f& operator*=(float S) { X *= S; Y *= S; return *this; }
};
inline const FVector2f FVector2f::ZeroVector;
struct FColor { unsigned char R, G, B, A; };
struct FLinearColor
{
	float R, G, B, A;
	FLinearColor() : R(0), G(0), B(0), A(1) {}
	FLinearColor(float InR, float InG, float InB, float InA = 1.f) : R(InR), G(InG), B(InB), A(InA) {}
	FLinearColor operator*(const FLinearColor& O) const { return { R * O.R, G * O.G, B * O.B, A * O.A }; }
	FLinearColor operator*(float S) const { return { R * S, G * S, B * S, A * S }; }
	FLinearColor operator+(const FLinearColor& O) const { return { R + O.R, G + O.G, B + O.B, A + O.A }; }
	FLinearColor operator-(const FLinearColor& O) const { return { R - O.R, G - O.G, B - O.B, A - O.A }; }
	static unsigned char Out(float X, bool bCurve) { X = std::clamp(X, 0.f, 1.f); return (unsigned char)(255 * (bCurve ? (X <= .0031308f ? X * 12.92f : 1.055f * std::pow(X, 1 / 2.4f) - .055f) : X) + .5f); }
	FColor ToFColor(bool) const { return { Out(R, true), Out(G, true), Out(B, true), Out(A, false) }; }
};
using SlateIndex = int32;
enum class ESlateVertexRounding { Disabled };
enum class ESlateDrawEffect { None };
struct FSlateRenderTransform {};
struct FSlateLayoutTransform { FVector2f At; explicit FSlateLayoutTransform(const FVector2f& P) : At(P) {} };
struct FPaintGeometry { FVector2f At; FSlateRenderTransform T; const FSlateRenderTransform& GetAccumulatedRenderTransform() const { return T; } };
struct FGeometry
{
	FVector2D Size;
	FVector2D GetLocalSize() const { return Size; }
	FPaintGeometry ToPaintGeometry() const { return {}; }
	FPaintGeometry ToPaintGeometry(const FVector2f&, const FSlateLayoutTransform& T) const { return { T.At, {} }; }
};
struct FSlateVertex
{
	FVector2f P; FColor C;
	template <ESlateVertexRounding> static FSlateVertex Make(const FSlateRenderTransform&, const FVector2f& P, const FVector2f&, const FColor& C) { return { P, C }; }
};
struct FSlateResourceHandle {};
struct FSlateBrush {};
struct FCoreStyle
{
	static FCoreStyle& Get() { static FCoreStyle S; return S; }
	const FSlateBrush* GetBrush(const char*) const { static FSlateBrush B; return &B; }
	static struct FSlateFontInfo GetDefaultFontStyle(const FName& Weight, int32 Size);
};
struct FSlateFontInfo { std::string Weight; int32 Size = 10; int32 LetterSpacing = 0; };
inline FSlateFontInfo FCoreStyle::GetDefaultFontStyle(const FName& Weight, int32 Size) { return { Weight.S, Size, 0 }; }
struct FFontMeasure { FVector2D Measure(const FString& S, const FSlateFontInfo& F) const; };
struct FSlateRenderer { FSlateResourceHandle GetResourceHandle(const FSlateBrush&) const { return {}; } const FFontMeasure* GetFontMeasureService() const { static FFontMeasure M; return &M; } };
struct FSlateApplication { static FSlateApplication& Get() { static FSlateApplication A; return A; } const FSlateRenderer* GetRenderer() const { static FSlateRenderer R; return &R; } };
struct FSlateWindowElementList {};
struct FSlateRect {};
struct FWidgetStyle {};
struct FPaintArgs {};
struct FSlateDrawElement
{
	static void MakeCustomVerts(FSlateWindowElementList&, int32 Layer, const FSlateResourceHandle&, const TArray<FSlateVertex>&, const TArray<SlateIndex>&, void*, int, int);
	static void MakeLines(FSlateWindowElementList&, int32 Layer, const FPaintGeometry&, const TArray<FVector2f>&, ESlateDrawEffect, const FLinearColor&, bool, float);
	static void MakeText(FSlateWindowElementList&, int32 Layer, const FPaintGeometry&, const FString&, const FSlateFontInfo&, ESlateDrawEffect, const FLinearColor&);
};
enum class EVisibility { HitTestInvisible, Collapsed };
enum class EInvalidateWidgetReason { Paint };
struct SLeafWidget
{
	virtual ~SLeafWidget() = default;
	void SetVisibility(EVisibility) {}
	void SetCanTick(bool) {}
	void Invalidate(EInvalidateWidgetReason) {}
	virtual int32 OnPaint(const FPaintArgs&, const FGeometry&, const FSlateRect&, FSlateWindowElementList&, int32, const FWidgetStyle&, bool) const { return 0; }
	virtual FVector2D ComputeDesiredSize(float) const { return {}; }
	virtual void Tick(const FGeometry&, const double, const float) {}
};
#define SLATE_BEGIN_ARGS(W) struct FArguments { FArguments()
#define SLATE_ARGUMENT(Type, Name) Type _##Name;
#define SLATE_END_ARGS() };

struct FText
{
	std::string S;
	FString ToString() const { return FString(S.c_str()); }
	static FText AsNumber(int N) { return { std::to_string(N) }; }
	static FText Format(const FText& F, const FText& A) { std::string R = F.S; const size_t At = R.find("{0}"); return { R.replace(At, 3, A.S) }; }
};
#define LOCTEXT(Key, Words) FText{ Words }

struct APlayerState : AActor { float GetPingInMilliseconds() const { return 32.f; } };
class ALarchDuellist : public APlayerState
{
public:
	ELarchElement Element = ELarchElement::Burr;
	int32 Rounds = 0;
	std::string Player;
	ELarchElement GetElement() const { return Element; }
	int32 GetRoundsWon() const { return Rounds; }
	FString GetPlayerName() const { return FString(Player.c_str()); }
};
class ALarchGameState : public AActor
{
public:
	static constexpr int32 RoundsToWin = 3;
	static constexpr uint8 NoSide = 255;
	ELarchPhase Phase = ELarchPhase::Fighting;
	int32 Round = 1;
	uint8 LastWinner = NoSide;
	bool bTraining = false;
	float Left = 71.f;
	ALarchDuellist Duellists[2];
	float GetSecondsLeft() const { return Left; }
	const ALarchDuellist* GetDuellist(uint8 Side) const { return &Duellists[Side]; }
};
extern ALarchGameState HudState;
extern bool bHudIsClient;
class ALarchPlayerController : public AActor
{
public:
	ALarchCharacter* Pawn = nullptr;
	FRotator Control;
	ALarchCharacter* GetPawn() const { return Pawn; }
	FRotator GetControlRotation() const { return Control; }
};
namespace LarchSides { FLinearColor Colour(uint8 Side); FLinearColor Glow(uint8 Side); }
struct ULarchUserSettings { static float GetFlashScale() { return 1.f; } };
