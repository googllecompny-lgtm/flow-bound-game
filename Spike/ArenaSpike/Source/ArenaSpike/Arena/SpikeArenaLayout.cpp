#include "Arena/SpikeArenaLayout.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace SpikeArenaLayoutPrivate
{
	/** A broken file can have hundreds of bad rows. The log needs the first few, not all of them. */
	constexpr int32 MaxProblemsReported = 20;

	/** Collects problems, and counts the ones it no longer writes down. */
	struct FProblemList
	{
		TArray<FString>& Problems;
		int32 NumFound = 0;

		explicit FProblemList(TArray<FString>& InProblems)
			: Problems(InProblems)
		{
		}

		void Add(const FString& Problem)
		{
			++NumFound;
			if (NumFound <= MaxProblemsReported)
			{
				Problems.Add(Problem);
			}
		}

		void Finish()
		{
			if (NumFound > MaxProblemsReported)
			{
				Problems.Add(FString::Printf(TEXT("... and %d more problems."), NumFound - MaxProblemsReported));
			}
		}
	};

	const TCHAR* DescribeType(EJson Type)
	{
		switch (Type)
		{
		case EJson::Null: return TEXT("null");
		case EJson::String: return TEXT("text");
		case EJson::Number: return TEXT("a number");
		case EJson::Boolean: return TEXT("true or false");
		case EJson::Array: return TEXT("a list");
		case EJson::Object: return TEXT("an object");
		default: return TEXT("nothing");
		}
	}

	/**
	 * Reads a number, and insists that the file really holds a number. The JSON library would
	 * quietly turn the text "400" into 400; a layout that does that was not written by the art tools.
	 */
	bool ReadNumber(const FJsonObject& Object, const TCHAR* Field, const FString& Where, FProblemList& Problems, double& OutNumber)
	{
		const TSharedPtr<FJsonValue> Value = Object.TryGetField(Field);
		if (!Value.IsValid())
		{
			Problems.Add(FString::Printf(TEXT("%s: the field '%s' is missing."), *Where, Field));
			return false;
		}
		if (Value->Type != EJson::Number)
		{
			Problems.Add(FString::Printf(TEXT("%s: the field '%s' must be a number, but it is %s."), *Where, Field, DescribeType(Value->Type)));
			return false;
		}
		OutNumber = Value->AsNumber();
		if (!FMath::IsFinite(OutNumber))
		{
			Problems.Add(FString::Printf(TEXT("%s: the field '%s' is not a usable number."), *Where, Field));
			return false;
		}
		return true;
	}

	bool ReadString(const FJsonObject& Object, const TCHAR* Field, const FString& Where, FProblemList& Problems, FString& OutString)
	{
		const TSharedPtr<FJsonValue> Value = Object.TryGetField(Field);
		if (!Value.IsValid())
		{
			Problems.Add(FString::Printf(TEXT("%s: the field '%s' is missing."), *Where, Field));
			return false;
		}
		if (Value->Type != EJson::String)
		{
			Problems.Add(FString::Printf(TEXT("%s: the field '%s' must be text, but it is %s."), *Where, Field, DescribeType(Value->Type)));
			return false;
		}
		OutString = Value->AsString();
		if (OutString.IsEmpty())
		{
			Problems.Add(FString::Printf(TEXT("%s: the field '%s' is empty."), *Where, Field));
			return false;
		}
		return true;
	}

	/** Reads X, Y and Z. Reports every one that is wrong, not only the first. */
	bool ReadVector(const FJsonObject& Object, const TCHAR* FieldX, const TCHAR* FieldY, const TCHAR* FieldZ, const FString& Where, FProblemList& Problems, FVector& OutVector)
	{
		double X = 0.0;
		double Y = 0.0;
		double Z = 0.0;
		const bool bHasX = ReadNumber(Object, FieldX, Where, Problems, X);
		const bool bHasY = ReadNumber(Object, FieldY, Where, Problems, Y);
		const bool bHasZ = ReadNumber(Object, FieldZ, Where, Problems, Z);
		OutVector = FVector(X, Y, Z);
		return bHasX && bHasY && bHasZ;
	}

	/** Finds a list field and reports when it is missing, not a list, or too short. */
	const TArray<TSharedPtr<FJsonValue>>* ReadList(const FJsonObject& Object, const TCHAR* Field, int32 MinNum, FProblemList& Problems)
	{
		const TSharedPtr<FJsonValue> Value = Object.TryGetField(Field);
		if (!Value.IsValid())
		{
			Problems.Add(FString::Printf(TEXT("The field '%s' is missing."), Field));
			return nullptr;
		}
		if (Value->Type != EJson::Array)
		{
			Problems.Add(FString::Printf(TEXT("The field '%s' must be a list, but it is %s."), Field, DescribeType(Value->Type)));
			return nullptr;
		}
		const TArray<TSharedPtr<FJsonValue>>& List = Value->AsArray();
		if (List.Num() < MinNum)
		{
			Problems.Add(FString::Printf(TEXT("The list '%s' has %d entries; it needs at least %d."), Field, List.Num(), MinNum));
			return nullptr;
		}
		return &List;
	}

	/** Returns the object at a list position, or reports that the entry is something else. */
	const FJsonObject* ReadRow(const TSharedPtr<FJsonValue>& Value, const FString& Where, FProblemList& Problems)
	{
		if (!Value.IsValid() || Value->Type != EJson::Object || !Value->AsObject().IsValid())
		{
			Problems.Add(FString::Printf(TEXT("%s: must be an object with named fields, but it is %s."), *Where, DescribeType(Value.IsValid() ? Value->Type : EJson::None)));
			return nullptr;
		}
		return Value->AsObject().Get();
	}

	bool ShapeFromName(const FString& Name, ESpikeArenaShape& OutShape)
	{
		struct FKnownShape
		{
			const TCHAR* Name;
			ESpikeArenaShape Shape;
		};
		static const FKnownShape Known[] = {
			{TEXT("Box"), ESpikeArenaShape::Box},
			{TEXT("Cylinder"), ESpikeArenaShape::Cylinder},
			{TEXT("Ramp"), ESpikeArenaShape::Ramp},
			{TEXT("Steps"), ESpikeArenaShape::Steps},
			{TEXT("Pyramid"), ESpikeArenaShape::Pyramid},
			{TEXT("Sphere"), ESpikeArenaShape::Sphere},
		};
		for (const FKnownShape& Entry : Known)
		{
			if (Name.Equals(Entry.Name, ESearchCase::CaseSensitive))
			{
				OutShape = Entry.Shape;
				return true;
			}
		}
		return false;
	}

	/**
	 * The greys and the two side colours of the grey-box, by the kit's material name
	 * (the table in Art/Arena/README.md). The lighter the grey, the higher the piece.
	 * A name that is not listed gets a middle grey; that is not a problem worth refusing a file for.
	 */
	FColor TintForMaterial(const FString& MaterialName)
	{
		struct FKnownTint
		{
			const TCHAR* Material;
			FColor Tint;
		};
		static const FKnownTint Known[] = {
			{TEXT("MI_Arena_Grey_Floor"), FColor(0x7C, 0x7C, 0x7C)},
			{TEXT("MI_Arena_Grey_Low"), FColor(0xA8, 0xA8, 0xA8)},
			{TEXT("MI_Arena_Grey_High"), FColor(0xD0, 0xD0, 0xD0)},
			{TEXT("MI_Arena_Grey_Boundary"), FColor(0x4A, 0x4A, 0x4A)},
			{TEXT("MI_Arena_SideA"), FColor(0xE6, 0x9F, 0x00)},
			{TEXT("MI_Arena_SideB"), FColor(0x00, 0x72, 0xB2)},
		};
		for (const FKnownTint& Entry : Known)
		{
			if (MaterialName.Equals(Entry.Material, ESearchCase::CaseSensitive))
			{
				return Entry.Tint;
			}
		}
		return FColor(128, 128, 128);
	}

	void ParseKit(const TArray<TSharedPtr<FJsonValue>>& Rows, FSpikeArenaLayout& Layout, FProblemList& Problems)
	{
		for (int32 Index = 0; Index < Rows.Num(); ++Index)
		{
			const FString Where = FString::Printf(TEXT("Kit[%d]"), Index);
			const FJsonObject* Row = ReadRow(Rows[Index], Where, Problems);
			if (!Row)
			{
				continue;
			}

			FSpikeArenaKitPiece Piece;
			bool bGood = true;

			FString PieceName;
			if (ReadString(*Row, TEXT("Piece"), Where, Problems, PieceName))
			{
				Piece.Piece = FName(*PieceName);
				const bool bSeenBefore = Layout.Kit.ContainsByPredicate([&Piece](const FSpikeArenaKitPiece& Other) { return Other.Piece == Piece.Piece; });
				if (bSeenBefore)
				{
					Problems.Add(FString::Printf(TEXT("%s: the piece type '%s' is listed twice."), *Where, *PieceName));
					bGood = false;
				}
			}
			else
			{
				bGood = false;
			}

			if (ReadVector(*Row, TEXT("SizeX"), TEXT("SizeY"), TEXT("SizeZ"), Where, Problems, Piece.Size))
			{
				if (Piece.Size.GetMin() <= 0.0)
				{
					Problems.Add(FString::Printf(TEXT("%s: SizeX, SizeY and SizeZ must all be greater than 0, but they are %s by %s by %s."),
						*Where, *FString::SanitizeFloat(Piece.Size.X), *FString::SanitizeFloat(Piece.Size.Y), *FString::SanitizeFloat(Piece.Size.Z)));
					bGood = false;
				}
			}
			else
			{
				bGood = false;
			}

			FString ShapeName;
			if (ReadString(*Row, TEXT("Shape"), Where, Problems, ShapeName))
			{
				if (!ShapeFromName(ShapeName, Piece.Shape))
				{
					Problems.Add(FString::Printf(TEXT("%s: unknown Shape '%s'. Known shapes: Box, Cylinder, Ramp, Steps, Pyramid, Sphere."), *Where, *ShapeName));
					bGood = false;
				}
			}
			else
			{
				bGood = false;
			}

			FString CollisionName;
			if (ReadString(*Row, TEXT("Collision"), Where, Problems, CollisionName))
			{
				if (CollisionName == TEXT("Box") || CollisionName == TEXT("Convex"))
				{
					Piece.bCollides = true;
				}
				else if (CollisionName == TEXT("None"))
				{
					Piece.bCollides = false;
				}
				else
				{
					Problems.Add(FString::Printf(TEXT("%s: unknown Collision '%s'. Known values: Box, Convex, None."), *Where, *CollisionName));
					bGood = false;
				}
			}
			else
			{
				bGood = false;
			}

			// The material name only picks a grey. A row without one is still a usable piece.
			FString MaterialName;
			if (Row->TryGetStringField(TEXT("Material"), MaterialName))
			{
				Piece.Tint = TintForMaterial(MaterialName);
			}

			if (bGood)
			{
				Layout.Kit.Add(Piece);
			}
		}
	}

	void ParsePlacements(const TArray<TSharedPtr<FJsonValue>>& Rows, FSpikeArenaLayout& Layout, FProblemList& Problems)
	{
		Layout.Placements.Reserve(Rows.Num());
		for (int32 Index = 0; Index < Rows.Num(); ++Index)
		{
			const FString Where = FString::Printf(TEXT("Placements[%d]"), Index);
			const FJsonObject* Row = ReadRow(Rows[Index], Where, Problems);
			if (!Row)
			{
				continue;
			}

			FSpikeArenaPlacement Placement;
			bool bGood = true;

			FString PieceName;
			if (ReadString(*Row, TEXT("Piece"), Where, Problems, PieceName))
			{
				const FName PieceFName(*PieceName);
				Placement.KitIndex = Layout.Kit.IndexOfByPredicate([PieceFName](const FSpikeArenaKitPiece& Piece) { return Piece.Piece == PieceFName; });
				if (Placement.KitIndex == INDEX_NONE)
				{
					Problems.Add(FString::Printf(TEXT("%s: unknown piece type '%s'. It is not in the Kit table of this file."), *Where, *PieceName));
					bGood = false;
				}
			}
			else
			{
				bGood = false;
			}

			bGood &= ReadVector(*Row, TEXT("X"), TEXT("Y"), TEXT("Z"), Where, Problems, Placement.Location);

			double Yaw = 0.0;
			if (ReadNumber(*Row, TEXT("Yaw"), Where, Problems, Yaw))
			{
				Placement.Yaw = static_cast<float>(Yaw);
			}
			else
			{
				bGood = false;
			}

			// Free text for people. Optional.
			Row->TryGetStringField(TEXT("Tag"), Placement.Tag);

			if (bGood)
			{
				Layout.Placements.Add(MoveTemp(Placement));
			}
		}
	}

	void ParseSpawns(const TArray<TSharedPtr<FJsonValue>>& Rows, FSpikeArenaLayout& Layout, FProblemList& Problems)
	{
		for (int32 Index = 0; Index < Rows.Num(); ++Index)
		{
			const FString Where = FString::Printf(TEXT("Spawns[%d]"), Index);
			const FJsonObject* Row = ReadRow(Rows[Index], Where, Problems);
			if (!Row)
			{
				continue;
			}

			FSpikeArenaSpawn Spawn;
			bool bGood = true;

			if (ReadString(*Row, TEXT("Id"), Where, Problems, Spawn.Id))
			{
				if (Layout.FindSpawnIndex(Spawn.Id) != INDEX_NONE)
				{
					Problems.Add(FString::Printf(TEXT("%s: the spawn Id '%s' is used twice."), *Where, *Spawn.Id));
					bGood = false;
				}
			}
			else
			{
				bGood = false;
			}

			bGood &= ReadVector(*Row, TEXT("X"), TEXT("Y"), TEXT("Z"), Where, Problems, Spawn.FloorLocation);

			double Yaw = 0.0;
			if (ReadNumber(*Row, TEXT("Yaw"), Where, Problems, Yaw))
			{
				Spawn.Yaw = static_cast<float>(Yaw);
			}
			else
			{
				bGood = false;
			}

			if (bGood)
			{
				Layout.Spawns.Add(MoveTemp(Spawn));
			}
		}
	}
}

