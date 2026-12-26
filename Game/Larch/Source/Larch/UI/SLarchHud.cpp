#include "UI/SLarchHud.h"
#include "Abilities/LarchAbilities.h"
#include "Abilities/LarchAbilitySystemComponent.h"
#include "Abilities/LarchAttributeSet.h"
#include "Character/LarchCharacter.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "Match/LarchGameState.h"
#include "Match/LarchPlayerController.h"
#include "Match/LarchPlayerState.h"
#include "Pieces/LarchPiece.h"
#include "Pieces/LarchPieceSet.h"
#include "Rendering/DrawElements.h"
#include "Settings/LarchUserSettings.h"
#include "Styling/CoreStyle.h"
#include "World/LarchAssets.h"

#define LOCTEXT_NAMESPACE "LarchHud"

namespace
{
	const FLinearColor Ink(0.012f, 0.011f, 0.014f, 0.72f);
	const FLinearColor Paper(0.93f, 0.88f, 0.78f, 1.f);

	/** Draws simple solid shapes in the HUD's own 1080-line space. */
	class FPen
	{
	public:
		FPen(const FGeometry& InGeometry, FSlateWindowElementList& InElements, int32 InLayer)
			: Geometry(InGeometry), Elements(InElements), Layer(InLayer)
			, Scale(static_cast<float>(InGeometry.GetLocalSize().Y) / 1080.f)
			, Width(static_cast<float>(InGeometry.GetLocalSize().X) / FMath::Max(Scale, 0.01f))
			, White(FSlateApplication::Get().GetRenderer()->GetResourceHandle(*FCoreStyle::Get().GetBrush("WhiteBrush")))
		{
		}

		/** A convex shape. */
		void Fill(const TArray<FVector2f>& Points, const FLinearColor& Colour) const
		{
			if (Points.Num() < 3 || Colour.A <= 0.f)
			{
				return;
			}
			TArray<FSlateVertex> Vertices;
			TArray<SlateIndex> Indices;
			const FColor Packed = Colour.ToFColor(true);
			for (const FVector2f& Point : Points)
			{
				Vertices.Add(FSlateVertex::Make<ESlateVertexRounding::Disabled>(Geometry.ToPaintGeometry().GetAccumulatedRenderTransform(), Point * Scale, FVector2f::ZeroVector, Packed));
			}
			for (int32 Index = 1; Index + 1 < Points.Num(); ++Index)
			{
				Indices.Add(0);
				Indices.Add(static_cast<SlateIndex>(Index));
				Indices.Add(static_cast<SlateIndex>(Index + 1));
			}
			FSlateDrawElement::MakeCustomVerts(Elements, Layer, White, Vertices, Indices, nullptr, 0, 0);
		}

		void Stroke(TArray<FVector2f> Points, const FLinearColor& Colour, float Thickness, bool bClosed) const
		{
			if (bClosed && Points.Num() > 0)
			{
				Points.Add(FVector2f(Points[0]));
			}
			for (FVector2f& Point : Points)
			{
				Point *= Scale;
			}
			FSlateDrawElement::MakeLines(Elements, Layer + 1, Geometry.ToPaintGeometry(), Points, ESlateDrawEffect::None, Colour, true, Thickness * Scale);
		}

		/** A bar with slanted ends. Mirror leans it the other way. */
		static TArray<FVector2f> Slanted(float X, float Y, float W, float H, float Lean)
		{
			return { FVector2f(X + Lean, Y), FVector2f(X + W + Lean, Y), FVector2f(X + W, Y + H), FVector2f(X, Y + H) };
		}

		static TArray<FVector2f> Polygon(const FVector2f& Centre, float Radius, int32 Corners, float FirstAngle)
		{
			TArray<FVector2f> Points;
			for (int32 Index = 0; Index < Corners; ++Index)
			{
				const float Angle = FMath::DegreesToRadians(FirstAngle + 360.f * Index / Corners);
				Points.Add(Centre + FVector2f(FMath::Cos(Angle), FMath::Sin(Angle)) * Radius);
			}
			return Points;
		}

