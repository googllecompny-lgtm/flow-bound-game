// Automation tests for the bot's sums and choices (Bot/SpikeBotRules) and its difficulty levels.
//
// How to run them: tools/unreal/unreal.ps1 test, or in the editor Tools > Session Frontend >
// Automation, tick "ArenaSpike", press Start Tests. They need no level and no assets.
// Not in a folder called "Tests" for the reason given in Arena/SpikeArenaLayoutTests.cpp.

#include "Bot/SpikeBotRules.h"
#include "Bot/SpikeBotSkill.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

namespace SpikeBotRulesTests
{
	constexpr EAutomationTestFlags TestFlags = EAutomationTestFlags_ApplicationContextMask | EAutomationTestFlags::ProductFilter;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSpikeBotOptionsTest, "ArenaSpike.Bot.Options", SpikeBotRulesTests::TestFlags)
bool FSpikeBotOptionsTest::RunTest(const FString& Parameters)
{
	using namespace SpikeBotRules;

	TestEqual(TEXT("Option separated the engine's way"), GetOption(TEXT("?Opponent=Bot?BotLevel=Hard"), TEXT("BotLevel")), TEXT("Hard"));
	TestEqual(TEXT("Options separated the web's way, first"), GetOption(TEXT("?Opponent=Bot&BotLevel=Hard"), TEXT("Opponent")), TEXT("Bot"));
	TestEqual(TEXT("Options separated the web's way, second"), GetOption(TEXT("?Opponent=Bot&BotLevel=Hard"), TEXT("BotLevel")), TEXT("Hard"));
	TestEqual(TEXT("Among other options"), GetOption(TEXT("?listen?Arena=1?Opponent=None?Name=X"), TEXT("Opponent")), TEXT("None"));
	TestTrue(TEXT("Missing option"), GetOption(TEXT("?listen?Arena=1"), TEXT("Opponent")).IsEmpty());
	TestTrue(TEXT("No options at all"), GetOption(TEXT(""), TEXT("Opponent")).IsEmpty());

	for (const ESpikeOpponent Choice : { ESpikeOpponent::None, ESpikeOpponent::Dummy, ESpikeOpponent::Bot })
	{
		ESpikeOpponent Read = Choice == ESpikeOpponent::None ? ESpikeOpponent::Bot : ESpikeOpponent::None;
		TestTrue(TEXT("Opponent word is known"), ParseOpponent(OpponentToText(Choice), Read));
		TestTrue(TEXT("Opponent word gives the same choice back"), Read == Choice);
	}
	for (const ESpikeBotLevel Choice : { ESpikeBotLevel::Easy, ESpikeBotLevel::Normal, ESpikeBotLevel::Hard })
	{
		ESpikeBotLevel Read = Choice == ESpikeBotLevel::Easy ? ESpikeBotLevel::Hard : ESpikeBotLevel::Easy;
		TestTrue(TEXT("Level word is known"), ParseLevel(LevelToText(Choice), Read));
		TestTrue(TEXT("Level word gives the same choice back"), Read == Choice);
	}

	ESpikeOpponent Opponent = ESpikeOpponent::Dummy;
	TestTrue(TEXT("Capital letters do not matter"), ParseOpponent(TEXT("bOt"), Opponent) && Opponent == ESpikeOpponent::Bot);
	TestFalse(TEXT("A word that is not a choice is refused"), ParseOpponent(TEXT("Robot"), Opponent));
	TestTrue(TEXT("A refused word changes nothing"), Opponent == ESpikeOpponent::Bot);

	ESpikeBotLevel Level = ESpikeBotLevel::Hard;
	TestFalse(TEXT("An empty level is refused"), ParseLevel(TEXT(""), Level));
	TestTrue(TEXT("A refused level changes nothing"), Level == ESpikeBotLevel::Hard);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSpikeBotDistanceTest, "ArenaSpike.Bot.DistanceBand", SpikeBotRulesTests::TestFlags)
