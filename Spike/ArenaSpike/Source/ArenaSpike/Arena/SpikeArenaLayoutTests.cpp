// Automation tests for the arena layout reader (Arena/SpikeArenaLayout).
//
// How to run them: in the editor, Tools > Session Frontend > Automation, tick "ArenaSpike", press
// Start Tests. Or from a command line:
//   UnrealEditor-Cmd <path>/ArenaSpike.uproject -ExecCmds="Automation RunTests ArenaSpike; Quit" -unattended -nullrhi -log
//
// They need no level and no assets. They only read text, which is why the reader is kept free of
// anything that touches the world.
//
// Why this file is not in a folder called "Tests": with the current build settings the build tool
// leaves a folder of that name at the root of a module out of game targets (it is kept for
// low-level tests), so the file would be compiled for the editor only.

#include "Arena/SpikeArenaLayout.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

namespace SpikeArenaLayoutTests
{
	constexpr EAutomationTestFlags TestFlags = EAutomationTestFlags_ApplicationContextMask | EAutomationTestFlags::ProductFilter;

	/**
	 * A small layout that is correct in every respect. Each broken input below is this text with
	 * one thing changed, so a test fails for exactly one reason.
	 */
	const TCHAR* GoodLayoutText = TEXT(R"json({
		"Schema": "arena-layout",
		"Version": 1,
		"Name": "Arena_Test",
		"Note": "Fields the reader does not use, like this one, are ignored.",
		"Units": "cm",
		"Symmetry": "None",
		"GridXY": 100,
		"GridZ": 20,
		"BoundsMinX": -400,
		"BoundsMinY": -400,
		"BoundsMaxX": 400,
		"BoundsMaxY": 400,
		"Kit": [
			{"Piece": "SM_Test_Floor", "SizeX": 800, "SizeY": 800, "SizeZ": 20, "Shape": "Box", "Collision": "Box", "Material": "MI_Arena_Grey_Floor"},
			{"Piece": "SM_Test_Ramp", "SizeX": 400, "SizeY": 200, "SizeZ": 80, "Shape": "Ramp", "Collision": "Convex", "Material": "MI_Arena_Grey_Low"},
			{"Piece": "SM_Test_Marker", "SizeX": 200, "SizeY": 200, "SizeZ": 200, "Shape": "Sphere", "Collision": "None"}
		],
		"Placements": [
			{"Piece": "SM_Test_Floor", "X": 0, "Y": 0, "Z": -20, "Yaw": 0, "Tag": "Floor"},
			{"Piece": "SM_Test_Ramp", "X": 100, "Y": 50, "Z": 0, "Yaw": 90},
			{"Piece": "SM_Test_Marker", "X": 0, "Y": 300, "Z": 400, "Yaw": 270, "Tag": "Decoration"}
		],
		"Spawns": [
			{"Id": "A", "X": -300, "Y": 0, "Z": 0, "Yaw": 0},
			{"Id": "B", "X": 300, "Y": 0, "Z": 0, "Yaw": 180}
		]
	})json");

	/** The good text with one piece of it swapped for something else. */
	FString Broken(FAutomationTestBase& Test, const TCHAR* Find, const TCHAR* ReplaceWith)
	{
		const FString Good(GoodLayoutText);
		const FString Changed = Good.Replace(Find, ReplaceWith, ESearchCase::CaseSensitive);
		// If the good text is edited and this piece disappears, the test would silently test nothing.
		Test.TestTrue(FString::Printf(TEXT("The test text contains '%s' to replace"), Find), Changed != Good);
		return Changed;
	}

	/** Parses text that must be refused, and checks that the reason is given in the expected words. */
	void ExpectRefused(FAutomationTestBase& Test, const TCHAR* Case, const FString& JsonText, const TCHAR* ExpectedWords)
	{
		FSpikeArenaLayout Layout;
		TArray<FString> Problems;
		const bool bParsed = FSpikeArenaLayout::ParseJson(JsonText, Layout, Problems);

		Test.TestFalse(FString::Printf(TEXT("%s: the text is refused"), Case), bParsed);
		Test.TestTrue(FString::Printf(TEXT("%s: at least one problem is reported"), Case), Problems.Num() > 0);
		Test.TestTrue(FString::Printf(TEXT("%s: a refused layout is handed back empty"), Case),
			Layout.Kit.Num() == 0 && Layout.Placements.Num() == 0 && Layout.Spawns.Num() == 0);

		const bool bSaidWhy = Problems.ContainsByPredicate([ExpectedWords](const FString& Problem) { return Problem.Contains(ExpectedWords, ESearchCase::CaseSensitive); });
		if (!bSaidWhy)
		{
			Test.AddError(FString::Printf(TEXT("%s: no problem mentions \"%s\". Reported instead: %s"), Case, ExpectedWords, *FString::Join(Problems, TEXT(" | "))));
		}
	}

	/** Turns a point given in a piece's own space (pivot at the origin) into arena space. */
	FVector PieceToArena(const FSpikeArenaPlacement& Placement, const FVector& Local)
	{
		return Placement.Location + FRotator(0.f, Placement.Yaw, 0.f).RotateVector(Local);
	}
}

