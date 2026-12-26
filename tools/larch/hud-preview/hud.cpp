// Sets up a few moments of a duel, lets the game's own SLarchHud draw them, and writes down every shape. See hud.py.
#define HUD_BENCH
#include "FakeSlate.h"
#define private public
#include "UI/SLarchHud.h"
#undef private

std::mt19937 BenchRandom;
ALarchGameState HudState;
bool bHudIsClient = false;
void BenchLog(const FString&) {}
static FVector2D Screen;

FLinearColor LarchSides::Colour(uint8 S) { return S == 0 ? FLinearColor(0.6584f, 0.0630f, 0.0044f) : FLinearColor(0.0086f, 0.0497f, 0.2346f); }
FLinearColor LarchSides::Glow(uint8 S) { return S == 0 ? FLinearColor(1.f, 0.4342f, 0.1070f) : FLinearColor(0.1221f, 0.4342f, 1.f); }
FVector2D FFontMeasure::Measure(const FString& S, const FSlateFontInfo& F) const
{
	// Close enough to place text; the real widths come from the engine's font.
	double W = 0;
	for (char C : S.S) { W += (strchr("il.,' 1I", C) ? 0.33 : isupper(C) ? 0.68 : isdigit(C) ? 0.57 : 0.54) + F.LetterSpacing / 1000.0; }
	return { W * F.Size * 4 / 3, F.Size * 4 / 3 * 1.2 };
}
static void Colour(const FColor& C) { printf(" %d %d %d %d", C.R, C.G, C.B, C.A); }
void FSlateDrawElement::MakeCustomVerts(FSlateWindowElementList&, int32 L, const FSlateResourceHandle&, const TArray<FSlateVertex>& V, const TArray<SlateIndex>& I, void*, int, int)
{
	for (int32 T = 0; T + 2 < I.Num(); T += 3) { printf("tri %d", L); Colour(V[I[T]].C); for (int32 K = 0; K < 3; ++K) { printf(" %.2f %.2f", V[I[T + K]].P.X, V[I[T + K]].P.Y); } puts(""); }
}
void FSlateDrawElement::MakeLines(FSlateWindowElementList&, int32 L, const FPaintGeometry&, const TArray<FVector2f>& P, ESlateDrawEffect, const FLinearColor& C, bool, float Thick)
{
	printf("line %d", L); Colour(C.ToFColor(true)); printf(" %.2f", Thick);
	for (const FVector2f& X : P) { printf(" %.2f %.2f", X.X, X.Y); }
	puts("");
}
void FSlateDrawElement::MakeText(FSlateWindowElementList&, int32 L, const FPaintGeometry& G, const FString& S, const FSlateFontInfo& F, ESlateDrawEffect, const FLinearColor& C)
{
	printf("text %d", L); Colour(C.ToFColor(true)); printf(" %.2f %.2f %d %d %s %s\n", G.At.X, G.At.Y, F.Size, F.LetterSpacing, F.Weight.c_str(), *S);
}
bool UWorld::Sweep(FHitResult&, const FVector&, const FVector&, double, double) const { return false; }
float LarchCombat_Time = 0;