		void Arc(const FVector2f& Centre, float Radius, float From, float To, const FLinearColor& Colour, float Thickness) const
		{
			TArray<FVector2f> Points;
			const int32 Steps = FMath::Max(FMath::CeilToInt32(FMath::Abs(To - From) / 9.f), 1);
			for (int32 Index = 0; Index <= Steps; ++Index)
			{
				const float Angle = FMath::DegreesToRadians(FMath::Lerp(From, To, static_cast<float>(Index) / Steps));
				Points.Add(Centre + FVector2f(FMath::Cos(Angle), FMath::Sin(Angle)) * Radius);
			}
			Stroke(Points, Colour, Thickness, false);
		}

		/** Align: 0 left, 0.5 centre, 1 right of X. */
		void Text(const FString& Words, float X, float Y, int32 Size, const FLinearColor& Colour, float Align, const TCHAR* Weight = TEXT("Bold"), int32 Spacing = 40) const
		{
			FSlateFontInfo Font = FCoreStyle::GetDefaultFontStyle(FName(Weight), FMath::Max(FMath::RoundToInt32(Size * Scale * 0.75f), 6));
			Font.LetterSpacing = Spacing;
			const FVector2f Measured(FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(Words, Font));
			const FVector2f Place(X * Scale - Measured.X * Align, Y * Scale);
			FSlateDrawElement::MakeText(Elements, Layer + 1, Geometry.ToPaintGeometry(Measured, FSlateLayoutTransform(Place + FVector2f(1.5f, 1.5f) * Scale)), Words, Font, ESlateDrawEffect::None, FLinearColor(0.f, 0.f, 0.f, 0.6f * Colour.A));
			FSlateDrawElement::MakeText(Elements, Layer + 2, Geometry.ToPaintGeometry(Measured, FSlateLayoutTransform(Place)), Words, Font, ESlateDrawEffect::None, Colour);
		}

		/** Several lines, broken between words. */
		void Wrapped(const FString& Words, float X, float Y, float MostWidth, int32 Size, const FLinearColor& Colour) const
		{
			const FSlateFontInfo Font = FCoreStyle::GetDefaultFontStyle(TEXT("Regular"), FMath::Max(FMath::RoundToInt32(Size * Scale * 0.75f), 6));
			TArray<FString> Pieces;
			Words.ParseIntoArray(Pieces, TEXT(" "));
			FString Line;
			for (const FString& Word : Pieces)
			{
				const FString Longer = Line.IsEmpty() ? Word : Line + TEXT(" ") + Word;
				if (!Line.IsEmpty() && FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(Longer, Font).X > MostWidth * Scale)
				{
					Text(Line, X, Y, Size, Colour, 0.f, TEXT("Regular"), 0);
					Y += Size * 1.45f;
					Line = Word;
				}
				else
				{
					Line = Longer;
				}
			}
			Text(Line, X, Y, Size, Colour, 0.f, TEXT("Regular"), 0);
		}

		const FGeometry& Geometry;
		FSlateWindowElementList& Elements;
		int32 Layer;
		float Scale;
		/** Of the screen, in the 1080-line space. */
		float Width;

	private:
		FSlateResourceHandle White;
	};

