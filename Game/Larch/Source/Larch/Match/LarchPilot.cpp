#include "Match/LarchPilot.h"

#if !UE_BUILD_SHIPPING

#include "Character/LarchCharacter.h"
#include "DynamicRHI.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "InputKeyEventArgs.h"
#include "Larch.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Pieces/LarchPiece.h"
#include "Pieces/LarchPieceSet.h"
#include "RenderTimer.h"

namespace
{
	void Send(APlayerController& Player, const FKey& Key, EInputEvent Event)
	{
		Player.InputKey(FInputKeyEventArgs(nullptr, FInputDeviceId::CreateFromInternalId(0), Key, Event, Event == IE_Pressed ? 1.f : 0.f, false, FPlatformTime::Cycles64()));
	}
}

void FLarchPilot::Tick(APlayerController& Player, bool bFighting, int32 LessonStep, float DeltaSeconds)
{
	Report(Player, DeltaSeconds);
	const ALarchCharacter* Mine = Cast<ALarchCharacter>(Player.GetPawn());
	const ALarchCharacter* Other = nullptr;
	for (TActorIterator<ALarchCharacter> It(Player.GetWorld()); It; ++It)
	{
		if (*It != Mine)
		{
			Other = *It;
		}
	}
	if (!bFighting || !Mine || !Other || Mine->IsKnockedOut())
	{
		Release(Player, true);
		return;
	}
	Release(Player, false);

	// Looks at the other one's chest, not perfectly.
	const double Now = Player.GetWorld()->GetTimeSeconds();
	const FVector Eye = Player.PlayerCameraManager ? Player.PlayerCameraManager->GetCameraLocation() : Mine->GetActorLocation();
	const bool bLearns = LessonStep >= 0 && LessonStep < 10;
	FRotator Wanted = ((bLearns ? Learn(Player, *Mine, *Other, LessonStep) : Other->GetActorLocation()) - Eye).Rotation();
	Wanted.Yaw += bLearns ? 0.f : 0.7f * FMath::Sin(Now * 1.7);
	Player.SetControlRotation(FMath::RInterpTo(Player.GetControlRotation(), FRotator(Wanted.Pitch, Wanted.Yaw, 0.f), DeltaSeconds, 7.f));

	if (!bLearns)
	{
		Walk(Player);
		Act(Player, *Mine, *Other);
	}
}

