#include "World/LarchYard.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Larch.h"
#include "LarchTypes.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "World/LarchAssets.h"
#include "World/LarchSky.h"

// ------------------------------------------------------------------------------------------------
// The layout file
// ------------------------------------------------------------------------------------------------

void FLarchYardLayout::SetDefaults()
{
	Half = FVector2D(1800.0, 1300.0);
	CornerCut = 0.0;
	Spawns[0] = FTransform(FRotator(0.f, 0.f, 0.f), FVector(-1300.0, 0.0, 0.0));
	Spawns[1] = FTransform(FRotator(0.f, 180.f, 0.f), FVector(1300.0, 0.0, 0.0));
	Placements.Reset();
	// Two low blocks, one near each fighter's right hand.
	for (const double Sign : { -1.0, 1.0 })
	{
		FLarchPlacement Block;
		Block.Mesh = TEXT("SM_Yard_Block");
		Block.Size = FVector(300.0, 120.0, 90.0);
		Block.Place = FTransform(FRotator(0.f, 90.f + 12.f, 0.f), FVector(420.0 * Sign, -430.0 * Sign, 0.0));
		Block.bBlocks = true;
		Block.bPlay = true;
		Placements.Add(Block);
	}
}

bool FLarchYardLayout::Parse(const FString& JsonText, FString& OutProblem)
{
	SetDefaults();
	TSharedPtr<FJsonObject> Root;
	if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(JsonText), Root) || !Root.IsValid())
	{
		OutProblem = TEXT("it is not valid JSON");
		return false;
	}
	FString Schema;
	double Version = 0.0;
	Root->TryGetStringField(TEXT("Schema"), Schema);
	Root->TryGetNumberField(TEXT("Version"), Version);
	if (Schema != TEXT("larch-yard") || Version != 1.0)
	{
		OutProblem = TEXT("it is not a larch-yard file of version 1");
		return false;
	}

	auto Number = [](const FJsonObject& Row, const TCHAR* Name, double Otherwise)
	{
		double Value = Otherwise;
		Row.TryGetNumberField(Name, Value);
		return FMath::IsFinite(Value) ? Value : Otherwise;
	};
	auto Place = [&Number](const FJsonObject& Row)
	{
		return FTransform(FRotator(Number(Row, TEXT("Pitch"), 0.0), Number(Row, TEXT("Yaw"), 0.0), Number(Row, TEXT("Roll"), 0.0)),
			FVector(Number(Row, TEXT("X"), 0.0), Number(Row, TEXT("Y"), 0.0), Number(Row, TEXT("Z"), 0.0)), FVector(FMath::Max(Number(Row, TEXT("Scale"), 1.0), 0.01)));
	};

	Half.X = FMath::Clamp(Number(*Root, TEXT("HalfX"), Half.X), 600.0, 10000.0);
	Half.Y = FMath::Clamp(Number(*Root, TEXT("HalfY"), Half.Y), 600.0, 10000.0);
	CornerCut = FMath::Clamp(Number(*Root, TEXT("CornerCut"), 0.0), 0.0, Half.GetMin());
	const TArray<TSharedPtr<FJsonValue>>* Rows = nullptr;
	if (Root->TryGetArrayField(TEXT("Spawns"), Rows) && Rows->Num() >= 2)
	{
		for (int32 Side = 0; Side < 2; ++Side)
		{
			if (const TSharedPtr<FJsonObject> Row = (*Rows)[Side]->AsObject())
			{
				Spawns[Side] = Place(*Row);
				Spawns[Side].SetScale3D(FVector::OneVector);
			}
		}
	}
	if (!Root->TryGetArrayField(TEXT("Placements"), Rows) || Rows->IsEmpty())
	{
		OutProblem = TEXT("it lists no placements");
		return false;
	}
	Placements.Reset(Rows->Num());
	for (const TSharedPtr<FJsonValue>& Value : *Rows)
	{
		const TSharedPtr<FJsonObject> Row = Value.IsValid() ? Value->AsObject() : nullptr;
		FLarchPlacement One;
		if (!Row.IsValid() || !Row->TryGetStringField(TEXT("Mesh"), One.Mesh))
		{
			continue;
		}
		One.Place = Place(*Row);
		Row->TryGetBoolField(TEXT("Blocks"), One.bBlocks);
		FString Group;
		Row->TryGetStringField(TEXT("Group"), Group);
		One.bPlay = Group == TEXT("Play");
		One.bFar = Group == TEXT("Far");
		const TArray<TSharedPtr<FJsonValue>>* Size = nullptr;
		if (Row->TryGetArrayField(TEXT("Size"), Size) && Size->Num() == 3)
		{
			One.Size = FVector((*Size)[0]->AsNumber(), (*Size)[1]->AsNumber(), (*Size)[2]->AsNumber());
		}
		Placements.Add(MoveTemp(One));
	}
	return true;
}