	/** One of the three pieces as a small sign. The shape says the state, for eyes that do not see the colour. */
	void DrawPiece(const FPen& Pen, const ALarchPiece* Piece, const FVector2f& Centre, const FLinearColor& Colour)
	{
		const FLinearColor Faint(Colour.R, Colour.G, Colour.B, 0.35f);
		if (!Piece)
		{
			return;
		}
		switch (Piece->GetState())
		{
		case ELarchPieceState::Held: // a full hexagon: guard and ammunition
			Pen.Fill(FPen::Polygon(Centre, 11.f, 6, 0.f), Colour);
			break;
		case ELarchPieceState::Flying: // hollow, on its way
			Pen.Stroke(FPen::Polygon(Centre, 11.f, 6, 0.f), Colour, 2.5f, true);
			break;
		case ELarchPieceState::Lodged: // a triangle standing on the ground
			Pen.Fill(FPen::Polygon(Centre + FVector2f(0.f, -1.f), 10.f, 3, -90.f), Colour);
			Pen.Stroke({ Centre + FVector2f(-12.f, 9.f), Centre + FVector2f(12.f, 9.f) }, Colour, 2.5f, false);
			break;
		case ELarchPieceState::Returning: // two chevrons home
			Pen.Stroke({ Centre + FVector2f(-8.f, -4.f), Centre + FVector2f(0.f, 4.f), Centre + FVector2f(8.f, -4.f) }, Colour, 2.5f, false);
			Pen.Stroke({ Centre + FVector2f(-8.f, 3.f), Centre + FVector2f(0.f, 11.f), Centre + FVector2f(8.f, 3.f) }, Colour, 2.5f, false);
			break;
		case ELarchPieceState::Reforming: // a ring that closes
		{
			const float Done = FMath::Clamp(Piece->GetStateSeconds() / FMath::Max(Piece->GetStateDuration(), 0.1f), 0.f, 1.f);
			Pen.Arc(Centre, 9.f, -90.f, 270.f, Faint, 2.f);
			Pen.Arc(Centre, 9.f, -90.f, -90.f + 360.f * Done, Colour, 3.f);
			break;
		}
		}
	}

	ALarchCharacter* FindFighter(const UWorld* World, uint8 Side)
	{
		for (TActorIterator<ALarchCharacter> It(World); It; ++It)
		{
			if (It->GetSide() == Side && It->GetAbilitySystemComponent())
			{
				return *It;
			}
		}
		return nullptr;
	}

	float HealthOf(const ALarchCharacter* Fighter)
	{
		const UAbilitySystemComponent* ASC = Fighter ? Fighter->GetAbilitySystemComponent() : nullptr;
		return ASC ? FMath::Clamp(ASC->GetNumericAttribute(ULarchAttributeSet::GetHealthAttribute()) / FMath::Max(ASC->GetNumericAttribute(ULarchAttributeSet::GetMaxHealthAttribute()), 1.f), 0.f, 1.f) : 0.f;
	}
}

void SLarchHud::Construct(const FArguments& InArgs)
{
	Owner = InArgs._Owner;
	SetVisibility(EVisibility::HitTestInvisible);
	SetCanTick(true);
}

void SLarchHud::Tick(const FGeometry& Geometry, const double CurrentTime, const float DeltaTime)
{
	const UWorld* World = Owner.IsValid() ? Owner->GetWorld() : nullptr;
	if (!World)
	{
		return;
	}
	if (const ALarchGameState* State = World->GetGameState<ALarchGameState>())
	{
		Clock = State->Phase == ELarchPhase::Fighting ? FMath::CeilToInt32(State->GetSecondsLeft()) : State->Phase == ELarchPhase::Countdown ? 99 : Clock;
	}
	const ALarchCharacter* Mine = Cast<ALarchCharacter>(Owner->GetPawn());
	for (uint8 Side = 0; Side < 2; ++Side)
	{
		const ALarchCharacter* Fighter = FindFighter(World, Side);
		const float Now = HealthOf(Fighter);
		if (Fighter == Mine && Mine && Now < LastHealth[Side] - 0.001f)
		{
			HurtFlash = FMath::Min(HurtFlash + (LastHealth[Side] - Now) * 5.f + 0.15f, 1.f);
		}
		LastHealth[Side] = Now;
		TrailingHealth[Side] = Now > TrailingHealth[Side] ? Now : FMath::FInterpConstantTo(TrailingHealth[Side], Now, DeltaTime, 0.35f);
	}
	HurtFlash = FMath::Max(HurtFlash - DeltaTime * 2.2f, 0.f);
	Invalidate(EInvalidateWidgetReason::Paint);
}