int main(int Argc, char** Argv)
{
	const std::string Scene = Argv[1];
	Screen = { std::stod(Argv[2]), std::stod(Argv[3]) };
	static UWorld World;
	World.Time = 100;
	static ALarchCharacter F[2];
	static ULarchPieceSet Sets[2];
	static ALarchPlayerController Player;
	Player.World = &World; Player.Pawn = &F[0];
	HudState.Duellists[1].Player = "Bot (Hard)";
	HudState.Duellists[1].Element = ELarchElement::Coal; F[1].Element = ELarchElement::Coal;
	for (int S = 0; S < 2; ++S)
	{
		F[S].World = &World; F[S].Side = S; F[S].Place = FVector(S ? 1200 : 0, 0, 92); F[S].Abilities.Avatar = &F[S]; F[S].Pieces = &Sets[S]; Sets[S].Owner = &F[S];
		TBenchList<ALarchCharacter>::All.push_back(&F[S]);
		for (int I = 0; I < 3; ++I) { ALarchPiece* P = World.SpawnActorDeferred<ALarchPiece>(); P->Holder = &F[S]; P->Slot = I; Sets[S].Pieces.Add(P); }
	}
	auto Set = [&](int S, int I, ELarchPieceState State, FVector At, float Ago, float Length = 0)
	{
		ALarchPiece* P = Sets[S].Pieces[I];
		P->Move.State = State; P->Move.To = P->Move.From = At; P->Place = At; P->Move.StartTime = float(World.Time) - Ago; P->Move.Duration = Length;
	};
	static SLarchHud Hud;
	SLarchHud::FArguments Arguments; Arguments._Owner = &Player;
	Hud.Construct(Arguments);
	FSlateWindowElementList Elements;
	const FGeometry G{ Screen };

	Hud.Tick(G, 0, 0.016f);
	if (Scene == "fight" || Scene == "win")
	{
		F[0].Abilities.Health = 62; F[1].Abilities.Health = 41; F[0].Abilities.DashCharges = 1.4f; F[0].Abilities.Charge = 100;
		HudState.Duellists[0].Rounds = 1; HudState.Duellists[1].Rounds = 1; HudState.Round = 3;
		Set(0, 1, ELarchPieceState::Lodged, FVector(900, 450, 17), 4);
		Set(0, 2, ELarchPieceState::Lodged, FVector(-300, -700, 17), 1);
		Set(1, 0, ELarchPieceState::Flying, FVector(300, 0, 17), 0.1f, 0.5f);
		Set(1, 1, ELarchPieceState::Reforming, FVector(1200, 0, 90), 3, 5);
		Set(1, 2, ELarchPieceState::Returning, FVector(-500, 800, 90), 0.1f, 0.5f);
		Hud.Tick(G, 0, 0.3f);
	}
	if (Scene == "low") { F[0].Abilities.Health = 9; F[1].Abilities.Health = 80; HudState.Left = 8; F[0].Abilities.Charge = 45; Set(0, 0, ELarchPieceState::Reforming, FVector(), 1, 5); Set(0, 1, ELarchPieceState::Reforming, FVector(), 3, 5); Set(0, 2, ELarchPieceState::Lodged, FVector(500, 100, 17), 1); Hud.Tick(G, 0, 0.1f); }
	if (Scene == "start") { HudState.Phase = ELarchPhase::Countdown; HudState.Left = 1.7f; Hud.Tick(G, 0, 0.016f); }
	if (Scene == "win") { HudState.Phase = ELarchPhase::MatchOver; HudState.LastWinner = 0; HudState.Duellists[0].Rounds = 3; F[1].Abilities.Health = 0; Hud.Tick(G, 0, 1); }
	Hud.OnPaint(FPaintArgs(), G, FSlateRect(), Elements, 0, FWidgetStyle(), true);
	return 0;
}
float UCharacterMovementComponent::GetMaxSpeed() const { return 620.f; }
double UAbilitySystemComponent::Now() const { return 0; }
bool UAbilitySystemComponent::HasMatchingGameplayTag(FGameplayTag) const { return false; }
FRotator ALarchCharacter::GetBaseAimRotation() const { return {}; }
FVector ALarchCharacter::GetMuzzleLocation(const FVector&) const { return Place; }
void ALarchCharacter::ShowImpact(ELarchImpact, const FVector&, const FVector&, uint8) {}
ALarchPiece::ALarchPiece() {}
void ALarchPiece::OnMoveChanged() {}
void ALarchPiece::UpdateLook(float) {}
void ALarchPiece::BeginPlay() {}
void ALarchPiece::OnRep_Move() {}
void ALarchPiece::OnRep_Holder() {}
void ALarchPiece::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>&) const {}
ULarchPieceSet::ULarchPieceSet() {}
void ULarchPieceSet::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>&) const {}
#include "Combat/LarchCombat.h"
#include "Combat/LarchZone.h"
float LarchCombat::ServerTime(const UObject*) { return 100.f; }
bool LarchCombat::IsRoundRunning(const UObject*) { return true; }
void FLarchHit::TakePushFrom(const FLarchMoveRow&) {}
void DealDamage(ALarchCharacter*, ALarchCharacter*, float) {}
void SendPush(ALarchCharacter*, ALarchCharacter*, const FVector&, float, float, float) {}
void ALarchZone::Draw() {}
ALarchZone::ALarchZone() {}
void ALarchZone::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>&) const {}
void ULarchMoveLibrary::Initialize(FSubsystemCollectionBase&) {}
const FLarchMoveRow& ULarchMoveLibrary::Get(const UObject*, FName Name)
{
	static FLarchMoveRow Triangle, Line, Point;
	Triangle.MinRange = 600; Triangle.MaxRange = 1500; Line.MinRange = 300; Line.MaxRange = 1800; Point.MaxRange = 3500;
	return Name.S == "Triangle" ? Triangle : Name.S == "Line" ? Line : Point;
}
