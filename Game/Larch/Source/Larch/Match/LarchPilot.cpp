#include "Match/LarchPilot.h"

#if !UE_BUILD_SHIPPING

#include "Character/LarchCharacter.h"
#include "DynamicRHI.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "InputKeyEventArgs.h"
#include "Larch.h"
#include "Pieces/LarchPiece.h"
#include "Pieces/LarchPieceSet.h"

namespace
{
	void Send(APlayerController& Player, const FKey& Key, EInputEvent Event)
	{
		Player.InputKey(FInputKeyEventArgs(nullptr, FInputDeviceId::CreateFromInternalId(0), Key, Event, Event == IE_Pressed ? 1.f : 0.f, false, FPlatformTime::Cycles64()));
	}
}

void FLarchPilot::Tick(APlayerController& Player, bool bFighting, float DeltaSeconds)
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
	FRotator Wanted = (Other->GetActorLocation() - Eye).Rotation();
	Wanted.Yaw += 1.6f * FMath::Sin(Now * 1.7);
	Player.SetControlRotation(FMath::RInterpTo(Player.GetControlRotation(), FRotator(Wanted.Pitch, Wanted.Yaw, 0.f), DeltaSeconds, 7.f));

	Walk(Player);
	Act(Player, *Mine, *Other);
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
		UE_LOG(LogLarch, Log, TEXT("Pilot: %d frames, mean %.1f ms (%.0f per second), graphics card %.1f ms, worst %.0f ms. Keys:%s"),
			Frames, 1000.0 * FrameSeconds / Frames, Frames / FrameSeconds, 1000.0 * GpuSeconds / Frames, 1000.0 * WorstFrame, *Keys);
	}
	NextReport = Now + 10.0;
	FrameSeconds = GpuSeconds = WorstFrame = 0.0;
	Frames = 0;
}

#endif
