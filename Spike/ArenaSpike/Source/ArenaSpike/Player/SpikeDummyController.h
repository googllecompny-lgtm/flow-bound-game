#pragma once

#include "CoreMinimal.h"
#include "AIController.h"
#include "SpikeDummyController.generated.h"

/**
 * Controller for the practice dummy. It does nothing except ask for a PlayerState, because the
 * ability system lives there and bots must use the same code path as players.
 */
UCLASS()
class ARENASPIKE_API ASpikeDummyController : public AAIController
{
	GENERATED_BODY()

public:
	ASpikeDummyController();
};