bool FSpikeArenaLayout::ParseJson(const FString& JsonText, FSpikeArenaLayout& OutLayout, TArray<FString>& OutProblems)
{
	using namespace SpikeArenaLayoutPrivate;

	OutLayout = FSpikeArenaLayout();
	FProblemList Problems(OutProblems);

	// --- Is it JSON at all, and is the outermost thing an object? ---------------------------------
	TSharedPtr<FJsonValue> RootValue;
	const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(JsonText);
	if (!FJsonSerializer::Deserialize(Reader, RootValue) || !RootValue.IsValid())
	{
		const FString ReaderMessage = Reader->GetErrorMessage();
		Problems.Add(FString::Printf(TEXT("The text is not valid JSON%s%s"), ReaderMessage.IsEmpty() ? TEXT(".") : TEXT(": "), *ReaderMessage));
		return false;
	}
	if (RootValue->Type != EJson::Object || !RootValue->AsObject().IsValid())
	{
		Problems.Add(FString::Printf(TEXT("The file must hold one object with named fields, but it holds %s."), DescribeType(RootValue->Type)));
		return false;
	}
	const FJsonObject& Root = *RootValue->AsObject();
	const FString TopLevel = TEXT("Top level");

	// --- Is it a layout, and one this reader knows? Stop here if not: the rest would be guesswork. ---
	FString Schema;
	if (!ReadString(Root, TEXT("Schema"), TopLevel, Problems, Schema))
	{
		return false;
	}
	if (Schema != TEXT("arena-layout"))
	{
		Problems.Add(FString::Printf(TEXT("This is not an arena layout: the field 'Schema' is '%s', not 'arena-layout'."), *Schema));
		return false;
	}

	double VersionNumber = 0.0;
	if (!ReadNumber(Root, TEXT("Version"), TopLevel, Problems, VersionNumber))
	{
		return false;
	}
	if (VersionNumber != static_cast<double>(SupportedVersion))
	{
		Problems.Add(FString::Printf(TEXT("Wrong version: the file is version %s, and this reader only understands version %d. Update the reader (Arena/SpikeArenaLayout.cpp) before using this file."),
			*FString::SanitizeFloat(VersionNumber), SupportedVersion));
		return false;
	}
	OutLayout.Version = SupportedVersion;

	// --- The rest. From here on every problem is collected, so one run shows them all. ------------
	FString Units;
	if (ReadString(Root, TEXT("Units"), TopLevel, Problems, Units) && Units != TEXT("cm"))
	{
		Problems.Add(FString::Printf(TEXT("The field 'Units' is '%s'. Only 'cm' is understood."), *Units));
	}

	ReadString(Root, TEXT("Name"), TopLevel, Problems, OutLayout.Name);

	double MinX = 0.0;
	double MinY = 0.0;
	double MaxX = 0.0;
	double MaxY = 0.0;
	const bool bHasMinX = ReadNumber(Root, TEXT("BoundsMinX"), TopLevel, Problems, MinX);
	const bool bHasMinY = ReadNumber(Root, TEXT("BoundsMinY"), TopLevel, Problems, MinY);
	const bool bHasMaxX = ReadNumber(Root, TEXT("BoundsMaxX"), TopLevel, Problems, MaxX);
	const bool bHasMaxY = ReadNumber(Root, TEXT("BoundsMaxY"), TopLevel, Problems, MaxY);
	if (bHasMinX && bHasMinY && bHasMaxX && bHasMaxY)
	{
		if (MinX >= MaxX || MinY >= MaxY)
		{
			Problems.Add(TEXT("The bounds are empty: BoundsMinX must be less than BoundsMaxX, and BoundsMinY less than BoundsMaxY."));
		}
		OutLayout.BoundsMin = FVector2D(MinX, MinY);
		OutLayout.BoundsMax = FVector2D(MaxX, MaxY);
	}

	// The kit first: placements are checked against it.
	if (const TArray<TSharedPtr<FJsonValue>>* KitRows = ReadList(Root, TEXT("Kit"), 1, Problems))
	{
		ParseKit(*KitRows, OutLayout, Problems);
	}
	if (const TArray<TSharedPtr<FJsonValue>>* PlacementRows = ReadList(Root, TEXT("Placements"), 1, Problems))
	{
		ParsePlacements(*PlacementRows, OutLayout, Problems);
	}
	if (const TArray<TSharedPtr<FJsonValue>>* SpawnRows = ReadList(Root, TEXT("Spawns"), 2, Problems))
	{
		ParseSpawns(*SpawnRows, OutLayout, Problems);
	}

	Problems.Finish();
	if (Problems.NumFound > 0)
	{
		// Never hand back half an arena.
		OutLayout = FSpikeArenaLayout();
		return false;
	}
	return true;
}