// ---------------------------------------------------------------------------------------------------
// The small good layout
// ---------------------------------------------------------------------------------------------------

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSpikeArenaLayoutGoodTextTest, "ArenaSpike.Arena.Layout.GoodText", SpikeArenaLayoutTests::TestFlags)

bool FSpikeArenaLayoutGoodTextTest::RunTest(const FString& Parameters)
{
	FSpikeArenaLayout Layout;
	TArray<FString> Problems;
	const bool bParsed = FSpikeArenaLayout::ParseJson(SpikeArenaLayoutTests::GoodLayoutText, Layout, Problems);

	TestTrue(TEXT("The good text parses"), bParsed);
	TestEqual(TEXT("No problems are reported"), Problems.Num(), 0);
	if (!bParsed)
	{
		for (const FString& Problem : Problems)
		{
			AddError(Problem);
		}
		return false;
	}

	TestEqual(TEXT("Name"), Layout.Name, FString(TEXT("Arena_Test")));
	TestEqual(TEXT("Version"), Layout.Version, 1);
	TestEqual(TEXT("Kit rows"), Layout.Kit.Num(), 3);
	TestEqual(TEXT("Placements"), Layout.Placements.Num(), 3);
	TestEqual(TEXT("Spawns"), Layout.Spawns.Num(), 2);
	TestTrue(TEXT("Bounds"), Layout.BoundsMin.Equals(FVector2D(-400.0, -400.0)) && Layout.BoundsMax.Equals(FVector2D(400.0, 400.0)));

	if (Layout.Kit.Num() == 3 && Layout.Placements.Num() == 3 && Layout.Spawns.Num() == 2)
	{
		// Kit rows keep the order of the file.
		TestEqual(TEXT("Kit[0] name"), Layout.Kit[0].Piece, FName(TEXT("SM_Test_Floor")));
		TestEqual(TEXT("Kit[0] size"), Layout.Kit[0].Size, FVector(800.0, 800.0, 20.0));
		TestTrue(TEXT("Kit[0] shape is Box"), Layout.Kit[0].Shape == ESpikeArenaShape::Box);
		TestTrue(TEXT("Kit[0] collides"), Layout.Kit[0].bCollides);
		TestEqual(TEXT("Kit[0] takes the floor grey from its material name"), Layout.Kit[0].Tint, FColor(0x7C, 0x7C, 0x7C));

		TestTrue(TEXT("Kit[1] shape is Ramp"), Layout.Kit[1].Shape == ESpikeArenaShape::Ramp);
		TestTrue(TEXT("Kit[1]: a Convex hull still means the piece collides"), Layout.Kit[1].bCollides);

		TestTrue(TEXT("Kit[2] shape is Sphere"), Layout.Kit[2].Shape == ESpikeArenaShape::Sphere);
		TestFalse(TEXT("Kit[2]: Collision None means players and shots pass through"), Layout.Kit[2].bCollides);
		TestEqual(TEXT("Kit[2]: a row with no material gets the middle grey"), Layout.Kit[2].Tint, FColor(128, 128, 128));

		// Placements point at their kit row.
		TestEqual(TEXT("Placements[1] is the ramp"), Layout.Placements[1].KitIndex, 1);
		TestEqual(TEXT("Placements[1] location"), Layout.Placements[1].Location, FVector(100.0, 50.0, 0.0));
		TestEqual(TEXT("Placements[1] yaw"), Layout.Placements[1].Yaw, 90.f);
		TestEqual(TEXT("Placements[0] tag"), Layout.Placements[0].Tag, FString(TEXT("Floor")));
		TestTrue(TEXT("Placements[1] has no tag, and that is allowed"), Layout.Placements[1].Tag.IsEmpty());

		TestEqual(TEXT("Spawn A is found by its Id"), Layout.FindSpawnIndex(TEXT("A")), 0);
		TestEqual(TEXT("Spawn B is found by its Id"), Layout.FindSpawnIndex(TEXT("B")), 1);
		TestEqual(TEXT("A spawn that does not exist"), Layout.FindSpawnIndex(TEXT("C")), static_cast<int32>(INDEX_NONE));
		TestEqual(TEXT("Spawn B floor location"), Layout.Spawns[1].FloorLocation, FVector(300.0, 0.0, 0.0));
		TestEqual(TEXT("Spawn B yaw"), Layout.Spawns[1].Yaw, 180.f);
	}

	return true;
}