FVector FLarchPilot::Learn(APlayerController& Player, const ALarchCharacter& Mine, const ALarchCharacter& Dummy, int32 Step)
{
	const double Now = Player.GetWorld()->GetTimeSeconds();
	const FVector Chest = Dummy.GetActorLocation();
	const FVector Feet = Chest - FVector(0.0, 0.0, LarchNumbers::CapsuleHalfHeight);
	const FVector Way = (Chest - Mine.GetActorLocation()).GetSafeNormal2D();
	const FVector Side(-Way.Y, Way.X, 0.0);
	const double Distance = FVector::Dist2D(Chest, Mine.GetActorLocation());
	const TArray<ALarchPiece*> Lying = Mine.GetPieces()->GetLodged();
	const bool bReady = Now >= NextAct;
	auto Do = [&](const FKey& Key, float HoldSeconds, float Wait) { Press(Player, Key, HoldSeconds); NextAct = Now + Wait; };

	// Everything is done from about nine metres.
	if (Distance > 1000.0) { Press(Player, EKeys::W, 0.1f); return Chest; }
	if (Distance < 700.0) { Press(Player, EKeys::S, 0.1f); }

	switch (Step)
	{
	case 0: Press(Player, FMath::Fmod(Now, 2.0) < 1.0 ? EKeys::A : EKeys::D, 0.1f); return Chest;
	case 1: if (bReady) { Do(EKeys::LeftMouseButton, 0.05f, 0.6f); } return Chest;
	case 2: if (bReady) { Do(EKeys::RightMouseButton, 0.05f, 2.f); } return Chest;
	case 3:
	{
		// Beside the dummy to a place behind it, then sideways until the dummy stands on the way back.
		const FVector Goal = Feet + Way * 550.0 + Side * 130.0;
		for (const ALarchPiece* Piece : Lying)
		{
			const FVector Place = Piece->GetRestPlace();
			const bool bBehind = FVector::DotProduct(Place - Chest, Way) > 150.0;
			const double Off = FVector::DotProduct(FMath::ClosestPointOnSegment(Chest, Place, Mine.GetActorLocation()) - Chest, Side);
			if (!bBehind || FMath::Abs(Off) < 22.0)
			{
				if (bReady) { Do(EKeys::Q, 0.8f, 2.f); }
			}
			else
			{
				Press(Player, Off > 0.0 ? EKeys::A : EKeys::D, 0.05f);
			}
			return Chest;
		}
		if (bReady && Mine.GetPieces()->NumHeld() > 0) { Do(EKeys::RightMouseButton, 0.05f, 2.f); }
		return Goal;
	}
	case 4: if (bReady) { Do(Lying.Num() > 0 ? EKeys::E : EKeys::RightMouseButton, 0.05f, 2.f); } return Lying.Num() > 0 ? Lying[0]->GetRestPlace() : Chest;
	case 5: if (bReady) { Do(Lying.Num() == 1 ? EKeys::R : Lying.Num() > 1 ? EKeys::Q : EKeys::RightMouseButton, Lying.Num() > 1 ? 1.2f : 0.05f, 2.2f); } return Lying.Num() == 1 ? Lying[0]->GetRestPlace() : Chest;
	default: break;
	case 8: if (bReady) { Do(EKeys::LeftShift, 0.05f, 0.8f); } return Chest;
	case 9: Press(Player, EKeys::F, 1.6f); return Chest;
	}

	// The line and the triangle: pieces side by side, four and a half metres from the dummy; the third one behind it.
	const int32 Needed = Step == 6 ? 2 : 3;
	const FVector Corners[] = { Feet - Side * 420.0 - Way * 150.0, Feet + Side * 420.0 - Way * 150.0, Feet + Way * 480.0 + Side * 60.0 };
	const FVector Goal = Corners[Throws % Needed];
	if (Lying.Num() >= Needed)
	{
		if (bReady)
		{
			FString Where;
			for (const ALarchPiece* Piece : Lying) { Where += TEXT(" ") + (Piece->GetRestPlace() - Feet).ToCompactString(); }
			UE_LOG(LogLarch, Log, TEXT("Pilot: shape with pieces at%s from the dummy."), *Where);
			// When the shape did not come about the first time, take them all back and lay them out anew.
			Do(Throws > 0 ? EKeys::R : EKeys::Q, Throws > 0 ? 0.05f : 1.4f, 2.5f);
			Throws = 0;
		}
		return Feet;
	}
	const FVector Eye = Player.PlayerCameraManager->GetCameraLocation();
	const bool bLooksThere = FVector::DotProduct((Goal - Eye).GetSafeNormal(), Player.GetControlRotation().Vector()) > 0.9996;
	if (bReady && bLooksThere && Mine.GetPieces()->NumHeld() > 0)
	{
		Do(EKeys::RightMouseButton, 0.05f, 0.65f); // it is let go after 0.45 s, where the view points then
		++Throws;
		HoldLookUntil = Now + 0.55;
		HeldLook = Goal;
	}
	return Now < HoldLookUntil ? HeldLook : Goal;
}

void FLarchPilot::Walk(APlayerController& Player)
{
	const double Now = Player.GetWorld()->GetTimeSeconds();
	if (Now < NextWalk)
	{
		return;
	}
	const float Seconds = FMath::FRandRange(0.5f, 1.4f);
	NextWalk = Now + Seconds;
	const ALarchCharacter* Mine = Cast<ALarchCharacter>(Player.GetPawn());
	double Distance = 1000.0;
	for (TActorIterator<ALarchCharacter> It(Player.GetWorld()); It && Mine; ++It)
	{
		Distance = *It != Mine ? FVector::Dist2D(It->GetActorLocation(), Mine->GetActorLocation()) : Distance;
	}
	if (Distance > 1200.0) { Press(Player, EKeys::W, Seconds); }
	else if (Distance < 500.0) { Press(Player, EKeys::S, Seconds); }
	if (FMath::FRand() < 0.8f) { Press(Player, FMath::RandBool() ? EKeys::A : EKeys::D, Seconds); }
}

