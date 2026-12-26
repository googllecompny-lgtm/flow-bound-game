#pragma once

#include "CoreMinimal.h"
#include "GameplayEffect.h"
#include "LarchGameplayEffects.generated.h"

/** Instant. Adds the caller's Data.Damage number to the Damage meta attribute. */
UCLASS()
class LARCH_API ULarchGE_Damage : public UGameplayEffect
{
	GENERATED_BODY()

public:
	ULarchGE_Damage();
};

/** Instant. Adds the caller's Data.DashCost number to DashCharges. Pass a negative number to spend. */
UCLASS()
class LARCH_API ULarchGE_DashCost : public UGameplayEffect
{
	GENERATED_BODY()

public:
	ULarchGE_DashCost();
};

/** Never ends. Gives back dash charges and fills the charge for the triangle, ten times a second. */
UCLASS()
class LARCH_API ULarchGE_Regen : public UGameplayEffect
{
	GENERATED_BODY()

public:
	ULarchGE_Regen();
};