// ---------------------------------------------------------------------------------------------------
// Broken inputs: each must be refused, and the reason must be said in words
// ---------------------------------------------------------------------------------------------------

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSpikeArenaLayoutBrokenTextTest, "ArenaSpike.Arena.Layout.BrokenText", SpikeArenaLayoutTests::TestFlags)

bool FSpikeArenaLayoutBrokenTextTest::RunTest(const FString& Parameters)
{
	using namespace SpikeArenaLayoutTests;

	// Not a layout file at all.
	ExpectRefused(*this, TEXT("Empty text"), TEXT(""), TEXT("not valid JSON"));
	ExpectRefused(*this, TEXT("Not JSON"), TEXT("{ \"Schema\": \"arena-layout\", oops"), TEXT("not valid JSON"));
	ExpectRefused(*this, TEXT("A list instead of an object"), TEXT("[1, 2, 3]"), TEXT("must hold one object"));
	ExpectRefused(*this, TEXT("Some other JSON file"), TEXT("{\"Rows\": []}"), TEXT("'Schema' is missing"));
	ExpectRefused(*this, TEXT("Another schema"), Broken(*this, TEXT("\"arena-layout\""), TEXT("\"move-table\"")), TEXT("not an arena layout"));

	// A version this reader does not know. The schema says a reader must refuse it.
	ExpectRefused(*this, TEXT("Wrong version"), Broken(*this, TEXT("\"Version\": 1,"), TEXT("\"Version\": 2,")), TEXT("Wrong version"));
	ExpectRefused(*this, TEXT("Version missing"), Broken(*this, TEXT("\"Version\": 1,"), TEXT("")), TEXT("'Version' is missing"));
	ExpectRefused(*this, TEXT("Version as text"), Broken(*this, TEXT("\"Version\": 1,"), TEXT("\"Version\": \"1\",")), TEXT("'Version' must be a number"));

	// Top-level fields.
	ExpectRefused(*this, TEXT("Metres"), Broken(*this, TEXT("\"Units\": \"cm\""), TEXT("\"Units\": \"m\"")), TEXT("Only 'cm' is understood"));
	ExpectRefused(*this, TEXT("Bounds missing"), Broken(*this, TEXT("\"BoundsMaxX\": 400,"), TEXT("")), TEXT("'BoundsMaxX' is missing"));
	ExpectRefused(*this, TEXT("Bounds inside out"), Broken(*this, TEXT("\"BoundsMaxX\": 400,"), TEXT("\"BoundsMaxX\": -900,")), TEXT("bounds are empty"));
	ExpectRefused(*this, TEXT("No kit"), Broken(*this, TEXT("\"Kit\":"), TEXT("\"Kitt\":")), TEXT("'Kit' is missing"));
	ExpectRefused(*this, TEXT("No placements"), Broken(*this, TEXT("\"Placements\":"), TEXT("\"Placed\":")), TEXT("'Placements' is missing"));
	ExpectRefused(*this, TEXT("Spawns is not a list"), Broken(*this, TEXT("\"Spawns\": ["), TEXT("\"Spawns\": 2, \"Other\": [")), TEXT("'Spawns' must be a list"));

	// The kit table.
	ExpectRefused(*this, TEXT("Kit size as text"), Broken(*this, TEXT("\"SizeZ\": 80,"), TEXT("\"SizeZ\": \"80\",")), TEXT("Kit[1]: the field 'SizeZ' must be a number"));
	ExpectRefused(*this, TEXT("Kit size of zero"), Broken(*this, TEXT("\"SizeZ\": 80,"), TEXT("\"SizeZ\": 0,")), TEXT("must all be greater than 0"));
	ExpectRefused(*this, TEXT("Kit size missing"), Broken(*this, TEXT("\"SizeY\": 200, \"SizeZ\": 80,"), TEXT("\"SizeZ\": 80,")), TEXT("Kit[1]: the field 'SizeY' is missing"));
	ExpectRefused(*this, TEXT("Unknown shape"), Broken(*this, TEXT("\"Shape\": \"Ramp\""), TEXT("\"Shape\": \"Spiral\"")), TEXT("unknown Shape 'Spiral'"));
	ExpectRefused(*this, TEXT("Unknown collision"), Broken(*this, TEXT("\"Collision\": \"Convex\""), TEXT("\"Collision\": \"Mesh\"")), TEXT("unknown Collision 'Mesh'"));
	ExpectRefused(*this, TEXT("Piece type listed twice"), Broken(*this, TEXT("{\"Piece\": \"SM_Test_Ramp\", \"SizeX\""), TEXT("{\"Piece\": \"SM_Test_Floor\", \"SizeX\"")), TEXT("is listed twice"));

	// Placements.
	ExpectRefused(*this, TEXT("Unknown piece type"), Broken(*this, TEXT("{\"Piece\": \"SM_Test_Ramp\", \"X\""), TEXT("{\"Piece\": \"SM_Test_Bridge\", \"X\"")), TEXT("Placements[1]: unknown piece type 'SM_Test_Bridge'"));
	ExpectRefused(*this, TEXT("Placement without yaw"), Broken(*this, TEXT("\"Z\": 0, \"Yaw\": 90}"), TEXT("\"Z\": 0}")), TEXT("Placements[1]: the field 'Yaw' is missing"));
	ExpectRefused(*this, TEXT("Placement without piece"), Broken(*this, TEXT("{\"Piece\": \"SM_Test_Marker\", \"X\": 0,"), TEXT("{\"X\": 0,")), TEXT("Placements[2]: the field 'Piece' is missing"));
	ExpectRefused(*this, TEXT("Placement position as text"), Broken(*this, TEXT("\"X\": 100, \"Y\": 50,"), TEXT("\"X\": \"left\", \"Y\": 50,")), TEXT("Placements[1]: the field 'X' must be a number"));
	ExpectRefused(*this, TEXT("Placement that is a number"), Broken(*this, TEXT("{\"Piece\": \"SM_Test_Ramp\", \"X\": 100, \"Y\": 50, \"Z\": 0, \"Yaw\": 90}"), TEXT("7")), TEXT("Placements[1]: must be an object"));
	ExpectRefused(*this, TEXT("Empty placement list"), TEXT("{\"Schema\": \"arena-layout\", \"Version\": 1, \"Name\": \"N\", \"Units\": \"cm\", \"BoundsMinX\": 0, \"BoundsMinY\": 0, \"BoundsMaxX\": 1, \"BoundsMaxY\": 1, \"Kit\": [{\"Piece\": \"P\", \"SizeX\": 1, \"SizeY\": 1, \"SizeZ\": 1, \"Shape\": \"Box\", \"Collision\": \"Box\"}], \"Placements\": [], \"Spawns\": [{\"Id\": \"A\", \"X\": 0, \"Y\": 0, \"Z\": 0, \"Yaw\": 0}, {\"Id\": \"B\", \"X\": 0, \"Y\": 0, \"Z\": 0, \"Yaw\": 0}]}"), TEXT("'Placements' has 0 entries"));

	// Spawns.
	ExpectRefused(*this, TEXT("Only one spawn"), Broken(*this, TEXT("\"Spawns\": ["), TEXT("\"Spawns\": [{\"Id\": \"Only\", \"X\": 0, \"Y\": 0, \"Z\": 0, \"Yaw\": 0}], \"Other\": [")), TEXT("'Spawns' has 1 entries; it needs at least 2"));
	ExpectRefused(*this, TEXT("Two spawns with one Id"), Broken(*this, TEXT("{\"Id\": \"B\""), TEXT("{\"Id\": \"A\"")), TEXT("spawn Id 'A' is used twice"));
	ExpectRefused(*this, TEXT("Spawn without height"), Broken(*this, TEXT("\"X\": -300, \"Y\": 0, \"Z\": 0,"), TEXT("\"X\": -300, \"Y\": 0,")), TEXT("Spawns[0]: the field 'Z' is missing"));

	// A file with many bad rows reports the first ones and a count, not hundreds of lines.
	{
		FString ManyBadRows = TEXT("{\"Schema\": \"arena-layout\", \"Version\": 1, \"Name\": \"N\", \"Units\": \"cm\", \"BoundsMinX\": 0, \"BoundsMinY\": 0, \"BoundsMaxX\": 1, \"BoundsMaxY\": 1, \"Kit\": [{\"Piece\": \"P\", \"SizeX\": 1, \"SizeY\": 1, \"SizeZ\": 1, \"Shape\": \"Box\", \"Collision\": \"Box\"}], \"Placements\": [");
		for (int32 Index = 0; Index < 50; ++Index)
		{
			ManyBadRows += (Index > 0) ? TEXT(", 0") : TEXT("0");
		}
		ManyBadRows += TEXT("], \"Spawns\": [{\"Id\": \"A\", \"X\": 0, \"Y\": 0, \"Z\": 0, \"Yaw\": 0}, {\"Id\": \"B\", \"X\": 0, \"Y\": 0, \"Z\": 0, \"Yaw\": 0}]}");

		FSpikeArenaLayout Layout;
		TArray<FString> Problems;
		TestFalse(TEXT("Many bad rows: the text is refused"), FSpikeArenaLayout::ParseJson(ManyBadRows, Layout, Problems));
		TestEqual(TEXT("Many bad rows: 20 problems and one line that counts the rest"), Problems.Num(), 21);
		TestTrue(TEXT("Many bad rows: the last line counts the rest"), Problems.Num() > 0 && Problems.Last().Contains(TEXT("30 more problems")));
	}

	// A file that cannot be read is a problem in words too, not a crash.
	{
		FSpikeArenaLayout Layout;
		TArray<FString> Problems;
		TestFalse(TEXT("Missing file: refused"), FSpikeArenaLayout::LoadFile(FSpikeArenaLayout::GetProjectFilePath(TEXT("No_Such_Arena.json")), Layout, Problems));
		TestTrue(TEXT("Missing file: the reason is given"), Problems.Num() == 1 && Problems[0].Contains(TEXT("could not be read")));
	}

	return true;
}