void FLarchPilot::Act(APlayerController& Player, const ALarchCharacter& Mine, const ALarchCharacter& Other)
{
	const double Now = Player.GetWorld()->GetTimeSeconds();
	if (Now < NextAct)
	{
		return;
	}
	NextAct = Now + FMath::FRandRange(0.35f, 0.9f);
	const ULarchPieceSet* Pieces = Mine.GetPieces();
	int32 Lying = 0;
	for (const ALarchPiece* Piece : Pieces ? Pieces->GetAll() : TArray<TObjectPtr<ALarchPiece>>())
	{
		Lying += Piece && Piece->IsLodged() ? 1 : 0;
	}
	const float Dice = FMath::FRand();
	if (Lying >= 2 && Dice < 0.35f) { Press(Player, EKeys::R, 0.1f); NextAct = Now + 1.2; }
	else if (Lying >= 1 && Dice < 0.5f) { Press(Player, EKeys::Q, Lying > 1 ? 0.9f : 0.1f); NextAct = Now + 1.0; }
	else if (Lying >= 1 && Dice < 0.56f) { Press(Player, EKeys::E, 0.1f); }
	else if (Dice < 0.62f) { Press(Player, EKeys::LeftShift, 0.1f); }
	else if (Dice < 0.67f) { Press(Player, EKeys::SpaceBar, 0.1f); }
	else if (Dice < 0.75f) { Press(Player, EKeys::F, 0.8f); NextAct = Now + 0.9; }
	else if (Dice < 0.90f) { Press(Player, EKeys::RightMouseButton, 0.1f); NextAct = Now + 0.9; }
	else { Press(Player, EKeys::LeftMouseButton, 0.1f); NextAct = Now + 0.4; }
}

void FLarchPilot::Press(APlayerController& Player, const FKey& Key, float HoldSeconds)
{
	const double Until = Player.GetWorld()->GetTimeSeconds() + HoldSeconds;
	if (FHeld* Already = Held.FindByPredicate([&Key](const FHeld& One) { return One.Key == Key; }))
	{
		Already->Until = Until;
		return;
	}
	Held.Add({ Key, Until });
	++Presses.FindOrAdd(Key.GetFName());
	Send(Player, Key, IE_Pressed);
}

void FLarchPilot::Release(APlayerController& Player, bool bAll)
{
	const double Now = Player.GetWorld()->GetTimeSeconds();
	for (int32 Index = Held.Num() - 1; Index >= 0; --Index)
	{
		if (bAll || Now >= Held[Index].Until)
		{
			Send(Player, Held[Index].Key, IE_Released);
			Held.RemoveAt(Index);
		}
	}
}

void FLarchPilot::Report(const APlayerController& Player, float DeltaSeconds)
{
	const double Now = Player.GetWorld()->GetRealTimeSeconds();
	FrameSeconds += DeltaSeconds;
	GpuSeconds += FPlatformTime::ToSeconds(RHIGetGPUFrameCycles());
	GameSeconds += FPlatformTime::ToSeconds(GGameThreadTime);
	DrawSeconds += FPlatformTime::ToSeconds(FMath::Max(GRenderThreadTime, GRHIThreadTime));
	WorstFrame = FMath::Max(WorstFrame, static_cast<double>(DeltaSeconds));
	++Frames;
	if (Now < NextReport)
	{
		return;
	}
	if (NextReport > 0.0)
	{
		FString Keys;
		for (const TPair<FName, int32>& One : Presses)
		{
			Keys += FString::Printf(TEXT(" %s %d"), *One.Key.ToString(), One.Value);
		}
		UE_LOG(LogLarch, Log, TEXT("Pilot: %d frames, mean %.1f ms (%.0f per second): game %.1f ms, drawing %.1f ms, graphics card %.1f ms, worst %.0f ms. Keys:%s"),
			Frames, 1000.0 * FrameSeconds / Frames, Frames / FrameSeconds, 1000.0 * GameSeconds / Frames, 1000.0 * DrawSeconds / Frames, 1000.0 * GpuSeconds / Frames, 1000.0 * WorstFrame, *Keys);
	}
	if (NextReport > 0.0 && !bProfiled && FParse::Param(FCommandLine::Get(), TEXT("LarchProfile")))
	{
		bProfiled = true;
		GEngine->Exec(Player.GetWorld(), TEXT("ProfileGPU")); // the table goes to the log
	}
	NextReport = Now + 10.0;
	FrameSeconds = GpuSeconds = WorstFrame = GameSeconds = DrawSeconds = 0.0;
	Frames = 0;
}

#endif
