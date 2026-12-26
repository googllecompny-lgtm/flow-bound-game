#include "World/LarchAssets.h"
#include "Animation/AnimSequence.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "Misc/PackageName.h"
#include "Sound/SoundBase.h"

namespace LarchAssets
{
	UObject* Find(const FString& Path, UClass* Class)
	{
		// Asking whether the package exists first keeps the log quiet: "not there" is normal before the import.
		if (!FPackageName::IsValidLongPackageName(Path, true) || !FPackageName::DoesPackageExist(Path))
		{
			return nullptr;
		}
		const FString ObjectPath = Path + TEXT(".") + FPackageName::GetShortName(Path);
		return StaticLoadObject(Class, nullptr, *ObjectPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
	}

	UStaticMesh* WorldMesh(const FString& Name) { return Find<UStaticMesh>(TEXT("/Game/Larch/World/Meshes/") + Name); }
	UStaticMesh* EffectMesh(const FString& Name) { return Find<UStaticMesh>(TEXT("/Game/VFX/Kit/Meshes/") + Name); }
	UMaterialInterface* WorldMaterial(const FString& Name) { return Find<UMaterialInterface>(TEXT("/Game/Larch/World/Materials/") + Name); }
	UMaterialInterface* Master(const FString& Name) { return Find<UMaterialInterface>(TEXT("/Game/Larch/Masters/") + Name); }
	USkeletalMesh* FighterMesh(const FString& Name) { return Find<USkeletalMesh>(TEXT("/Game/Larch/Fighter/Meshes/") + Name); }
	UAnimSequence* FighterClip(const FString& Name) { return Find<UAnimSequence>(TEXT("/Game/Larch/Fighter/Anims/") + Name); }
	USoundBase* Sound(const FString& Name) { return Find<USoundBase>(TEXT("/Game/Larch/Sound/") + Name); }

	UStaticMesh* BasicShape(const TCHAR* Name)
	{
		return LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Engine/BasicShapes/%s.%s"), Name, Name));
	}

	UMaterialInterface* BasicMaterial()
	{
		return LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	}
}

namespace LarchSides
{
	FLinearColor Colour(uint8 Side)
	{
		return FLinearColor::FromSRGBColor(Side == 0 ? FColor(0xD4, 0x47, 0x0E) : FColor(0x17, 0x3F, 0x85));
	}

	FLinearColor Glow(uint8 Side)
	{
		return FLinearColor::FromSRGBColor(Side == 0 ? FColor(0xFF, 0xB0, 0x5C) : FColor(0x62, 0xB0, 0xFF));
	}
}