// ------------------------------------------------------------------------------------------------
// The actor
// ------------------------------------------------------------------------------------------------

ALarchYard::ALarchYard()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	bAlwaysRelevant = true;
	NetDormancy = DORM_DormantAll;
	SetReplicatingMovement(false);
	SetCanBeDamaged(false);
	NetPriority = 64.f; // before the characters that will stand on it

	auto MakeBox = [this](const FName Name)
	{
		UBoxComponent* Box = CreateDefaultSubobject<UBoxComponent>(Name);
		Box->SetMobility(EComponentMobility::Static);
		Box->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
		Box->SetCollisionObjectType(ECC_WorldStatic);
		Box->SetCollisionResponseToAllChannels(ECR_Block);
		Box->SetGenerateOverlapEvents(false);
		Box->SetCanEverAffectNavigation(false);
		return Box;
	};
	Floor = MakeBox(TEXT("Floor"));
	Floor->InitBoxExtent(FVector(20000.0, 20000.0, 100.0));
	SetRootComponent(Floor);
	for (int32 Index = 0; Index < 8; ++Index) // four sides, four cut corners
	{
		UBoxComponent* Wall = MakeBox(*FString::Printf(TEXT("Wall%d"), Index));
		Wall->SetupAttachment(Floor);
		// Only bodies stop at the edge of the yard. Shots, pieces, aim and camera pass.
		Wall->SetCollisionObjectType(ECC_Destructible);
		Wall->SetCollisionResponseToAllChannels(ECR_Ignore);
		Wall->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
		Walls.Add(Wall);
	}
	for (int32 Index = 0; Index < MaxBlocks; ++Index)
	{
		UBoxComponent* Block = MakeBox(*FString::Printf(TEXT("Block%d"), Index));
		Block->SetupAttachment(Floor);
		Blocks.Add(Block);
	}
	Layout.SetDefaults();
}

ALarchYard* ALarchYard::Find(const UWorld* World)
{
	const TActorIterator<ALarchYard> It(World);
	return It ? *It : nullptr;
}

void ALarchYard::ReadLayout()
{
	const FString Path = FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Data"), TEXT("Yard_01.json"));
	FString Text;
	FString Problem = TEXT("it could not be read");
	if (!FFileHelper::LoadFileToString(Text, *Path) || !Layout.Parse(Text, Problem))
	{
		UE_LOG(LogLarch, Warning, TEXT("The yard file %s cannot be used: %s. Playing on a bare yard."), *Path, *Problem);
	}
}

void ALarchYard::PostInitializeComponents()
{
	Super::PostInitializeComponents();
	if (GetWorld() && GetWorld()->IsGameWorld())
	{
		// Early, on every machine: the first character is placed before BeginPlay.
		ReadLayout();
		PlaceBoxes();
	}
}

