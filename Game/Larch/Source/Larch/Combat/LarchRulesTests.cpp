// Automation tests for the game's geometry (Combat/LarchRules). Run them with
// tools/larch/larch.ps1 test, or in the editor: Tools > Session Frontend > Automation > Larch.

#include "Combat/LarchRules.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

namespace LarchRulesTests
{
	constexpr EAutomationTestFlags Flags = EAutomationTestFlags_ApplicationContextMask | EAutomationTestFlags::ProductFilter;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FLarchThrowTest, "Larch.Rules.Throw", LarchRulesTests::Flags)
bool FLarchThrowTest::RunTest(const FString& Parameters)
{
	using namespace LarchRules;
	const FVector Hand(0.0, 0.0, 150.0);
	const FVector Ground(2000.0, 300.0, 17.0);
	TestEqual(TEXT("Starts in the hand"), ArcPoint(Hand, Ground, 200.f, 0.f), Hand);
	TestEqual(TEXT("Ends on the spot"), ArcPoint(Hand, Ground, 200.f, 1.f), Ground);
	TestTrue(TEXT("Rises in between"), ArcPoint(Hand, Ground, 200.f, 0.5f).Z > 250.0);
	TestTrue(TEXT("A far throw takes longer"), ThrowSeconds(2800.f, 2700.f) > ThrowSeconds(1000.f, 2700.f));
	TestTrue(TEXT("Never instant"), ThrowSeconds(1.f, 2700.f) >= 0.3f);
	TestEqual(TEXT("A call starts at the piece"), ReturnAlpha(0.f, 1.f), 0.f);
	TestEqual(TEXT("and ends at the owner"), ReturnAlpha(1.f, 1.f), 1.f);
	float Before = 0.f;
	for (int32 Step = 1; Step <= 20; ++Step)
	{
		const float Now = ReturnAlpha(Step / 20.f, 1.f);
		TestTrue(TEXT("A piece on its way home never goes back"), Now > Before);
		Before = Now;
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FLarchRestTest, "Larch.Rules.Rest", LarchRulesTests::Flags)
bool FLarchRestTest::RunTest(const FString& Parameters)
{
	using namespace LarchRules;
	TestTrue(TEXT("Burr grows"), RestRadius(ELarchElement::Burr, 7.f) > RestRadius(ELarchElement::Burr, 1.f));
	TestTrue(TEXT("Coal dies down"), RestRadius(ELarchElement::Coal, 1.f) > RestRadius(ELarchElement::Coal, 5.f));
	TestEqual(TEXT("and goes out"), RestRadius(ELarchElement::Coal, 8.f), 0.f);

	float Coming = 0.f;
	TestFalse(TEXT("No warning while nothing is about to grow"), ComingRestRadius(ELarchElement::Burr, 1.f, 0.8f, Coming));
	TestTrue(TEXT("A warning before it grows"), ComingRestRadius(ELarchElement::Burr, 2.5f, 0.8f, Coming));
	TestEqual(TEXT("that shows the coming size"), Coming, RestRadius(ELarchElement::Burr, 3.1f));
	TestFalse(TEXT("Coal never warns"), ComingRestRadius(ELarchElement::Coal, 2.5f, 0.8f, Coming));

	// The promise of the design sheet: every new band can be walked out of within the warning.
	for (const float Edge : { 3.f, 6.f })
	{
		const float Band = RestRadius(ELarchElement::Burr, Edge + 0.01f) - RestRadius(ELarchElement::Burr, Edge - 0.01f);
		TestTrue(TEXT("A band is no wider than 0.55 s of walking less a tenth"), Band <= 620.f * 0.55f * 0.9f);
	}
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FLarchShapesTest, "Larch.Rules.Shapes", LarchRulesTests::Flags)
bool FLarchShapesTest::RunTest(const FString& Parameters)
{
	using namespace LarchRules;
	const FVector A(0.0, 0.0, 20.0), B(1000.0, 0.0, 20.0), C(500.0, 800.0, 20.0);

	TestEqual(TEXT("Beside a line"), DistanceToSegment2D(FVector(500.0, 70.0, 900.0), A, B), 70.f, 0.01f);
	TestEqual(TEXT("Past its end"), DistanceToSegment2D(FVector(1030.0, 40.0, 0.0), A, B), 50.f, 0.01f);

	TestTrue(TEXT("Inside"), IsInTriangle2D(FVector(500.0, 300.0, 92.0), A, B, C, 0.f));
	TestTrue(TEXT("Inside, corners named the other way round"), IsInTriangle2D(FVector(500.0, 300.0, 92.0), A, C, B, 0.f));
	TestFalse(TEXT("Outside"), IsInTriangle2D(FVector(500.0, -60.0, 92.0), A, B, C, 38.f));
	TestTrue(TEXT("Outside, but within the margin"), IsInTriangle2D(FVector(500.0, -30.0, 92.0), A, B, C, 38.f));
	TestTrue(TEXT("Depth is the way out"), FMath::IsNearlyEqual(DepthInTriangle2D(FVector(500.0, 100.0, 0.0), A, B, C), 100.f, 0.01f));

	TestTrue(TEXT("A good triangle"), IsUsableTriangle(A, B, C, 600.f, 1500.f));
	TestFalse(TEXT("Too small"), IsUsableTriangle(A, A + FVector(300, 0, 0), C, 600.f, 1500.f));
	TestFalse(TEXT("Too large"), IsUsableTriangle(A, B, FVector(500.0, 1900.0, 0.0), 600.f, 1500.f));
	TestFalse(TEXT("Three in a row"), IsUsableTriangle(A, A + FVector(700, 0, 0), A + FVector(1400, 20, 0), 600.f, 1500.f));

	const FVector East(1.0, 0.0, 0.0);
	TestTrue(TEXT("Guard stops what comes from the front"), GuardCovers(East, FVector(-1.0, 0.2, 0.0)));
	TestFalse(TEXT("but not from behind"), GuardCovers(East, FVector(1.0, 0.0, 0.0)));

	FVector Nearest;
	const float Gap = SegmentToCapsuleAxis(FVector(-500.0, 60.0, 92.0), FVector(500.0, 60.0, 92.0), FVector(0.0, 0.0, 92.0), 92.f, 38.f, Nearest);
	TestEqual(TEXT("Something that flies past at 60 cm"), Gap, 60.f, 0.01f);

	TestTrue(TEXT("A longer tether hits harder"), CallDamage(2000.f, 6.f) > CallDamage(500.f, 6.f));
	TestEqual(TEXT("up to a limit"), CallDamage(9000.f, 6.f), 14.f, 0.01f);
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
