#include "Combat/LarchMoveData.h"
#include "Larch.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

void ULarchMoveLibrary::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);

	MoveTable = NewObject<UDataTable>(this, TEXT("LarchMoveTable"));
	MoveTable->RowStruct = FLarchMoveRow::StaticStruct();

	const FString CsvPath = FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Data"), TEXT("LarchMoves.csv"));
	FString CsvText;
	if (!FFileHelper::LoadFileToString(CsvText, *CsvPath))
	{
		UE_LOG(LogLarch, Error, TEXT("Could not read %s. No move will do anything."), *CsvPath);
		return;
	}
	for (const FString& Problem : MoveTable->CreateTableFromCSVString(CsvText))
	{
		UE_LOG(LogLarch, Warning, TEXT("LarchMoves.csv: %s"), *Problem);
	}
	UE_LOG(LogLarch, Log, TEXT("Loaded %d moves."), MoveTable->GetRowMap().Num());
}

void ULarchMoveLibrary::SetDash(const UObject* WorldContextObject, float Distance, float Seconds)
{
	const UWorld* World = WorldContextObject ? WorldContextObject->GetWorld() : nullptr;
	const UGameInstance* GameInstance = World ? World->GetGameInstance() : nullptr;
	const ULarchMoveLibrary* Library = GameInstance ? GameInstance->GetSubsystem<ULarchMoveLibrary>() : nullptr;
	if (FLarchMoveRow* Row = Library && Library->MoveTable ? Library->MoveTable->FindRow<FLarchMoveRow>(TEXT("Dash"), TEXT("ULarchMoveLibrary"), false) : nullptr)
	{
		Row->MaxRange = Distance;
		Row->ActiveTime = Seconds;
		Row->Speed = Distance / FMath::Max(Seconds, 0.05f);
	}
}

const FLarchMoveRow& ULarchMoveLibrary::Get(const UObject* WorldContextObject, FName RowName)
{
	const UWorld* World = WorldContextObject ? WorldContextObject->GetWorld() : nullptr;
	const UGameInstance* GameInstance = World ? World->GetGameInstance() : nullptr;
	const ULarchMoveLibrary* Library = GameInstance ? GameInstance->GetSubsystem<ULarchMoveLibrary>() : nullptr;
	if (const FLarchMoveRow* Row = Library && Library->MoveTable ? Library->MoveTable->FindRow<FLarchMoveRow>(RowName, TEXT("ULarchMoveLibrary"), false) : nullptr)
	{
		return *Row;
	}

	static const FLarchMoveRow Empty;
	static TSet<FName> AlreadySaid;
	if (Library && !AlreadySaid.Contains(RowName))
	{
		AlreadySaid.Add(RowName);
		UE_LOG(LogLarch, Error, TEXT("LarchMoves.csv has no row called %s."), *RowName.ToString());
	}
	return Empty;
}
