#pragma once

#include "CoreMinimal.h"
#include "AbilitySystemComponent.h"
#include "SpikeTypes.h"
#include "SpikeAbilitySystemComponent.generated.h"

/**
 * The project's ability system component. It lives on the PlayerState.
 * Adds two things to the engine's version: the bridge from buttons to abilities, and a short input buffer.
 */
UCLASS()
class ARENASPIKE_API USpikeAbilitySystemComponent : public UAbilitySystemComponent
{
	GENERATED_BODY()

public:
	/** Call when the button for an ability goes down on the owning player's machine. */
	void AbilityInputPressed(ESpikeAbilityInputID InputID);

	/** Call when that button comes back up. The server hears it only from an ability that asks; see ESpikeAbilityInputID. */
	void AbilityInputReleased(ESpikeAbilityInputID InputID);

	/**
	 * Call once a frame on the owning player's machine. A press that could not start its ability
	 * (for example during another move's recovery) is remembered for a moment and tried again here.
	 */
	void ProcessInputBuffer();

	/**
	 * Server-side busy times, one per group of abilities (all attacks are one group, the dash another).
	 * A remote player's machine finishes a move a little before the server does, so the server cannot
	 * simply refuse while its own copy is still running. Instead it remembers when a group was last
	 * used and for how long that use keeps the group busy, and refuses only what arrives too early.
	 */
	void NoteGroupUse(const FGameplayTag& Group, float BusySeconds);
	bool IsGroupBusy(const FGameplayTag& Group, float ToleranceSeconds) const;
	void ClearGroupUse(const FGameplayTag& Group);

	/** How long a press is remembered. */
	UPROPERTY(EditDefaultsOnly, Category = "Input")
	float InputBufferSeconds = 0.18f;

	/** Server only: true once the starting abilities and effects have been given to this component. */
	bool bStartupGranted = false;

private:
	bool IsAbilityWithInputActive(int32 InputID) const;
	void ClearInputBuffer();

	int32 BufferedInputID = INDEX_NONE;
	double BufferedInputTime = 0.0;

	struct FGroupUse
	{
		double Time = 0.0;
		float BusySeconds = 0.f;
	};
	TMap<FGameplayTag, FGroupUse> GroupUses;
};
