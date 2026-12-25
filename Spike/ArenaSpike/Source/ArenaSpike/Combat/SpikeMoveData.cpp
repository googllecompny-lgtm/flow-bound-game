#include "Combat/SpikeMoveData.h"
#include "ArenaSpike.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

void USpikeMoveLibrary::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);

	MoveTable = NewObject<UDataTable>(this, TEXT("SpikeMoveTable"));
	MoveTable->RowStruct = FSpikeMoveRow::StaticStruct();

	const FString CsvPath = FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Data"), TEXT("SpikeMoves.csv"));

	FString CsvText;
	if (FFileHelper::LoadFileToString(CsvText, *CsvPath))
	{
		const TArray<FString> Problems = MoveTable->CreateTableFromCSVString(CsvText);
		for (const FString& Problem : Problems)
		{
			UE_LOG(LogArenaSpike, Warning, TEXT("SpikeMoves.csv: %s"), *Problem);
		}
	}
	else
	{
		UE_LOG(LogArenaSpike, Warning, TEXT("Could not read %s."), *CsvPath);
	}

	if (MoveTable->GetRowMap().Num() == 0)
	{
		UE_LOG(LogArenaSpike, Warning, TEXT("No moves loaded from the CSV file. Using the built-in defaults."));
		AddBuiltInDefaults();
	}
	else
	{
		UE_LOG(LogArenaSpike, Log, TEXT("Loaded %d moves from %s."), MoveTable->GetRowMap().Num(), *CsvPath);
	}
}

const FSpikeMoveRow* USpikeMoveLibrary::FindMoveRow(FName RowName) const
{
	if (!MoveTable || RowName.IsNone())
	{
		return nullptr;
	}
	return MoveTable->FindRow<FSpikeMoveRow>(RowName, TEXT("USpikeMoveLibrary"), false);
}

const FSpikeMoveRow* USpikeMoveLibrary::FindMove(const UObject* WorldContextObject, FName RowName)
{
	const UWorld* World = WorldContextObject ? WorldContextObject->GetWorld() : nullptr;
	const UGameInstance* GameInstance = World ? World->GetGameInstance() : nullptr;
	const USpikeMoveLibrary* Library = GameInstance ? GameInstance->GetSubsystem<USpikeMoveLibrary>() : nullptr;
	return Library ? Library->FindMoveRow(RowName) : nullptr;
}

void USpikeMoveLibrary::AddBuiltInDefaults()
{
	// Kept equal to Content/Data/SpikeMoves.csv so the spike still runs if the file is missing.
	FSpikeMoveRow LightShot;
	LightShot.StartupTime = 0.13f;
	LightShot.RecoveryTime = 0.24f;
	LightShot.EnergyCost = 6.f;
	LightShot.Damage = 7.f;
	LightShot.ProjectileSpeed = 5200.f;
	LightShot.ProjectileRadius = 10.f;
	LightShot.MaxRange = 6000.f;
	LightShot.MuzzleForward = 60.f;
	LightShot.MuzzleRight = 22.f;
	LightShot.MuzzleUp = 38.f;
	LightShot.PushbackDistance = 45.f;
	LightShot.PushbackDuration = 0.12f;
	LightShot.HitStunTime = 0.14f;
	MoveTable->AddRow(TEXT("LightShot"), LightShot);

	FSpikeMoveRow HeavyShot;
	HeavyShot.StartupTime = 0.48f;
	HeavyShot.RecoveryTime = 0.42f;
	HeavyShot.EnergyCost = 22.f;
	HeavyShot.Damage = 19.f;
	HeavyShot.ProjectileSpeed = 3400.f;
	HeavyShot.ProjectileRadius = 22.f;
	HeavyShot.ProjectileGravityScale = 0.25f;
	HeavyShot.MaxRange = 5000.f;
	HeavyShot.MuzzleForward = 60.f;
	HeavyShot.MuzzleRight = 22.f;
	HeavyShot.MuzzleUp = 38.f;
	HeavyShot.PushbackDistance = 190.f;
	HeavyShot.PushbackDuration = 0.22f;
	HeavyShot.HitStunTime = 0.32f;
	MoveTable->AddRow(TEXT("HeavyShot"), HeavyShot);

	FSpikeMoveRow Dash;
	Dash.EnergyCost = 25.f;
	Dash.DashDistance = 520.f;
	Dash.DashDuration = 0.2f;
	MoveTable->AddRow(TEXT("Dash"), Dash);
}