bool FSpikeBotDistanceTest::RunTest(const FString& Parameters)
{
	using SpikeBotRules::ChooseMove;
	constexpr float Like = 1000.f;
	constexpr float Slack = 200.f;

	for (const ESpikeBotMove Before : { ESpikeBotMove::Approach, ESpikeBotMove::Strafe, ESpikeBotMove::BackOff })
	{
		TestTrue(TEXT("Far away: approach"), ChooseMove(3000.f, Like, Slack, Before) == ESpikeBotMove::Approach);
		TestTrue(TEXT("Very close: back off"), ChooseMove(100.f, Like, Slack, Before) == ESpikeBotMove::BackOff);
		TestTrue(TEXT("Just right: strafe"), ChooseMove(Like, Like, Slack, Before) == ESpikeBotMove::Strafe);
	}

	// Near the edges the answer depends on what it was doing, so that it does not flicker.
	TestTrue(TEXT("Still approaching inside the far edge"), ChooseMove(1150.f, Like, Slack, ESpikeBotMove::Approach) == ESpikeBotMove::Approach);
	TestTrue(TEXT("Still strafing inside the far edge"), ChooseMove(1150.f, Like, Slack, ESpikeBotMove::Strafe) == ESpikeBotMove::Strafe);
	TestTrue(TEXT("Still backing off inside the near edge"), ChooseMove(850.f, Like, Slack, ESpikeBotMove::BackOff) == ESpikeBotMove::BackOff);
	TestTrue(TEXT("Still strafing inside the near edge"), ChooseMove(850.f, Like, Slack, ESpikeBotMove::Strafe) == ESpikeBotMove::Strafe);
	TestTrue(TEXT("Approaching stops, it does not overshoot"), ChooseMove(850.f, Like, Slack, ESpikeBotMove::Approach) == ESpikeBotMove::Strafe);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSpikeBotLeadTest, "ArenaSpike.Bot.Lead", SpikeBotRulesTests::TestFlags)
bool FSpikeBotLeadTest::RunTest(const FString& Parameters)
{
	using SpikeBotRules::SolveAimPoint;
	const FVector Muzzle(100.0, -50.0, 130.0);

	float Seconds = 0.f;
	const FVector StandingTarget(2100.0, -50.0, 130.0);
	TestEqual(TEXT("Standing target, straight shot: aim at it"), SolveAimPoint(Muzzle, StandingTarget, FVector::ZeroVector, 5000.f, 0.f, Seconds), StandingTarget);
	TestEqual(TEXT("Flight time is distance over speed"), Seconds, 0.4f, 0.001f);

	// The real question, asked for many cases: fly the shot by the engine's rule and see how close
	// it comes. The numbers cover the light and the heavy shot and a target at walking speed.
	struct FShot { float Speed; float Gravity; };
	for (const FShot& Shot : { FShot{ 5200.f, 0.f }, FShot{ 3400.f, 245.f } })
	{
		for (const double Distance : { 300.0, 1200.0, 3000.0 })
		{
			for (const FVector& Velocity : { FVector::ZeroVector, FVector(0.0, 620.0, 0.0), FVector(-620.0, 0.0, 0.0), FVector(438.0, -438.0, 0.0) })
			{
				const FVector Target = Muzzle + FVector(Distance, 0.0, -38.0);
				const FVector AimPoint = SolveAimPoint(Muzzle, Target, Velocity, Shot.Speed, Shot.Gravity, Seconds);
				const FVector LaunchVelocity = (AimPoint - Muzzle).GetSafeNormal() * Shot.Speed;
				const FVector ShotThen = Muzzle + LaunchVelocity * Seconds + FVector(0.0, 0.0, -0.5 * Shot.Gravity * Seconds * Seconds);
				const FVector TargetThen = Target + Velocity * Seconds;
				const double Miss = FVector::Dist(ShotThen, TargetThen);
				TestTrue(FString::Printf(TEXT("Speed %.0f, %.0f cm, target moving %s: misses by %.2f cm"), Shot.Speed, Distance, *Velocity.ToCompactString(), Miss), Miss < 1.0);
			}
		}
	}

	TestEqual(TEXT("A shot without speed cannot be led"), SolveAimPoint(Muzzle, StandingTarget, FVector(100.0, 0.0, 0.0), 0.f, 0.f, Seconds), StandingTarget);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSpikeBotTurnTest, "ArenaSpike.Bot.Turning", SpikeBotRulesTests::TestFlags)
