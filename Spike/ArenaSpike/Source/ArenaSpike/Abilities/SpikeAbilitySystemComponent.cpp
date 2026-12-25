#include "Abilities/SpikeAbilitySystemComponent.h"
#include "Engine/World.h"

void USpikeAbilitySystemComponent::AbilityInputPressed(ESpikeAbilityInputID InputID)
{
	const int32 ID = static_cast<int32>(InputID);
	const bool bWasActive = IsAbilityWithInputActive(ID);

	// Starts the ability, or tells an already running one that its button was pressed.
	AbilityLocalInputPressed(ID);

	const bool bStartedNow = !bWasActive && IsAbilityWithInputActive(ID);
	if (bStartedNow)
	{
		ClearInputBuffer();
	}
	else if (const UWorld* World = GetWorld())
	{
		// Remember the press and retry for a short while. The newest press wins.
		BufferedInputID = ID;
		BufferedInputTime = World->GetTimeSeconds();
	}
}

void USpikeAbilitySystemComponent::AbilityInputReleased(ESpikeAbilityInputID InputID)
{
	AbilityLocalInputReleased(static_cast<int32>(InputID));
}

void USpikeAbilitySystemComponent::ProcessInputBuffer()
{
	if (BufferedInputID == INDEX_NONE)
	{
		return;
	}

	const UWorld* World = GetWorld();
	if (!World || World->GetTimeSeconds() - BufferedInputTime > InputBufferSeconds)
	{
		ClearInputBuffer();
		return;
	}

	const FGameplayAbilitySpec* Spec = FindAbilitySpecFromInputID(BufferedInputID);
	if (!Spec)
	{
		ClearInputBuffer();
		return;
	}

	// Never restart a move that is still running; wait for it to end.
	if (!Spec->IsActive() && TryActivateAbility(Spec->Handle))
	{
		ClearInputBuffer();
	}
}

bool USpikeAbilitySystemComponent::IsAbilityWithInputActive(int32 InputID) const
{
	const FGameplayAbilitySpec* Spec = FindAbilitySpecFromInputID(InputID);
	return Spec && Spec->IsActive();
}

void USpikeAbilitySystemComponent::ClearInputBuffer()
{
	BufferedInputID = INDEX_NONE;
	BufferedInputTime = 0.0;
}