void ALarchYard::PlaceBoxes()
{
	// The boxes are static, so they leave the world while they are moved and sized.
	auto SetBox = [this](UBoxComponent* Box, const FVector& Centre, const FRotator& Rotation, const FVector& Extent)
	{
		const bool bWasIn = Box->IsRegistered();
		if (bWasIn) { Box->UnregisterComponent(); }
		if (Box == Floor)
		{
			Box->SetWorldLocationAndRotation(Centre, Rotation);
		}
		else
		{
			// The floor's middle is a metre under the ground.
			Box->SetRelativeLocationAndRotation(Centre + FVector(0.0, 0.0, 100.0), Rotation);
		}
		Box->SetBoxExtent(Extent, false);
		if (bWasIn) { Box->RegisterComponent(); }
	};
	SetBox(Floor, FVector(0.0, 0.0, -100.0), FRotator::ZeroRotator, FVector(20000.0, 20000.0, 100.0));

	const FVector2D Half = Layout.Half;
	constexpr double Thick = 100.0, High = 1000.0;
	SetBox(Walls[0], FVector(Half.X + Thick, 0.0, High), FRotator::ZeroRotator, FVector(Thick, Half.Y + 2.0 * Thick, High));
	SetBox(Walls[1], FVector(-Half.X - Thick, 0.0, High), FRotator::ZeroRotator, FVector(Thick, Half.Y + 2.0 * Thick, High));
	SetBox(Walls[2], FVector(0.0, Half.Y + Thick, High), FRotator::ZeroRotator, FVector(Half.X + 2.0 * Thick, Thick, High));
	SetBox(Walls[3], FVector(0.0, -Half.Y - Thick, High), FRotator::ZeroRotator, FVector(Half.X + 2.0 * Thick, Thick, High));

	for (int32 Corner = 0; Corner < 4; ++Corner)
	{
		// The middle of the cut edge, and from there outwards.
		const FVector Sign(Corner & 1 ? 1.0 : -1.0, Corner & 2 ? 1.0 : -1.0, 0.0);
		const FVector Out = Sign.GetSafeNormal();
		const FVector Edge(Sign.X * (Half.X - Layout.CornerCut * 0.5), Sign.Y * (Half.Y - Layout.CornerCut * 0.5), High);
		SetBox(Walls[4 + Corner], Edge + Out * Thick, Out.Rotation(), FVector(Thick, Layout.CornerCut * UE_INV_SQRT_2 + Thick, High));
	}

	int32 Used = 0;
	for (const FLarchPlacement& One : Layout.Placements)
	{
		// Only what is made to stand on or hide behind. The ground itself is the floor's box, and the kerb lies behind the walls.
		const bool bIsBlock = One.bPlay && One.bBlocks && One.Size.Z > 60.0 && One.Size.X < 1000.0 && One.Size.Y < 1000.0;
		if (Used < Blocks.Num() && bIsBlock)
		{
			const FVector Extent = One.Size * One.Place.GetScale3D() * 0.5;
			SetBox(Blocks[Used], One.Place.GetLocation() + FVector(0.0, 0.0, Extent.Z), One.Place.Rotator(), Extent);
			++Used;
		}
	}
	for (; Used < Blocks.Num(); ++Used)
	{
		SetBox(Blocks[Used], FVector(0.0, 0.0, -400.0), FRotator::ZeroRotator, FVector(1.0)); // not needed: under the ground
	}
}

void ALarchYard::BeginPlay()
{
	Super::BeginPlay();
	if (GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	BuildLook();
	FActorSpawnParameters Parameters;
	Parameters.ObjectFlags |= RF_Transient;
	GetWorld()->SpawnActor<ALarchSky>(Parameters);
}

UInstancedStaticMeshComponent* ALarchYard::FindInstances(UStaticMesh* Mesh, bool bFar)
{
	for (UInstancedStaticMeshComponent* Existing : Instances)
	{
		if (Existing && Existing->GetStaticMesh() == Mesh && Existing->CastShadow != bFar)
		{
			return Existing;
		}
	}
	UInstancedStaticMeshComponent* New = NewObject<UInstancedStaticMeshComponent>(this);
	New->SetMobility(EComponentMobility::Movable);
	New->SetStaticMesh(Mesh);
	New->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	New->SetGenerateOverlapEvents(false);
	New->SetCanEverAffectNavigation(false);
	New->SetCastShadow(!bFar);
	New->RegisterComponent();
	Instances.Add(New);
	return New;
}

void ALarchYard::BuildLook()
{
	int32 Shown = 0;
	TSet<FString> Missing;
	for (const FLarchPlacement& One : Layout.Placements)
	{
		if (UStaticMesh* Mesh = LarchAssets::WorldMesh(One.Mesh))
		{
			UInstancedStaticMeshComponent* Group = FindInstances(Mesh, One.bFar);
			const int32 Index = Group->AddInstance(One.Place, true);
			++Shown;
			if (!One.bFar && !One.bPlay && One.Size.Z * One.Place.GetScale3D().Z > 50.0)
			{
				Beside.Add({ Group, Index, One.Place, static_cast<float>(One.Size.Size2D() * 0.5 * One.Place.GetScale3D().X), false });
			}
		}
		else
		{
			Missing.Add(One.Mesh);
		}
	}
	UE_LOG(LogLarch, Log, TEXT("Yard: %d of %d things shown, %d meshes not imported."), Shown, Layout.Placements.Num(), Missing.Num());
	if (Missing.Contains(TEXT("SM_Yard_Ground")) || Shown == 0)
	{
		BuildStandIns();
	}
}

void ALarchYard::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const APlayerController* Player = GetNetMode() != NM_DedicatedServer ? GetWorld()->GetFirstPlayerController() : nullptr;
	const APawn* Fighter = Player ? Player->GetPawn() : nullptr;
	if (!Fighter || !Player->PlayerCameraManager)
	{
		return;
	}
	// Whoever stands with the back to the edge has the camera outside the yard, among posts and canvas.
	// What stands between the camera and the fighter goes away for as long as it does.
	const FVector Eye = Player->PlayerCameraManager->GetCameraLocation();
	const FVector2D From(Eye), To(Fighter->GetActorLocation());
	const bool bOutside = FMath::Abs(Eye.X) > Layout.Half.X - 60.0 || FMath::Abs(Eye.Y) > Layout.Half.Y - 60.0
		|| FMath::Abs(Eye.X) + FMath::Abs(Eye.Y) > Layout.Half.X + Layout.Half.Y - Layout.CornerCut - 80.0;
	for (FBeside& One : Beside)
	{
		const FVector2D Place(One.Place.GetLocation());
		const bool bHide = bOutside && FVector2D::Distance(FMath::ClosestPointOnSegment2D(Place, From, To), Place) < One.Reach + 45.0;
		if (bHide != One.bHidden && One.Instances.IsValid())
		{
			One.bHidden = bHide;
			FTransform Shown = One.Place;
			if (bHide)
			{
				Shown.SetScale3D(FVector(0.001));
			}
			One.Instances->UpdateInstanceTransform(One.Index, Shown, true, true, true);
		}
	}
}

