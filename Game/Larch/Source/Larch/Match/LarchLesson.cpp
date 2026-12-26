#include "Match/LarchLesson.h"
#include "AbilitySystemComponent.h"
#include "Abilities/LarchAttributeSet.h"
#include "Character/LarchCharacter.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Larch.h"
#include "Pieces/LarchPiece.h"
#include "Pieces/LarchPieceSet.h"

#define LOCTEXT_NAMESPACE "LarchLesson"

namespace
{
	enum EStep : int32 { Walk, Flick, Throw, Call, Go, Point, Line, Triangle, Dash, Guard, Count_ };

	struct FStep
	{
		FText Key;
		FText Goal;
		FText Why;
		int32 Needed;
	};

	const FStep& Get(int32 Step)
	{
		static const FStep Steps[] = {
			{ LOCTEXT("K0", "W A S D"), LOCTEXT("G0", "Walk about. The mouse turns your view."), LOCTEXT("W0", "The three pieces round you are your guard and your ammunition."), 1 },
			{ LOCTEXT("K1", "LEFT MOUSE"), LOCTEXT("G1", "Flick: hit the dummy three times."), LOCTEXT("W1", "Fast and weak. It costs nothing, but needs a piece in hand."), 3 },
			{ LOCTEXT("K2", "RIGHT MOUSE"), LOCTEXT("G2", "Throw a piece at the dummy's feet."), LOCTEXT("W2", "It hits hard and stays there. Now you have one piece less to hide behind."), 1 },
			{ LOCTEXT("K3", "Q"), LOCTEXT("G3", "Throw one past the dummy, then call it back through him."), LOCTEXT("W3", "A piece flies home in a straight line. Whoever stands on it is hit from behind. Hold Q for all pieces."), 1 },
			{ LOCTEXT("K4", "E"), LOCTEXT("G4", "Throw a piece, then go to it."), LOCTEXT("W4", "You fly to the piece and pick it up. Good for getting close, or away."), 1 },
			{ LOCTEXT("K5", "R"), LOCTEXT("G5", "One piece on the ground: strike the point."), LOCTEXT("W5", "The circle round the piece bursts. The dashed marks show where, a moment before."), 1 },
			{ LOCTEXT("K6", "R"), LOCTEXT("G6", "Two pieces, some steps apart: draw the line."), LOCTEXT("W6", "It stands for a few seconds and hurts whoever crosses it."), 1 },
			{ LOCTEXT("K7", "R"), LOCTEXT("G7", "Three pieces round the dummy: close the triangle."), LOCTEXT("W7", "Six metres or more between them. Too close? Hold Q and start over. In a duel the small triangle at the bottom must fill up first."), 1 },
			{ LOCTEXT("K8", "SHIFT"), LOCTEXT("G8", "Dash twice."), LOCTEXT("W8", "Nothing hits you while you dash. You have two; they come back by themselves."), 2 },
			{ LOCTEXT("K9", "CTRL or F"), LOCTEXT("G9", "Hold your guard for a second."), LOCTEXT("W9", "It holds as long as a piece is in your hand. Three thrown pieces mean no guard at all."), 1 } };
		static_assert(UE_ARRAY_COUNT(Steps) == Count_, "One line for every step");
		return Steps[FMath::Clamp(Step, 0, Count_ - 1)];
	}
}

int32 FLarchLesson::NumSteps() { return Count_; }
FText FLarchLesson::GetKey() const { return IsOver() ? FText::GetEmpty() : Get(Step).Key; }
FText FLarchLesson::GetGoal() const { return IsOver() ? LOCTEXT("Over", "That is all of it. Practise as long as you like.") : Get(Step).Goal; }
FText FLarchLesson::GetWhy() const { return IsOver() ? LOCTEXT("OverWhy", "Esc leads back to the menu. Start with the easy bot.") : Get(Step).Why; }
int32 FLarchLesson::GetNeeded() const { return IsOver() ? 0 : Get(Step).Needed; }

void FLarchLesson::Bind(ALarchCharacter* NewMine, ALarchCharacter* NewDummy)
{
	if (Mine != NewMine && NewMine)
	{
		Mine = NewMine;
		LastPlace = NewMine->GetActorLocation();
		NewMine->OnAct.AddSP(this, &FLarchLesson::OnMyAct);
	}
	if (Dummy != NewDummy && NewDummy)
	{
		Dummy = NewDummy;
		NewDummy->OnImpactSeen.AddSP(this, &FLarchLesson::OnDummyHit);
	}
}

void FLarchLesson::Tick(APlayerController& Player, float DeltaSeconds)
{
	ALarchCharacter* Fighter = Cast<ALarchCharacter>(Player.GetPawn());
	ALarchCharacter* Other = nullptr;
	for (TActorIterator<ALarchCharacter> It(Player.GetWorld()); It; ++It)
	{
		Other = *It != Fighter ? *It : Other;
	}
	Bind(Fighter, Other);
	Cheer = FMath::Max(Cheer - DeltaSeconds * 0.9f, 0.f);
	if (!Fighter || IsOver())
	{
		return;
	}
	const FVector Place = Fighter->GetActorLocation();
	Walked += FMath::Min(FVector::Dist2D(Place, LastPlace), 50.0);
	LastPlace = Place;

	switch (Step)
	{
	case Walk:
		if (Walked > 700.0) { Count(Walk); }
		break;
	case Throw:
		if (Fighter->GetPieces()->GetLodged().Num() > 0) { Count(Throw); }
		break;
	case Triangle:
		// Nobody should have to wait for the charge while learning. Training runs on the player's own PC.
		if (UAbilitySystemComponent* ASC = Fighter->HasAuthority() ? Fighter->GetAbilitySystemComponent() : nullptr)
		{
			ASC->SetNumericAttributeBase(ULarchAttributeSet::GetChargeAttribute(), 100.f);
		}
		break;
	case Guard:
		Hold = Fighter->IsGuarding() ? Hold + DeltaSeconds : 0.f;
		if (Hold > 1.f) { Count(Guard); }
		break;
	default:
		break;
	}
}

void FLarchLesson::OnMyAct(ELarchAct Act)
{
	switch (Act)
	{
	case ELarchAct::Go: Count(Go); break;
	case ELarchAct::Point: Count(Point); break;
	case ELarchAct::Line: Count(Line); break;
	case ELarchAct::Triangle: Count(Triangle); break;
	case ELarchAct::Dash: Count(Dash); break;
	default: break;
	}
}

void FLarchLesson::OnDummyHit(ELarchImpact Impact)
{
	if (Impact == ELarchImpact::Light)
	{
		Count(Flick);
	}
	// A hit while a piece of mine is on its way home is a hit by that piece.
	const ULarchPieceSet* Pieces = Mine.IsValid() ? Mine->GetPieces() : nullptr;
	for (const ALarchPiece* Piece : Pieces ? Pieces->GetAll() : TArray<TObjectPtr<ALarchPiece>>())
	{
		if (Piece && Piece->GetState() == ELarchPieceState::Returning)
		{
			Count(Call);
			break;
		}
	}
}

void FLarchLesson::Count(int32 ForStep)
{
	if (ForStep == Step && ++Done >= Get(Step).Needed)
	{
		UE_LOG(LogLarch, Log, TEXT("Lesson: goal %d of %d reached."), Step + 1, NumSteps());
		Next();
	}
}

void FLarchLesson::Skip()
{
	if (!IsOver())
	{
		Next();
	}
}

void FLarchLesson::Next()
{
	++Step;
	Done = 0;
	Hold = 0.f;
	Cheer = 1.f;
}

#undef LOCTEXT_NAMESPACE
