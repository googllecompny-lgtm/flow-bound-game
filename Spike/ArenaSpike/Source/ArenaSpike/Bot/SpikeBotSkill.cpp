#include "Bot/SpikeBotSkill.h"
#include "ArenaSpike.h"
#include "Bot/SpikeBotRules.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

void FSpikeBotSkill::Sanitise()
{
	ReactionTime = FMath::Clamp(ReactionTime, 0.f, 5.f);
	AimErrorDegrees = FMath::Clamp(AimErrorDegrees, 0.f, 45.f);
	TurnRateDegrees = FMath::Clamp(TurnRateDegrees, 30.f, 3600.f);
	ShotPause = FMath::Clamp(ShotPause, 0.f, 10.f);
	HeavyChance = FMath::Clamp(HeavyChance, 0.f, 1.f);
	DashInterval = FMath::Max(DashInterval, 0.f);
	PreferredDistance = FMath::Clamp(PreferredDistance, 200.f, 5000.f);
	DistanceSlack = FMath::Clamp(DistanceSlack, 50.f, PreferredDistance);
}

FSpikeBotSkill FSpikeBotSkill::GetBuiltIn(ESpikeBotLevel Level)
{
	// The starting values of Content/Data/SpikeBotLevels.csv. The file may be tuned; these need not follow.
	FSpikeBotSkill Skill; // the defaults of the struct are the Normal level
	if (Level == ESpikeBotLevel::Easy)
	{
		Skill.ReactionTime = 0.7f;
		Skill.AimErrorDegrees = 4.5f;
		Skill.TurnRateDegrees = 160.f;
		Skill.ShotPause = 1.1f;
		Skill.DashInterval = 12.f;
		Skill.HeavyChance = 0.15f;
		Skill.PreferredDistance = 1500.f;
		Skill.DistanceSlack = 350.f;
	}
	else if (Level == ESpikeBotLevel::Hard)
	{
		Skill.ReactionTime = 0.22f;
		Skill.AimErrorDegrees = 0.9f;
		Skill.TurnRateDegrees = 540.f;
		Skill.ShotPause = 0.15f;
		Skill.DashInterval = 4.f;
		Skill.HeavyChance = 0.4f;
		Skill.PreferredDistance = 1100.f;
		Skill.DistanceSlack = 250.f;
	}
	return Skill;
}

bool FSpikeBotSkill::LoadFromFile(ESpikeBotLevel Level, FSpikeBotSkill& OutSkill, TArray<FString>& OutProblems)
{
	const FString CsvPath = FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Data"), TEXT("SpikeBotLevels.csv"));

	FString CsvText;
	if (!FFileHelper::LoadFileToString(CsvText, *CsvPath))
	{
		OutProblems.Add(FString::Printf(TEXT("%s could not be read"), *CsvPath));
		return false;
	}

	// Same way of reading as the move table (Combat/SpikeMoveData.cpp).
	UDataTable* Table = NewObject<UDataTable>();
	Table->RowStruct = FSpikeBotSkill::StaticStruct();
	OutProblems.Append(Table->CreateTableFromCSVString(CsvText));

	const FSpikeBotSkill* Row = Table->FindRow<FSpikeBotSkill>(SpikeBotRules::LevelToText(Level), TEXT("FSpikeBotSkill::LoadFromFile"), false);
	if (!Row)
	{
		OutProblems.Add(FString::Printf(TEXT("there is no row called %s"), SpikeBotRules::LevelToText(Level)));
	}
	if (OutProblems.Num() > 0)
	{
		return false; // a bot with half its numbers would be hard to understand
	}

	OutSkill = *Row;
	OutSkill.Sanitise();
	return true;
}

FSpikeBotSkill FSpikeBotSkill::Load(ESpikeBotLevel Level)
{
	FSpikeBotSkill Skill;
	TArray<FString> Problems;
	if (LoadFromFile(Level, Skill, Problems))
	{
		return Skill;
	}

	UE_LOG(LogArenaSpike, Warning, TEXT("SpikeBotLevels.csv cannot be used, so the bot takes its built-in numbers. Reasons:"));
	for (const FString& Problem : Problems)
	{
		UE_LOG(LogArenaSpike, Warning, TEXT("  %s"), *Problem);
	}
	return GetBuiltIn(Level);
}