// ---------------------------------------------------------------------------------------------------
// The box that stands in for a piece
// ---------------------------------------------------------------------------------------------------

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSpikeArenaLayoutStandInBoxTest, "ArenaSpike.Arena.Layout.StandInBox", SpikeArenaLayoutTests::TestFlags)

bool FSpikeArenaLayoutStandInBoxTest::RunTest(const FString& Parameters)
{
	// A plain block is its own bounding box, standing on its pivot.
	{
		const FSpikeArenaBox Box = FSpikeArenaLayout::MakeStandInBox(ESpikeArenaShape::Box, FVector(400.0, 100.0, 80.0));
		TestEqual(TEXT("Block: the middle is half the height above the pivot"), Box.Centre, FVector(0.0, 0.0, 40.0));
		TestEqual(TEXT("Block: half sizes"), Box.Extent, FVector(200.0, 50.0, 40.0));
		TestEqual(TEXT("Block: not turned"), Box.Rotation, FRotator::ZeroRotator);
	}

	// A round pillar and the two markers use their bounding box too.
	for (const ESpikeArenaShape Shape : {ESpikeArenaShape::Cylinder, ESpikeArenaShape::Pyramid, ESpikeArenaShape::Sphere})
	{
		const FSpikeArenaBox Box = FSpikeArenaLayout::MakeStandInBox(Shape, FVector(200.0, 200.0, 260.0));
		TestEqual(TEXT("Bounding-box shapes: middle"), Box.Centre, FVector(0.0, 0.0, 130.0));
		TestEqual(TEXT("Bounding-box shapes: half sizes"), Box.Extent, FVector(100.0, 100.0, 130.0));
	}

	// A ramp and steps become a tilted box. Its top face must be exactly the slope the kit describes:
	// from the floor at the low end to the full height at the high end.
	struct FSlopeCase
	{
		ESpikeArenaShape Shape;
		FVector Size;
	};
	const FSlopeCase SlopeCases[] = {
		{ESpikeArenaShape::Ramp, FVector(400.0, 200.0, 80.0)},
		{ESpikeArenaShape::Steps, FVector(200.0, 200.0, 80.0)},
	};
	for (const FSlopeCase& Case : SlopeCases)
	{
		const FSpikeArenaBox Box = FSpikeArenaLayout::MakeStandInBox(Case.Shape, Case.Size);
		const FTransform BoxToPiece(Box.Rotation, Box.Centre);

		const FVector TopLowLeft = BoxToPiece.TransformPosition(FVector(-Box.Extent.X, -Box.Extent.Y, Box.Extent.Z));
		const FVector TopHighRight = BoxToPiece.TransformPosition(FVector(Box.Extent.X, Box.Extent.Y, Box.Extent.Z));
		const FVector BottomHigh = BoxToPiece.TransformPosition(FVector(Box.Extent.X, 0.0, -Box.Extent.Z));

		TestEqual(TEXT("Slope: the top face starts on the floor at the low end"), TopLowLeft, FVector(-Case.Size.X * 0.5, -Case.Size.Y * 0.5, 0.0), 0.01f);
		TestEqual(TEXT("Slope: the top face reaches the full height at the high end"), TopHighRight, FVector(Case.Size.X * 0.5, Case.Size.Y * 0.5, Case.Size.Z), 0.01f);
		TestEqual(TEXT("Slope: the box reaches the floor under the high end, leaving no gap"), BottomHigh.Z, 0.0, 0.01);
		TestTrue(TEXT("Slope: walkable (well under the character's 44 degree limit)"), Box.Rotation.Pitch > 0.0 && Box.Rotation.Pitch < 30.0);

		const double ExpectedOverhang = Case.Size.Z * Case.Size.Z / Case.Size.X;
		TestEqual(TEXT("Slope: the documented overhang past the high end at floor level"), BottomHigh.X - Case.Size.X * 0.5, ExpectedOverhang, 0.01);
	}

	return true;
}