void ALarchYard::BuildStandIns()
{
	auto Add = [this](const TCHAR* Shape, const FTransform& Place, const FLinearColor& Colour)
	{
		UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(this);
		Part->SetMobility(EComponentMobility::Movable);
		Part->SetStaticMesh(LarchAssets::BasicShape(Shape));
		Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Part->SetWorldTransform(Place);
		Part->RegisterComponent();
		if (UMaterialInstanceDynamic* Look = Part->CreateDynamicMaterialInstance(0))
		{
			Look->SetVectorParameterValue(TEXT("Color"), Colour);
		}
	};
	const FLinearColor Clay(0.60f, 0.52f, 0.42f);
	const FLinearColor Stone(0.42f, 0.40f, 0.37f);
	const FLinearColor Iron(0.10f, 0.09f, 0.09f);
	Add(TEXT("Cube"), FTransform(FRotator::ZeroRotator, FVector(0.0, 0.0, -50.0), FVector(400.0, 400.0, 1.0)), Clay);
	const FVector2D Half = Layout.Half;
	for (const double Sign : { -1.0, 1.0 })
	{
		Add(TEXT("Cube"), FTransform(FRotator::ZeroRotator, FVector(0.0, Sign * (Half.Y + 20.0), 12.0), FVector(Half.X / 50.0, 0.4, 0.24)), Stone);
		Add(TEXT("Cube"), FTransform(FRotator::ZeroRotator, FVector(Sign * (Half.X + 20.0), 0.0, 12.0), FVector(0.4, Half.Y / 50.0, 0.24)), Stone);
	}
	for (double X = -1600.0; X <= 1600.0; X += 400.0)
	{
		Add(TEXT("Cube"), FTransform(FRotator::ZeroRotator, FVector(X, 0.0, 0.2), FVector(0.05, Half.Y / 50.0, 0.01)), Iron);
	}
	for (const FLarchPlacement& One : Layout.Placements)
	{
		if (One.bPlay && One.bBlocks && One.Size.GetMin() > 1.0)
		{
			Add(TEXT("Cube"), FTransform(One.Place.Rotator(), One.Place.GetLocation() + FVector(0.0, 0.0, One.Size.Z * 0.5), One.Size / 100.0), Stone);
		}
	}
}

FVector ALarchYard::GetSpawnLocation(int32 Side) const
{
	return Layout.Spawns[FMath::Clamp(Side, 0, 1)].GetLocation() + FVector(0.0, 0.0, LarchNumbers::CapsuleHalfHeight + 2.0);
}

FRotator ALarchYard::GetSpawnRotation(int32 Side) const
{
	return FRotator(0.f, Layout.Spawns[FMath::Clamp(Side, 0, 1)].Rotator().Yaw, 0.f);
}