int32 SLarchHud::OnPaint(const FPaintArgs& Args, const FGeometry& Geometry, const FSlateRect& CullingRect, FSlateWindowElementList& Elements, int32 Layer, const FWidgetStyle& Style, bool bParentEnabled) const
{
	const ALarchPlayerController* Player = Owner.Get();
	const UWorld* World = Player ? Player->GetWorld() : nullptr;
	const ALarchGameState* State = World ? World->GetGameState<ALarchGameState>() : nullptr;
	if (!State || Geometry.GetLocalSize().Y < 10.0)
	{
		return Layer;
	}
	const FPen Back(Geometry, Elements, Layer);
	const FPen Pen(Geometry, Elements, Layer + 3);
	const FPen Front(Geometry, Elements, Layer + 6);
	const float Middle = Pen.Width * 0.5f;
	const ALarchCharacter* Mine = Cast<ALarchCharacter>(Player->GetPawn());
	const float Now = World->GetTimeSeconds();

	// --- Health, rounds and pieces of both sides ---------------------------------------------------------
	constexpr float BarWidth = 520.f, BarHeight = 22.f, Top = 44.f, Gap = 74.f;
	for (uint8 Side = 0; Side < 2; ++Side)
	{
		const float Sign = Side == 0 ? -1.f : 1.f;
		const FLinearColor Glow = LarchSides::Glow(Side);
		const FLinearColor Deep = LarchSides::Colour(Side);
		const ALarchCharacter* Fighter = FindFighter(World, Side);
		const float Health = HealthOf(Fighter);
		const float Lean = -Sign * 14.f;
		auto Bar = [&](float From, float To)
		{
			// Both bars empty towards the middle of the screen.
			const float A = Middle + Sign * (Gap + BarWidth * (1.f - To));
			const float B = Middle + Sign * (Gap + BarWidth * (1.f - From));
			return FPen::Slanted(FMath::Min(A, B), Top, FMath::Abs(B - A), BarHeight, Lean);
		};
		Back.Fill(FPen::Slanted(Middle + (Side == 0 ? -Gap - BarWidth - 4.f : Gap - 4.f), Top - 4.f, BarWidth + 8.f, BarHeight + 8.f, Lean), Ink);
		if (TrailingHealth[Side] > Health + 0.002f)
		{
			Pen.Fill(Bar(Health, TrailingHealth[Side]), Paper * FLinearColor(1.f, 1.f, 1.f, 0.85f));
		}
		if (Health > 0.f)
		{
			const bool bLow = Health < 0.25f;
			Pen.Fill(Bar(0.f, Health), bLow ? FMath::Lerp(Deep, Glow, 0.5f + 0.5f * FMath::Sin(Now * 9.f)) : FMath::Lerp(Deep, Glow, 0.45f));
			Pen.Fill(FPen::Slanted(FMath::Min(Bar(0.f, Health)[3].X, Bar(0.f, Health)[2].X) + Lean * 0.65f, Top + 2.f, BarWidth * Health, 4.f, Lean * 0.2f), FLinearColor(1.f, 1.f, 1.f, 0.22f));
		}

		const ALarchPlayerState* Duellist = State->GetDuellist(Side);
		const float Outer = Middle + Sign * (Gap + BarWidth);
		if (Duellist)
		{
			const bool bMine = Mine && Duellist == Mine->GetPlayerState();
			const FString Name = bMine ? LOCTEXT("You", "You").ToString() : Duellist->GetPlayerName().Left(22);
			const TCHAR* Element = Duellist->GetElement() == ELarchElement::Burr ? TEXT("Burr") : TEXT("Coal");
			Front.Text(Name, Outer, Top - 34.f, 21, Paper, Side == 0 ? 0.f : 1.f);
			Front.Text(Element, Middle + Sign * (Gap + 6.f), Top - 31.f, 17, Glow, Side == 0 ? 1.f : 0.f, TEXT("Regular"), 80);
		}
		// Three pieces next to the outer end of the bar, rounds won next to the inner end.
		if (const ULarchPieceSet* Set = Fighter ? Fighter->GetPieces() : nullptr)
		{
			int32 Index = 0;
			for (const ALarchPiece* Piece : Set->GetAll())
			{
				const FVector2f Centre(Outer - Sign * (16.f + 36.f * Index), Top + 50.f);
				Back.Fill(FPen::Polygon(Centre, 17.f, 6, 0.f), Ink);
				DrawPiece(Pen, Piece, Centre, Glow);
				++Index;
			}
		}
		if (!State->bTraining)
		{
			for (int32 Index = 0; Index < ALarchGameState::RoundsToWin; ++Index)
			{
				const FVector2f Centre(Middle + Sign * (Gap + 14.f + 26.f * Index), Top + 44.f);
				const bool bWon = Duellist && Index < Duellist->GetRoundsWon();
				Back.Fill(FPen::Polygon(Centre, 10.f, 4, 0.f), Ink);
				if (bWon) { Pen.Fill(FPen::Polygon(Centre, 7.5f, 4, 0.f), Glow); }
				else { Pen.Stroke(FPen::Polygon(Centre, 6.5f, 4, 0.f), Paper * FLinearColor(1.f, 1.f, 1.f, 0.4f), 1.5f, true); }
			}
		}
	}

	// --- Clock -------------------------------------------------------------------------------------------
	Back.Fill(FPen::Polygon(FVector2f(Middle, Top + 11.f), 48.f, 6, 0.f), Ink);
	if (State->bTraining)
	{
		Front.Text(LOCTEXT("Training", "TRAINING").ToString(), Middle, Top + 1.f, 15, Paper, 0.5f);
	}
	else
	{
		Front.Text(FString::FromInt(Clock), Middle, Top - 14.f, 40, Clock <= 10 ? FLinearColor(1.f, 0.35f, 0.2f) : Paper, 0.5f, TEXT("Bold"), 0);
	}

	// --- What the player has: dash charges, the triangle's charge, what the shape button would do -------------
	if (Mine && !Mine->IsKnockedOut() && (State->Phase == ELarchPhase::Fighting || State->Phase == ELarchPhase::Countdown || State->Phase == ELarchPhase::WaitingForPlayers))
	{
		const uint8 Side = Mine->GetSide();
		const FLinearColor Glow = LarchSides::Glow(Side);
		if (const UAbilitySystemComponent* ASC = Mine->GetAbilitySystemComponent())
		{
			const float Charges = ASC->GetNumericAttribute(ULarchAttributeSet::GetDashChargesAttribute());
			for (int32 Index = 0; Index < 2; ++Index)
			{
				const float Full = FMath::Clamp(Charges - Index, 0.f, 1.f);
				const float X = Middle - 150.f + 58.f * Index;
				Back.Fill(FPen::Slanted(X - 3.f, 985.f, 50.f, 16.f, 10.f), Ink);
				Pen.Fill(FPen::Slanted(X, 988.f, 44.f * Full, 10.f, 10.f), Full >= 1.f ? Glow : Paper * FLinearColor(1.f, 1.f, 1.f, 0.5f));
			}
			const float Charge = FMath::Clamp(ASC->GetNumericAttribute(ULarchAttributeSet::GetChargeAttribute()) / 100.f, 0.f, 1.f);
			const FVector2f A(Middle + 62.f, 1010.f), B(Middle + 122.f, 1010.f), C(Middle + 92.f, 958.f);
			Back.Fill({ A + FVector2f(-8.f, 5.f), B + FVector2f(8.f, 5.f), C + FVector2f(0.f, -9.f) }, Ink);
			if (Charge > 0.f)
			{
				Pen.Fill({ A, B, FMath::Lerp(B, C, Charge), FMath::Lerp(A, C, Charge) }, Charge >= 1.f ? FMath::Lerp(Glow, Paper, 0.5f + 0.5f * FMath::Sin(Now * 7.f)) : Glow * FLinearColor(0.7f, 0.7f, 0.7f, 1.f));
			}
			Pen.Stroke({ A, B, C }, Paper * FLinearColor(1.f, 1.f, 1.f, 0.7f), 1.5f, true);
		}

		ELarchZoneKind Kind;
		TArray<ALarchPiece*> Used;
		if (State->Phase == ELarchPhase::Fighting && ULarchAbility_Shape::Choose(Mine, Player->GetControlRotation().Vector(), Kind, Used))
		{
			const FText Name = Kind == ELarchZoneKind::Triangle ? LOCTEXT("Triangle", "R   Triangle") : Kind == ELarchZoneKind::Strip ? LOCTEXT("Line", "R   Line") : LOCTEXT("Point", "R   Point");
			Front.Text(Name.ToString(), Middle, 918.f, 20, Kind == ELarchZoneKind::Triangle ? Glow : Paper * FLinearColor(1.f, 1.f, 1.f, 0.85f), 0.5f);
		}

		// Crosshair: a point, and three ticks that say how many pieces are in hand.
		const FVector2f Aim(Middle, 540.f);
		Pen.Fill(FPen::Polygon(Aim, 2.6f, 8, 0.f), FLinearColor(1.f, 1.f, 1.f, 0.95f));
		const int32 Held = Mine->GetPieces() ? Mine->GetPieces()->NumHeld() : 0;
		for (int32 Index = 0; Index < 3; ++Index)
		{
			Pen.Arc(Aim, 15.f, -115.f + 120.f * Index, -65.f + 120.f * Index, Index < Held ? Glow : FLinearColor(1.f, 1.f, 1.f, 0.25f), 2.4f);
		}

		// Pieces that lie outside the picture: an arrow near the edge points to them.
		for (TActorIterator<ALarchPiece> It(World); It; ++It)
		{
			if (!It->IsLodged() && It->GetState() != ELarchPieceState::Returning)
			{
				continue;
			}
			const FVector Local = FRotator(0.f, Player->GetControlRotation().Yaw, 0.f).UnrotateVector(It->GetActorLocation() - Mine->GetActorLocation());
			const float Angle = FMath::RadiansToDegrees(FMath::Atan2(Local.Y, Local.X));
			if (FMath::Abs(Angle) > 48.f)
			{
				const float Turn = FMath::DegreesToRadians(Angle - 90.f);
				const FVector2f Way(FMath::Cos(Turn), FMath::Sin(Turn));
				const FVector2f Across(-Way.Y, Way.X);
				const FVector2f Tip = Aim + FVector2f(Way.X * 330.f, Way.Y * 300.f);
				const FLinearColor Colour = LarchSides::Glow(It->GetSide()) * FLinearColor(1.f, 1.f, 1.f, It->GetSide() == Side ? 0.75f : 1.f);
				Pen.Fill({ Tip + Way * 15.f, Tip + Across * 9.f, Tip - Across * 9.f }, Colour);
				if (It->GetSide() != 0) { Pen.Stroke({ Tip - Way * 6.f + Across * 9.f, Tip - Way * 6.f - Across * 9.f }, Colour, 2.5f, false); }
			}
		}
	}

	// --- The guided training -------------------------------------------------------------------------------------
	const FLarchLesson* Lesson = Player->GetLesson();
	if (Lesson && Mine)
	{
		const float X = 60.f, Y = 330.f;
		const FLinearColor Glow = LarchSides::Glow(Mine->GetSide());
		const FLinearColor Edge = FMath::Lerp(Glow, FLinearColor::White, Lesson->GetCheer());
		Back.Fill(FPen::Slanted(X, Y, 560.f, 196.f, 0.f), Ink * FLinearColor(1.f, 1.f, 1.f, 1.1f));
		Pen.Fill(FPen::Slanted(X, Y, 5.f + 8.f * Lesson->GetCheer(), 196.f, 0.f), Edge);
		for (int32 Index = 0; Index < FLarchLesson::NumSteps(); ++Index)
		{
			const FVector2f Centre(X + 32.f + 24.f * Index, Y + 24.f);
			if (Index < Lesson->GetStep()) { Pen.Fill(FPen::Polygon(Centre, 7.f, 4, 0.f), Glow); }
			else { Pen.Stroke(FPen::Polygon(Centre, 7.f, 4, 0.f), Index == Lesson->GetStep() ? Edge : Paper * FLinearColor(1.f, 1.f, 1.f, 0.35f), 1.8f, true); }
		}
		Front.Text(Lesson->GetKey().ToString(), X + 26.f, Y + 44.f, 32, Edge, 0.f, TEXT("Bold"), 60);
		FString Goal = Lesson->GetGoal().ToString();
		if (Lesson->GetNeeded() > 1)
		{
			Goal += FString::Printf(TEXT("  %d / %d"), Lesson->GetDone(), Lesson->GetNeeded());
		}
		Front.Text(Goal, X + 26.f, Y + 92.f, 20, Paper, 0.f, TEXT("Bold"), 10);
		Front.Wrapped(Lesson->GetWhy().ToString(), X + 26.f, Y + 122.f, 510.f, 16, Paper * FLinearColor(1.f, 1.f, 1.f, 0.75f));
		if (!Lesson->IsOver())
		{
			Front.Text(LOCTEXT("Skip", "Tab: next goal").ToString(), X + 540.f, Y + 14.f, 14, Paper * FLinearColor(1.f, 1.f, 1.f, 0.55f), 1.f, TEXT("Regular"), 0);
		}
	}

	// --- The keys, until the player does not need them any more --------------------------------------------------
	const ULarchUserSettings* Settings = ULarchUserSettings::Get();
	if (!Lesson && Mine && Settings && Settings->bShowKeys && (State->Phase == ELarchPhase::Countdown || State->Phase == ELarchPhase::Fighting))
	{
		static const TPair<const TCHAR*, FText> Keys[] = {
			{ TEXT("LMB"), LOCTEXT("KeyFlick", "Flick") }, { TEXT("RMB"), LOCTEXT("KeyThrow", "Throw") }, { TEXT("Q"), LOCTEXT("KeyCall", "Call back") },
			{ TEXT("E"), LOCTEXT("KeyGo", "Go to piece") }, { TEXT("R"), LOCTEXT("KeyShape", "Point, line, triangle") }, { TEXT("F"), LOCTEXT("KeyGuard", "Guard") },
			{ TEXT("Shift"), LOCTEXT("KeyDash", "Dash") }, { TEXT("H"), LOCTEXT("KeyHide", "Hide this") } };
		float Y = 1040.f - 27.f * UE_ARRAY_COUNT(Keys);
		for (const TPair<const TCHAR*, FText>& Key : Keys)
		{
			Back.Fill(FPen::Slanted(38.f, Y + 1.f, 58.f, 23.f, 0.f), Ink);
			Front.Text(Key.Key, 67.f, Y + 2.f, 15, LarchSides::Glow(Mine->GetSide()), 0.5f, TEXT("Bold"), 0);
			Front.Text(Key.Value.ToString(), 106.f, Y + 2.f, 15, Paper * FLinearColor(1.f, 1.f, 1.f, 0.85f), 0.f, TEXT("Regular"), 10);
			Y += 27.f;
		}
	}

	// --- Edges of the picture when hurt or nearly down ---------------------------------------------------------
	const float Low = Mine && !Mine->IsKnockedOut() ? FMath::Clamp(1.f - LastHealth[Mine->GetSide() == 0 ? 0 : 1] / 0.25f, 0.f, 1.f) * (0.25f + 0.1f * FMath::Sin(Now * 4.f)) : 0.f;
	const float Red = FMath::Clamp(HurtFlash * ULarchUserSettings::GetFlashScale() * 0.5f + Low, 0.f, 0.7f);
	if (Red > 0.01f)
	{
		for (int32 Ring = 0; Ring < 6; ++Ring)
		{
			const float Inset = Ring * 14.f;
			const FLinearColor Colour(0.45f, 0.02f, 0.01f, Red * (1.f - Ring / 6.f) * 0.5f);
			Back.Fill(FPen::Slanted(0.f, Inset, Back.Width, 14.f, 0.f), Colour);
			Back.Fill(FPen::Slanted(0.f, 1066.f - Inset, Back.Width, 14.f, 0.f), Colour);
			Back.Fill(FPen::Slanted(Inset, 0.f, 14.f, 1080.f, 0.f), Colour);
			Back.Fill(FPen::Slanted(Back.Width - 14.f - Inset, 0.f, 14.f, 1080.f, 0.f), Colour);
		}
	}

	// --- Words in the middle -----------------------------------------------------------------------------------
	FString Big;
	FString Small;
	FLinearColor Colour = Paper;
	if (State->Phase == ELarchPhase::WaitingForPlayers)
	{
		Small = LOCTEXT("Waiting", "Waiting for a second fighter").ToString();
	}
	else if (State->Phase == ELarchPhase::Countdown)
	{
		const float Left = State->GetSecondsLeft();
		Small = FText::Format(LOCTEXT("Round", "Round {0}"), FText::AsNumber(State->Round)).ToString();
		Big = FString::FromInt(FMath::Clamp(FMath::CeilToInt32(Left), 1, 3));
	}
	else if (State->Phase == ELarchPhase::Fighting && !State->bTraining && State->GetSecondsLeft() > 98.1f)
	{
		Big = LOCTEXT("Go", "BEGIN").ToString();
	}
	else if (State->Phase == ELarchPhase::RoundOver || State->Phase == ELarchPhase::MatchOver)
	{
		const bool bMatch = State->Phase == ELarchPhase::MatchOver;
		if (State->LastWinner == ALarchGameState::NoSide)
		{
			Big = LOCTEXT("Draw", "DRAW").ToString();
		}
		else
		{
			const bool bMineWon = Mine && Mine->GetSide() == State->LastWinner;
			Big = (bMatch ? (bMineWon ? LOCTEXT("Victory", "VICTORY") : LOCTEXT("Defeat", "DEFEAT")) : (bMineWon ? LOCTEXT("RoundWon", "ROUND WON") : LOCTEXT("RoundLost", "ROUND LOST"))).ToString();
			Colour = LarchSides::Glow(State->LastWinner);
		}
	}
	if (!Big.IsEmpty())
	{
		Back.Fill(FPen::Slanted(Middle - 420.f, 352.f, 840.f, 118.f, 30.f), Ink * FLinearColor(1.f, 1.f, 1.f, 0.75f));
		Front.Text(Big, Middle + 15.f, 352.f, 88, Colour, 0.5f, TEXT("Bold"), 160);
	}
	if (!Small.IsEmpty())
	{
		Front.Text(Small, Middle, 312.f, 28, Paper, 0.5f, TEXT("Regular"), 120);
	}

	if (const APlayerState* Me = Player->GetPlayerState<APlayerState>(); Me && World->GetNetMode() == NM_Client)
	{
		Front.Text(FString::Printf(TEXT("%.0f ms"), Me->GetPingInMilliseconds()), Pen.Width - 24.f, 1046.f, 15, Paper * FLinearColor(1.f, 1.f, 1.f, 0.6f), 1.f, TEXT("Regular"), 0);
	}
	return Layer + 9;
}

#undef LOCTEXT_NAMESPACE
