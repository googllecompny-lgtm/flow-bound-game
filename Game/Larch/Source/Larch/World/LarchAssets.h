#pragma once

#include "CoreMinimal.h"

class UAnimSequence;
class UMaterialInterface;
class UObject;
class USkeletalMesh;
class USoundBase;
class UStaticMesh;
class UTexture2D;

/**
 * Finds the imported art by name (docs/game/ASSET-CONTRACT.md). The project has no Blueprint that
 * could hold references, and it must run before any art has been imported, so everything is looked
 * up by path and everything may be missing. Whoever asks keeps the result in a UPROPERTY.
 */
namespace LarchAssets
{
	/** The asset, or nullptr without a word in the log when there is none. Path like "/Game/Larch/World/Meshes/SM_Piece_Burr". */
	LARCH_API UObject* Find(const FString& Path, UClass* Class);

	template <typename T>
	T* Find(const FString& Path)
	{
		return static_cast<T*>(Find(Path, T::StaticClass()));
	}

	LARCH_API UStaticMesh* WorldMesh(const FString& Name);
	LARCH_API UStaticMesh* EffectMesh(const FString& Name);
	LARCH_API UMaterialInterface* WorldMaterial(const FString& Name);
	/** One of the parent materials the import script makes, for example "M_Larch_Mark". */
	LARCH_API UMaterialInterface* Master(const FString& Name);
	LARCH_API USkeletalMesh* FighterMesh(const FString& Name);
	LARCH_API UAnimSequence* FighterClip(const FString& Name);
	LARCH_API USoundBase* Sound(const FString& Name);

	/** Engine shapes, for whatever has no art yet. Name: "Cube", "Sphere", "Cylinder", "Cone", "Plane". */
	LARCH_API UStaticMesh* BasicShape(const TCHAR* Name);
	LARCH_API UMaterialInterface* BasicMaterial();
}

/** The two sides of a duel. Colour says whose something is; the shape of the marks says it again. */
namespace LarchSides
{
	/** The colour on cloth and on the marks. */
	LARCH_API FLinearColor Colour(uint8 Side);
	/** The lighter one that glows on dark pieces and in the interface. */
	LARCH_API FLinearColor Glow(uint8 Side);
}
