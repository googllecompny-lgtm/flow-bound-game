#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "LarchTypes.h"
#include "LarchMenuScene.generated.h"

class UCameraComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;

/** What stands behind the main menu: two fighters in the yard with their pieces, and a slow camera. */
UCLASS(NotPlaceable, Transient)
class LARCH_API ALarchMenuScene : public AActor
{
	GENERATED_BODY()

public:
	ALarchMenuScene();
	virtual void Tick(float DeltaSeconds) override;

	/** The element chosen in the menu, so that the picture shows it. */
	void SetElement(int32 Figure, ELarchElement Element);

protected:
	virtual void BeginPlay() override;

private:
	void PlacePieces(int32 Figure);

	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<UCameraComponent> Camera;
	UPROPERTY(VisibleAnywhere, Category = "Components")
	TArray<TObjectPtr<USkeletalMeshComponent>> Figures;
	UPROPERTY(VisibleAnywhere, Category = "Components")
	TArray<TObjectPtr<UStaticMeshComponent>> Pieces;

	ELarchElement Elements[2] = { ELarchElement::Burr, ELarchElement::Coal };
};
