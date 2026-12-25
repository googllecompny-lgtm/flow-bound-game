#pragma once

#include "CoreMinimal.h"
#include "Abilities/GameplayAbilityTargetTypes.h"
#include "Engine/NetSerialization.h"
#include "SpikeTargetData.generated.h"

/**
 * What the owning player's machine sends to the server when a move needs a direction:
 * where the shot leaves the character and which way it goes (or, for the dash, only the direction).
 * It is a claim. The server checks it before using it.
 */
USTRUCT()
struct ARENASPIKE_API FSpikeTargetData_Aim : public FGameplayAbilityTargetData
{
	GENERATED_BODY()

	UPROPERTY()
	FVector_NetQuantize10 Origin = FVector::ZeroVector;

	UPROPERTY()
	FVector_NetQuantizeNormal Direction = FVector::ForwardVector;

	virtual UScriptStruct* GetScriptStruct() const override
	{
		return FSpikeTargetData_Aim::StaticStruct();
	}

	virtual FString ToString() const override
	{
		return TEXT("FSpikeTargetData_Aim");
	}

	bool NetSerialize(FArchive& Ar, class UPackageMap* Map, bool& bOutSuccess);
};

template<>
struct TStructOpsTypeTraits<FSpikeTargetData_Aim> : public TStructOpsTypeTraitsBase2<FSpikeTargetData_Aim>
{
	enum
	{
		WithNetSerializer = true
	};
};

/** What the server sends with the hit-reaction event: which way to slide, how far, and for how long. */
USTRUCT()
struct ARENASPIKE_API FSpikeTargetData_Pushback : public FGameplayAbilityTargetData
{
	GENERATED_BODY()

	UPROPERTY()
	FVector_NetQuantizeNormal Direction = FVector::ForwardVector;

	UPROPERTY()
	float Distance = 0.f;

	UPROPERTY()
	float Duration = 0.f;

	UPROPERTY()
	float StunTime = 0.f;

	virtual UScriptStruct* GetScriptStruct() const override
	{
		return FSpikeTargetData_Pushback::StaticStruct();
	}

	virtual FString ToString() const override
	{
		return TEXT("FSpikeTargetData_Pushback");
	}

	bool NetSerialize(FArchive& Ar, class UPackageMap* Map, bool& bOutSuccess);
};

template<>
struct TStructOpsTypeTraits<FSpikeTargetData_Pushback> : public TStructOpsTypeTraitsBase2<FSpikeTargetData_Pushback>
{
	enum
	{
		WithNetSerializer = true
	};
};

namespace SpikeTargetData
{
	/** Returns the first entry of the handle as the asked type, or nullptr if it is something else. */
	template <typename T>
	const T* GetFirst(const FGameplayAbilityTargetDataHandle& Handle)
	{
		const FGameplayAbilityTargetData* Data = Handle.Get(0);
		if (Data && Data->GetScriptStruct() == T::StaticStruct())
		{
			return static_cast<const T*>(Data);
		}
		return nullptr;
	}
}
