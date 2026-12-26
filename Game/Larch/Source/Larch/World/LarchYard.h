#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "LarchYard.generated.h"

class UBoxComponent;
class UInstancedStaticMeshComponent;

/** One thing standing somewhere, as the art's layout file lists it. */
struct FLarchPlacement
{
	FString Mesh;
	FTransform Place;
	/** Its size before scaling, for the box that stands in for it. Zero when the file does not say. */
	FVector Size = FVector::ZeroVector;
	bool bBlocks = false;
	bool bPlay = false;
	bool bFar = false;
};

/** The layout file, read and checked: Content/Data/Yard_01.json. See docs/game/ASSET-CONTRACT.md. */
struct LARCH_API FLarchYardLayout
{
	FVector2D Half = FVector2D(1800.0, 1300.0);
	/** How much the four corners are cut off, along both sides. 0: a plain rectangle. */
	double CornerCut = 0.0;
	FTransform Spawns[2];
	TArray<FLarchPlacement> Placements;

	/** False when the text is not a layout; OutProblem says why, and the layout holds usable defaults. */
	bool Parse(const FString& JsonText, FString& OutProblem);
	void SetDefaults();
};

/**
 * The place where the duel happens.
 *
 * The server spawns one and it is replicated, but nothing in it is: every machine reads the same
 * layout file. What characters can touch is a few boxes with fixed names (the floor, eight invisible
 * walls, the low blocks), made in the constructor, so that server and client agree on what somebody
 * stands on. Everything that is only there to be seen is built on each machine and touches nothing.
 */
UCLASS(NotPlaceable)
class LARCH_API ALarchYard : public AActor
{
	GENERATED_BODY()

public:
	ALarchYard();

	FVector GetSpawnLocation(int32 Side) const;
	FRotator GetSpawnRotation(int32 Side) const;
	static ALarchYard* Find(const UWorld* World);

protected:
	virtual void PostInitializeComponents() override;
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

private:
	static constexpr int32 MaxBlocks = 6;

	/** Something beside the yard that can get between the camera and the fighter. */
	struct FBeside
	{
		TWeakObjectPtr<UInstancedStaticMeshComponent> Instances;
		int32 Index = 0;
		FTransform Place;
		float Reach = 0.f;
		bool bHidden = false;
	};
	TArray<FBeside> Beside;

	void ReadLayout();
	void PlaceBoxes();
	void BuildLook();
	void BuildStandIns();
	UInstancedStaticMeshComponent* FindInstances(UStaticMesh* Mesh, bool bFar);

	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<UBoxComponent> Floor;
	UPROPERTY(VisibleAnywhere, Category = "Components")
	TArray<TObjectPtr<UBoxComponent>> Walls;
	UPROPERTY(VisibleAnywhere, Category = "Components")
	TArray<TObjectPtr<UBoxComponent>> Blocks;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> Instances;

	FLarchYardLayout Layout;
};