bool FSpikeArenaLayout::LoadFile(const FString& FilePath, FSpikeArenaLayout& OutLayout, TArray<FString>& OutProblems)
{
	// Ask whether the file is there before reading it: the engine's reader logs its own warning for
	// a missing file, and one clear line from here is enough.
	FString JsonText;
	if (!FPaths::FileExists(FilePath) || !FFileHelper::LoadFileToString(JsonText, *FilePath))
	{
		OutLayout = FSpikeArenaLayout();
		OutProblems.Add(FString::Printf(TEXT("The file could not be read: %s. Run Scripts/sync_arena_layout.py to copy it from the art folder."), *FilePath));
		return false;
	}
	return ParseJson(JsonText, OutLayout, OutProblems);
}

FString FSpikeArenaLayout::GetProjectFilePath(const FString& FileName)
{
	// The same folder as the move table. It is staged into packaged builds as loose files
	// (DirectoriesToAlwaysStageAsNonUFS in Config/DefaultGame.ini).
	return FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Data"), FileName);
}

FSpikeArenaBox FSpikeArenaLayout::MakeStandInBox(ESpikeArenaShape Shape, const FVector& Size)
{
	FSpikeArenaBox Box;

	const bool bSloped = (Shape == ESpikeArenaShape::Ramp || Shape == ESpikeArenaShape::Steps);
	if (!bSloped || Size.X <= UE_KINDA_SMALL_NUMBER)
	{
		// The bounding box itself. The pivot is the bottom centre, so the middle is half the height up.
		Box.Centre = FVector(0.0, 0.0, Size.Z * 0.5);
		Box.Extent = Size * 0.5;
		return Box;
	}

	// A slope from the floor at the low end (x = -SizeX/2) to the full height at the high end
	// (x = +SizeX/2), made from one tilted box whose top face is the slope.
	//
	//   Pitch      the angle of the slope. A positive Unreal pitch lifts the +X end, which is what we want.
	//   Length     the length of the slope itself, longer than SizeX.
	//   Thickness  chosen so the box's lower edge under the high end just touches the floor. A thinner
	//              box would leave a gap under the high end that shots could pass through.
	//
	// The price of using a box: below the high end it sticks out past the piece's footprint, by
	// SizeZ * SizeZ / SizeX at floor level (16 cm for the kit's ramp, 32 cm for its steps), shrinking
	// to nothing at the top. In a layout a slope leads onto a platform, and the extra is inside it.
	const double PitchRadians = FMath::Atan2(Size.Z, Size.X);
	const double CosPitch = FMath::Cos(PitchRadians);
	const double SinPitch = FMath::Sin(PitchRadians);
	const double Length = FMath::Sqrt(Size.X * Size.X + Size.Z * Size.Z);
	const double Thickness = Size.Z / CosPitch;

	// The middle of the slope is at (0, 0, SizeZ/2). The box's middle is half a thickness below it,
	// measured at right angles to the slope. "Below" at right angles to the slope is (sin, 0, -cos).
	Box.Centre = FVector(SinPitch * Thickness * 0.5, 0.0, Size.Z * 0.5 - CosPitch * Thickness * 0.5);
	Box.Rotation = FRotator(FMath::RadiansToDegrees(PitchRadians), 0.0, 0.0);
	Box.Extent = FVector(Length * 0.5, Size.Y * 0.5, Thickness * 0.5);
	return Box;
}

int32 FSpikeArenaLayout::FindSpawnIndex(const FString& Id) const
{
	return Spawns.IndexOfByPredicate([&Id](const FSpikeArenaSpawn& Spawn) { return Spawn.Id == Id; });
}
