#include "World/LarchMenuScene.h"
#include "Animation/LarchAnimInstance.h"
#include "Camera/CameraComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "World/LarchAssets.h"

namespace
{
	// The camera looks along -Y with the sun behind it, so +X is to the right in the picture. The menu covers the left part.
	const FVector FigurePlace[2] = { FVector(210.0, 20.0, 0.0), FVector(352.0, -200.0, 0.0) };
	const float FigureYaw[2] = { 82.f, 116.f };
}

ALarchMenuScene::ALarchMenuScene()
{
	PrimaryActorTick.bCanEverTick = true;
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	Camera->SetupAttachment(GetRootComponent());
	Camera->SetFieldOfView(38.f);
	for (int32 Figure = 0; Figure < 2; ++Figure)
	{
		USkeletalMeshComponent* Body = CreateDefaultSubobject<USkeletalMeshComponent>(*FString::Printf(TEXT("Figure%d"), Figure));
		Body->SetupAttachment(GetRootComponent());
		Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Body->SetLightingChannels(true, true, false);
		Body->SetRelativeLocationAndRotation(FigurePlace[Figure], FRotator(0.f, FigureYaw[Figure] - 90.f, 0.f));
		Figures.Add(Body);
	}
	for (int32 Index = 0; Index < 2 * LarchNumbers::PiecesPerFighter; ++Index)
	{
		UStaticMeshComponent* Piece = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("Piece%d"), Index));
		Piece->SetupAttachment(GetRootComponent());
		Piece->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Piece->SetLightingChannels(true, true, false);
		Pieces.Add(Piece);
	}
}

void ALarchMenuScene::BeginPlay()
{
	Super::BeginPlay();
	SetElement(0, Elements[0]);
	SetElement(1, Elements[1]);
}

void ALarchMenuScene::SetElement(int32 Figure, ELarchElement Element)
{
	if (!Figures.IsValidIndex(Figure))
	{
		return;
	}
	Elements[Figure] = Element;
	USkeletalMeshComponent* Body = Figures[Figure];
	if (USkeletalMesh* Outfit = LarchAssets::FighterMesh(Element == ELarchElement::Burr ? TEXT("SK_Fighter_A") : TEXT("SK_Fighter_B")))
	{
		Body->EmptyOverrideMaterials();
		Body->SetSkeletalMeshAsset(Outfit);
		Body->SetAnimationMode(EAnimationMode::AnimationBlueprint);
		Body->SetAnimInstanceClass(ULarchAnimInstance::StaticClass());
		const TArray<FName> Slots = Body->GetMaterialSlotNames();
		for (int32 Index = 0; Index < Slots.Num(); ++Index)
		{
			UMaterialInstanceDynamic* Cloth = Slots[Index].ToString().EndsWith(TEXT("_Side")) ? Body->CreateDynamicMaterialInstance(Index) : nullptr;
			if (Cloth)
			{
				Cloth->SetVectorParameterValue(TEXT("Tint"), LarchSides::Colour(static_cast<uint8>(Figure)));
			}
		}
	}
	for (int32 Slot = 0; Slot < LarchNumbers::PiecesPerFighter; ++Slot)
	{
		UStaticMeshComponent* Piece = Pieces[Figure * LarchNumbers::PiecesPerFighter + Slot];
		UStaticMesh* Mesh = LarchAssets::WorldMesh(Element == ELarchElement::Burr ? TEXT("SM_Piece_Burr") : TEXT("SM_Piece_Coal"));
		Piece->EmptyOverrideMaterials();
		Piece->SetStaticMesh(Mesh ? Mesh : LarchAssets::BasicShape(TEXT("Sphere")));
		Piece->SetRelativeScale3D(FVector(Mesh ? 1.f : 0.3f));
		if (UMaterialInstanceDynamic* Look = Piece->CreateDynamicMaterialInstance(0))
		{
			Look->SetVectorParameterValue(TEXT("GlowColor"), LarchSides::Glow(static_cast<uint8>(Figure)));
			Look->SetVectorParameterValue(TEXT("Color"), LarchSides::Colour(static_cast<uint8>(Figure)) * 0.4f);
			Look->SetScalarParameterValue(TEXT("Glow"), 1.6f);
		}
	}
}

void ALarchMenuScene::PlacePieces(int32 Figure)
{
	const float Now = GetWorld()->GetTimeSeconds();
	for (int32 Slot = 0; Slot < LarchNumbers::PiecesPerFighter; ++Slot)
	{
		UStaticMeshComponent* Piece = Pieces[Figure * LarchNumbers::PiecesPerFighter + Slot];
		const float Yaw = Slot * 120.f + Now * 28.f + Figure * 40.f;
		Piece->SetRelativeLocationAndRotation(FigurePlace[Figure] + FRotator(0.f, Yaw, 0.f).Vector() * 72.0 + FVector(0.0, 0.0, 92.0 + 5.0 * FMath::Sin(Now * 1.3f + Slot * 2.f)),
			FRotator(Now * 11.f, Now * 23.f + Slot * 70.f, 0.f));
	}
}

void ALarchMenuScene::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	PlacePieces(0);
	PlacePieces(1);
	// A slow drift, never the same twice. The figures stand to the right, the menu to the left.
	const float Now = GetWorld()->GetTimeSeconds();
	const FVector Eye(130.0 + 30.0 * FMath::Sin(Now * 0.11f), 660.0 + 20.0 * FMath::Sin(Now * 0.07f), 128.0 + 9.0 * FMath::Sin(Now * 0.13f));
	const FVector LookAt(140.0, -120.0, 104.0);
	Camera->SetRelativeLocationAndRotation(Eye, (LookAt - Eye).Rotation());
}
