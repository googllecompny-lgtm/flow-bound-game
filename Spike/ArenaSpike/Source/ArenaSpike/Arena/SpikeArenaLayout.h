#pragma once

#include "CoreMinimal.h"
#include "SpikeArenaLayout.generated.h"

/**
 * What fills a kit piece's bounding box. The names are the "Shape" values of the layout file
 * (Art/Arena/layouts/arena_layout.schema.json).
 */
UENUM()
enum class ESpikeArenaShape : uint8
{
	Box,
	Cylinder,
	/** Rises along the piece's own +X, from 0 at the low end to the full height at the high end. */
	Ramp,
	/** Stairs with the same outline as a ramp. Collides as a slope, as the kit's own hull does. */
	Steps,
	Pyramid,
	Sphere
};

/** One row of the layout's kit table: a piece type and the box it fits in. */
struct ARENASPIKE_API FSpikeArenaKitPiece
{
	/** Also the name of the static mesh the art side exports, for example SM_Arena_WallHalf. */
	FName Piece;

	/** Bounding box in cm before yaw. The pivot is the bottom centre. */
	FVector Size = FVector::ZeroVector;

	ESpikeArenaShape Shape = ESpikeArenaShape::Box;

	/** False for decoration ("Collision": "None"): players and shots pass through. */
	bool bCollides = true;

	/** Grey-box colour, looked up from the row's material name. Only used while the piece is a basic shape. */
	FColor Tint = FColor(128, 128, 128);
};

/** One piece standing in the arena. */
struct ARENASPIKE_API FSpikeArenaPlacement
{
	/** Index into FSpikeArenaLayout::Kit. Always valid after a successful parse. */
	int32 KitIndex = INDEX_NONE;

	/** Where the piece's pivot (bottom centre) goes, in arena space. */
	FVector Location = FVector::ZeroVector;

	/** Degrees. A positive yaw turns +X towards +Y, the same as an Unreal rotator. */
	float Yaw = 0.f;

	FString Tag;
};

/** One start point. */
struct ARENASPIKE_API FSpikeArenaSpawn
{
	FString Id;

	/** The floor under the feet, in arena space. Not the middle of the capsule. */
	FVector FloorLocation = FVector::ZeroVector;

	float Yaw = 0.f;
};

/**
 * A box given relative to a piece's pivot: where its centre is, how it is turned, and half its size.
 * This is what a piece becomes when only cubes are available.
 */
struct ARENASPIKE_API FSpikeArenaBox
{
	FVector Centre = FVector::ZeroVector;
	FRotator Rotation = FRotator::ZeroRotator;
	FVector Extent = FVector::ZeroVector;
};

/**
 * One arena, read from a layout file written by the art tools (Art/Arena). Units are centimetres in
 * Unreal's axes, so the numbers go into the world unchanged.
 *
 * Everything here is plain data and plain functions: no world, no actors, no assets. That is on
 * purpose, so the automation tests can run it with nothing loaded (Arena/SpikeArenaLayoutTests.cpp).
 */
struct ARENASPIKE_API FSpikeArenaLayout
{
	/** The only file format version this reader understands. */
	static constexpr int32 SupportedVersion = 1;

	FString Name;
	int32 Version = 0;

	/** The playable floor rectangle, in arena space. */
	FVector2D BoundsMin = FVector2D::ZeroVector;
	FVector2D BoundsMax = FVector2D::ZeroVector;

	TArray<FSpikeArenaKitPiece> Kit;
	TArray<FSpikeArenaPlacement> Placements;
	TArray<FSpikeArenaSpawn> Spawns;

	/**
	 * Turns the text of a layout file into a layout.
	 *
	 * Returns true only when the whole file was understood. On false, OutProblems says why in words a
	 * person can act on ("Placements[12]: unknown piece type 'SM_Arena_Bridge'"), and OutLayout must
	 * not be used. Nothing is half-accepted: an arena with pieces missing is worse than no arena.
	 */
	static bool ParseJson(const FString& JsonText, FSpikeArenaLayout& OutLayout, TArray<FString>& OutProblems);

	/** Reads a file and parses it. A file that cannot be read is reported as a problem too. */
	static bool LoadFile(const FString& FilePath, FSpikeArenaLayout& OutLayout, TArray<FString>& OutProblems);

	/** Where the project keeps its copy of a layout: Content/Data/<FileName>. */
	static FString GetProjectFilePath(const FString& FileName);

	/**
	 * The box that stands in for a piece of the given shape and size.
	 *
	 * Box, Cylinder, Pyramid and Sphere become their bounding box. Ramp and Steps become a box tilted
	 * so that its top face is the slope, thick enough to reach the floor under the high end.
	 * Server and clients both call this with the same numbers, so they build the same collision.
	 */
	static FSpikeArenaBox MakeStandInBox(ESpikeArenaShape Shape, const FVector& Size);

	/** Finds a spawn by its Id ("A", "B"). Returns INDEX_NONE when there is none. */
	int32 FindSpawnIndex(const FString& Id) const;
};
