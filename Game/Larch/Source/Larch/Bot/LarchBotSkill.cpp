#include "Bot/LarchBotSkill.h"
#include "Larch.h"
#include "Bot/LarchBotRules.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

void FLarchBotSkill::Sanitise()
{
	ReactionTime = FMath::Clamp(ReactionTime, 0.f, 5.f);
	AimErrorDegrees = FMath::Clamp(AimErrorDegrees, 0.f, 45.f);
	TurnRateDegrees = FMath::Clamp(TurnRateDegrees, 30.f, 3600.f);
	ShotPause = FMath::Clamp(ShotPause, 0.f, 10.f);
	ThrowChance = FMath::Clamp(ThrowChance, 0.f, 1.f);
	GuardChance = FMath::Clamp(GuardChance, 0.f, 1.f);
	TrickChance = FMath::Clamp(TrickChance, 0.f, 1.f);
	DashInterval = FMath::Max(DashInterval, 0.f);
	PreferredDistance = FMath::Clamp(PreferredDistance, 200.f, 5000.f);
	DistanceSlack = FMath::Clamp(DistanceSlack, 50.f, PreferredDistance);
}

FLarchBotSkill FLarchBotSkill::GetBuiltIn(ELarchBotLevel Level)
{
	// The starting values of Content/Data/LarchBotLevels.csv. The file may be tuned; these need not follow.
	FLarchBotSkill Skill; // the defaults of the struct are the Normal level
	if (Level == ELarchBotLevel::Easy)
	{
		Skill.ReactionTime = 0.7f;
		Skill.AimErrorDegrees = 4.5f;
		Skill.TurnRateDegrees = 160.f;
		Skill.ShotPause = 1.1f;
		Skill.DashInterval = 12.f;
		Skill.ThrowChance = 0.35f;
		Skill.GuardChance = 0.25f;
		Skill.TrickChance = 0.25f;
		Skill.PreferredDistance = 1500.f;
		Skill.DistanceSlack = 350.f;
	}
	else if (Level == ELarchBotLevel::Hard)
	{
		Skill.ReactionTime = 0.22f;
		Skill.AimErrorDegrees = 0.9f;
		Skill.TurnRateDegrees = 540.f;
		Skill.ShotPause = 0.15f;
		Skill.DashInterval = 4.f;
		Skill.ThrowChance = 0.55f;
		Skill.GuardChance = 0.85f;
		Skill.TrickChance = 0.9f;
		Skill.PreferredDistance = 1100.f;
		Skill.DistanceSlack = 250.f;
	}
	return Skill;
}

bool FLarchBotSkill::LoadFromFile(ELarchBotLevel Level, FLarchBotSkill& OutSkill, TArray<FString>& OutProblems)
{
	const FString CsvPath = FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Data"), TEXT("LarchBotLevels.csv"));

	FString CsvText;
	if (!FFileHelper::LoadFileToString(CsvText, *CsvPath))
	{
		OutProblems.Add(FString::Printf(TEXT("%s could not be read"), *CsvPath));
		return false;
	}

	// Same way of reading as the move table (Combat/LarchMoveData.cpp).
	UDataTable* Table = NewObject<UDataTable>();
	Table->RowStruct = FLarchBotSkill::StaticStruct();
	OutProblems.Append(Table->CreateTableFromCSVString(CsvText));

	const FLarchBotSkill* Row = Table->FindRow<FLarchBotSkill>(LarchBotRules::LevelToText(Level), TEXT("FLarchBotSkill::LoadFromFile"), false);
	if (!Row)
	{
		OutProblems.Add(FString::Printf(TEXT("there is no row called %s"), LarchBotRules::LevelToText(Level)));
	}
	if (OutProblems.Num() > 0)
	{
		return false; // a bot with half its numbers would be hard to understand
	}

	OutSkill = *Row;
	OutSkill.Sanitise();
	return true;
}

FLarchBotSkill FLarchBotSkill::Load(ELarchBotLevel Level)
{
	FLarchBotSkill Skill;
	TArray<FString> Problems;
	if (LoadFromFile(Level, Skill, Problems))
	{
		return Skill;
	}

	UE_LOG(LogLarch, Warning, TEXT("LarchBotLevels.csv cannot be used, so the bot takes its built-in numbers. Reasons:"));
	for (const FString& Problem : Problems)
	{
		UE_LOG(LogLarch, Warning, TEXT("  %s"), *Problem);
	}
	return GetBuiltIn(Level);
}