// ---------------------------------------------------------------------------------------------------
// The real file
// ---------------------------------------------------------------------------------------------------

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSpikeArenaLayoutRealFileTest, "ArenaSpike.Arena.Layout.RealFile", SpikeArenaLayoutTests::TestFlags)

bool FSpikeArenaLayoutRealFileTest::RunTest(const FString& Parameters)
{
	using namespace SpikeArenaLayoutTests;

	const FString FilePath = FSpikeArenaLayout::GetProjectFilePath(TEXT("Arena_Greybox_01.json"));

	FSpikeArenaLayout Layout;
	TArray<FString> Problems;
	const bool bLoaded = FSpikeArenaLayout::LoadFile(FilePath, Layout, Problems);
	TestTrue(FString::Printf(TEXT("%s loads"), *FilePath), bLoaded);
	if (!bLoaded)
	{
		for (const FString& Problem : Problems)
		{
			AddError(Problem);
		}
		return false;
	}

	// These checks describe the file's shape, not today's exact numbers, so the art side can
	// change the arena without breaking them. The counts are logged for the record.
	AddInfo(FString::Printf(TEXT("%s: %d piece types, %d placements, %d spawns."), *Layout.Name, Layout.Kit.Num(), Layout.Placements.Num(), Layout.Spawns.Num()));

	TestEqual(TEXT("The name is the file name"), Layout.Name, FString(TEXT("Arena_Greybox_01")));
	TestEqual(TEXT("Version"), Layout.Version, FSpikeArenaLayout::SupportedVersion);
	TestTrue(TEXT("Has piece types"), Layout.Kit.Num() > 0);
	TestTrue(TEXT("Has more than a handful of placements"), Layout.Placements.Num() >= 10);
	TestTrue(TEXT("The bounds are a real rectangle"), Layout.BoundsMin.X < Layout.BoundsMax.X && Layout.BoundsMin.Y < Layout.BoundsMax.Y);

	// Every placement points at a kit row, and every kit row has a real size.
	bool bEveryPlacementHasKit = true;
	for (const FSpikeArenaPlacement& Placement : Layout.Placements)
	{
		bEveryPlacementHasKit &= Layout.Kit.IsValidIndex(Placement.KitIndex);
	}
	TestTrue(TEXT("Every placement points at a kit row"), bEveryPlacementHasKit);
	if (!bEveryPlacementHasKit)
	{
		return false;
	}

	bool bSolidPieces = false;
	bool bDecoration = false;
	bool bSlope = false;
	for (const FSpikeArenaKitPiece& Piece : Layout.Kit)
	{
		TestTrue(FString::Printf(TEXT("%s has a size"), *Piece.Piece.ToString()), Piece.Size.GetMin() > 0.0);
		bSolidPieces |= Piece.bCollides;
		bDecoration |= !Piece.bCollides;
		bSlope |= (Piece.Shape == ESpikeArenaShape::Ramp || Piece.Shape == ESpikeArenaShape::Steps);
	}
	TestTrue(TEXT("The kit has pieces that collide"), bSolidPieces);
	TestTrue(TEXT("The kit has decoration that does not collide (the side markers)"), bDecoration);
	TestTrue(TEXT("The kit has a ramp or steps"), bSlope);

	// The two sides.
	const int32 SpawnA = Layout.FindSpawnIndex(TEXT("A"));
	const int32 SpawnB = Layout.FindSpawnIndex(TEXT("B"));
	TestTrue(TEXT("There is a spawn A and a spawn B"), SpawnA != INDEX_NONE && SpawnB != INDEX_NONE);
	if (SpawnA != INDEX_NONE && SpawnB != INDEX_NONE)
	{
		const FSpikeArenaSpawn& A = Layout.Spawns[SpawnA];
		const FSpikeArenaSpawn& B = Layout.Spawns[SpawnB];
		const FVector AToB = (B.FloorLocation - A.FloorLocation).GetSafeNormal2D();
		TestTrue(TEXT("The two spawns are apart"), FVector::Dist2D(A.FloorLocation, B.FloorLocation) > 1000.0);
		TestTrue(TEXT("Spawn A faces spawn B"), FVector::DotProduct(FRotator(0.f, A.Yaw, 0.f).Vector(), AToB) > 0.99);
		TestTrue(TEXT("Spawn B faces spawn A"), FVector::DotProduct(FRotator(0.f, B.Yaw, 0.f).Vector(), -AToB) > 0.99);
	}

	// Every spawn is inside the bounds and has a flat, solid piece directly under the feet.
	// This is the check that matters most to the game: a spawn over a hole drops the player.
	for (const FSpikeArenaSpawn& Spawn : Layout.Spawns)
	{
		const bool bInside = Spawn.FloorLocation.X > Layout.BoundsMin.X && Spawn.FloorLocation.X < Layout.BoundsMax.X
			&& Spawn.FloorLocation.Y > Layout.BoundsMin.Y && Spawn.FloorLocation.Y < Layout.BoundsMax.Y;
		TestTrue(FString::Printf(TEXT("Spawn %s is inside the bounds"), *Spawn.Id), bInside);

		bool bHasFloor = false;
		for (const FSpikeArenaPlacement& Placement : Layout.Placements)
		{
			const FSpikeArenaKitPiece& Piece = Layout.Kit[Placement.KitIndex];
			const bool bFlatTop = (Piece.Shape == ESpikeArenaShape::Box || Piece.Shape == ESpikeArenaShape::Cylinder);
			if (!Piece.bCollides || !bFlatTop)
			{
				continue;
			}

			// The spawn seen from the piece: undo the placement's position and yaw.
			const FVector Local = FRotator(0.f, Placement.Yaw, 0.f).UnrotateVector(Spawn.FloorLocation - Placement.Location);
			const bool bOverFootprint = FMath::Abs(Local.X) <= Piece.Size.X * 0.5 && FMath::Abs(Local.Y) <= Piece.Size.Y * 0.5;
			const bool bTopUnderFeet = FMath::IsNearlyEqual(Local.Z, Piece.Size.Z, 0.5);
			if (bOverFootprint && bTopUnderFeet)
			{
				bHasFloor = true;
				break;
			}
		}
		TestTrue(FString::Printf(TEXT("Spawn %s stands on the top face of a solid piece"), *Spawn.Id), bHasFloor);
	}

	// No solid piece pokes far outside the arena. The boundary wall stands just outside the floor
	// rectangle, so allow the thickest piece's width as a margin.
	double Margin = 0.0;
	for (const FSpikeArenaKitPiece& Piece : Layout.Kit)
	{
		Margin = FMath::Max(Margin, FMath::Max(Piece.Size.X, Piece.Size.Y));
	}
	for (int32 Index = 0; Index < Layout.Placements.Num(); ++Index)
	{
		const FSpikeArenaPlacement& Placement = Layout.Placements[Index];
		const FVector Pivot = PieceToArena(Placement, FVector::ZeroVector);
		const bool bNear = Pivot.X >= Layout.BoundsMin.X - Margin && Pivot.X <= Layout.BoundsMax.X + Margin
			&& Pivot.Y >= Layout.BoundsMin.Y - Margin && Pivot.Y <= Layout.BoundsMax.Y + Margin;
		if (!bNear)
		{
			AddError(FString::Printf(TEXT("Placements[%d] (%s) is far outside the bounds at %s."), Index, *Layout.Kit[Placement.KitIndex].Piece.ToString(), *Pivot.ToString()));
		}
	}

	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
