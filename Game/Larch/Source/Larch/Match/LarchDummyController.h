#pragma once

#include "CoreMinimal.h"
#include "AIController.h"
#include "LarchDummyController.generated.h"

/** Controls the training dummy: it does nothing, but it has a PlayerState and so an ability system. */
UCLASS()
class LARCH_API ALarchDummyController : public AAIController
{
	GENERATED_BODY()

public:
	ALarchDummyController() { bWantsPlayerState = true; }
};