bool FSpikeBotTurnTest::RunTest(const FString& Parameters)
{
	using SpikeBotRules::TurnTowards;

	FRotator View = TurnTowards(FRotator(0.f, 170.f, 0.f), FRotator(0.f, -170.f, 0.f), 100.f, 0.1f);
	TestTrue(TEXT("Turns the short way, through 180 degrees"), View.Equals(FRotator(0.f, 180.f, 0.f), 0.01f));

	View = TurnTowards(FRotator(0.f, 0.f, 0.f), FRotator(20.f, 90.f, 0.f), 300.f, 0.1f);
	TestTrue(TEXT("No faster than allowed, and the pitch turns too"), View.Equals(FRotator(20.f, 30.f, 0.f), 0.01f));

	View = TurnTowards(View, FRotator(-10.f, 32.f, 0.f), 300.f, 1.f);
	TestTrue(TEXT("Does not turn past the goal"), View.Equals(FRotator(-10.f, 32.f, 0.f), 0.01f));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FSpikeBotLevelsTest, "ArenaSpike.Bot.Levels", SpikeBotRulesTests::TestFlags)
bool FSpikeBotLevelsTest::RunTest(const FString& Parameters)
{
	FSpikeBotSkill Easy;
	FSpikeBotSkill Hard;
	for (const ESpikeBotLevel Level : { ESpikeBotLevel::Easy, ESpikeBotLevel::Normal, ESpikeBotLevel::Hard })
	{
		// The real file. Its numbers may be tuned freely, so only their sense is checked.
		FSpikeBotSkill Skill;
		TArray<FString> Problems;
		TestTrue(FString::Printf(TEXT("%s is read from SpikeBotLevels.csv"), SpikeBotRules::LevelToText(Level)), FSpikeBotSkill::LoadFromFile(Level, Skill, Problems));
		for (const FString& Problem : Problems)
		{
			AddError(Problem);
		}
		TestTrue(TEXT("Has a reaction time"), Skill.ReactionTime > 0.f);
		TestTrue(TEXT("The good distance is shorter than the light shot's range"), Skill.PreferredDistance + Skill.DistanceSlack < 6000.f);

		if (Level == ESpikeBotLevel::Easy) { Easy = Skill; }
		if (Level == ESpikeBotLevel::Hard) { Hard = Skill; }

		// The built-in numbers must already be inside the allowed ranges.
		const FSpikeBotSkill BuiltIn = FSpikeBotSkill::GetBuiltIn(Level);
		FSpikeBotSkill Clean = BuiltIn;
		Clean.Sanitise();
		TestTrue(TEXT("Built-in numbers are in range"), FSpikeBotSkill::StaticStruct()->CompareScriptStruct(&Clean, &BuiltIn, 0));
	}

	FSpikeBotSkill Silly;
	Silly.TurnRateDegrees = 0.f;
	Silly.HeavyChance = 7.f;
	Silly.PreferredDistance = -100.f;
	Silly.Sanitise();
	TestTrue(TEXT("Numbers the bot cannot work with are corrected"), Silly.TurnRateDegrees > 0.f && Silly.HeavyChance == 1.f && Silly.PreferredDistance > 0.f && Silly.DistanceSlack <= Silly.PreferredDistance);

	TestTrue(TEXT("Hard reacts faster"), Hard.ReactionTime < Easy.ReactionTime);
	TestTrue(TEXT("Hard aims better"), Hard.AimErrorDegrees < Easy.AimErrorDegrees);
	TestTrue(TEXT("Hard turns faster"), Hard.TurnRateDegrees > Easy.TurnRateDegrees);
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
