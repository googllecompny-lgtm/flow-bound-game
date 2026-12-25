// Console command spike.Arena.Draw: draws every arena piece's box and every start point, so the
// arena in the game can be compared with the art side's map (docs/art/previews/arena/).
//
//   spike.Arena.Draw          draw for 30 seconds
//   spike.Arena.Draw 300      draw for 300 seconds
//   spike.Arena.Draw 0        remove the drawing
//
// Type it in the console of the game window you are looking at (the ` key). It draws what THAT
// machine has: on a client, the pieces and starts that replication delivered. That makes it a
// network check as well: the picture on a client must match the picture on the host.
// Colours: green = solid basic shape, cyan = solid imported kit mesh, grey = decoration with no
// collision, yellow = spawn point with its facing arrow, orange = the extra places beside it.
// The console command ToggleDebugCamera lets you fly up and look straight down.

#include "Arena/SpikeArenaPiece.h"
#include "Arena/SpikeArenaStart.h"
#include "ArenaSpike.h"
#include "DrawDebugHelpers.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"

namespace SpikeArenaDebug
{
	void Draw(const TArray<FString>& Args, UWorld* World)
	{
		if (!World)
		{
			return;
		}

		float Seconds = 30.f;
		if (Args.Num() > 0)
		{
			Seconds = FCString::Atof(*Args[0]);
		}

#if ENABLE_DRAW_DEBUG
		// Start clean, so calling the command twice does not draw everything twice.
		FlushPersistentDebugLines(World);
		FlushDebugStrings(World);
#endif

		if (Seconds <= 0.f)
		{
			UE_LOG(LogArenaSpike, Log, TEXT("Arena: debug drawing removed."));
			return;
		}

		int32 NumPieces = 0;
		int32 NumSolid = 0;
		int32 NumKitMeshes = 0;
		FBox Bounds(ForceInit);

		for (TActorIterator<ASpikeArenaPiece> It(World); It; ++It)
		{
			const ASpikeArenaPiece* Piece = *It;

			FVector Centre;
			FQuat Rotation;
			FVector Extent;
			Piece->GetStandInBox(Centre, Rotation, Extent);

			++NumPieces;
			NumSolid += Piece->IsSolid() ? 1 : 0;
			NumKitMeshes += Piece->IsUsingKitMesh() ? 1 : 0;
			Bounds += Centre;

#if ENABLE_DRAW_DEBUG
			FColor Colour = FColor(140, 140, 140);
			if (Piece->IsSolid())
			{
				Colour = Piece->IsUsingKitMesh() ? FColor::Cyan : FColor::Green;
			}
			DrawDebugBox(World, Centre, Extent, Rotation, Colour, false, Seconds, 0, 2.f);
#endif
		}

		int32 NumStarts = 0;
		for (TActorIterator<ASpikeArenaStart> It(World); It; ++It)
		{
			const ASpikeArenaStart* Start = *It;
			++NumStarts;

#if ENABLE_DRAW_DEBUG
			const bool bSpawnPoint = (Start->GetSlot() == 0);
			const FColor Colour = bSpawnPoint ? FColor::Yellow : FColor::Orange;
			const FVector Middle = Start->GetActorLocation();
			const float HalfHeight = Start->GetCapsuleHalfHeight();

			// The outline of a character standing there, and the way it faces.
			DrawDebugCapsule(World, Middle, HalfHeight, 38.f, FQuat::Identity, Colour, false, Seconds, 0, bSpawnPoint ? 3.f : 1.f);
			DrawDebugDirectionalArrow(World, Middle, Middle + Start->GetActorForwardVector() * 200.f, 60.f, Colour, false, Seconds, 0, bSpawnPoint ? 3.f : 1.f);
			if (bSpawnPoint)
			{
				DrawDebugString(World, Middle + FVector(0.0, 0.0, HalfHeight + 30.0), FString::Printf(TEXT("Spawn %s"), *Start->GetSpawnId().ToString()), nullptr, Colour, Seconds, true, 1.5f);
			}
#endif
		}

		// The same facts as text, which also works on a server with no screen.
		if (NumPieces == 0 && NumStarts == 0)
		{
			UE_LOG(LogArenaSpike, Log, TEXT("Arena: nothing to draw. There are no arena pieces on this machine (arena switched off, layout refused, or not replicated yet)."));
			return;
		}
		UE_LOG(LogArenaSpike, Log, TEXT("Arena: %d pieces on this machine (%d solid, %d decoration, %d using imported kit meshes), %d start places. Piece pivots span %s to %s. Drawn for %.0f seconds."),
			NumPieces, NumSolid, NumPieces - NumSolid, NumKitMeshes, NumStarts, *Bounds.Min.ToString(), *Bounds.Max.ToString(), Seconds);
	}

	FAutoConsoleCommandWithWorldAndArgs DrawCommand(
		TEXT("spike.Arena.Draw"),
		TEXT("Draws the box of every arena piece and every start point on this machine. Optional argument: seconds to keep the drawing (default 30, 0 removes it)."),
		FConsoleCommandWithWorldAndArgsDelegate::CreateStatic(&SpikeArenaDebug::Draw));
}
