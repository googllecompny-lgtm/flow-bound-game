#include "Abilities/LarchAbilitySystemComponent.h"
#include "Engine/World.h"

void ULarchAbilitySystemComponent::AbilityInputPressed(ELarchAbilityInputID InputID)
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
	else if (const UWorld* World = InputID != ELarchAbilityInputID::Guard ? GetWorld() : nullptr)
	{
		// Never the guard: its button may be up again before it is tried again, and only letting go ends it.
		// Whoever holds the button asks again by themselves (ALarchCharacter::Tick).
		//
		// Remember the press and retry for a short while. The newest press wins.
		BufferedInputID = ID;
		BufferedInputTime = World->GetTimeSeconds();
	}
}

void ULarchAbilitySystemComponent::AbilityInputReleased(ELarchAbilityInputID InputID)
{
	AbilityLocalInputReleased(static_cast<int32>(InputID));
}

void ULarchAbilitySystemComponent::ProcessInputBuffer()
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
	const int32 ID = BufferedInputID;
	const bool bButtonIsDown = Spec->InputPressed;
	if (!Spec->IsActive() && TryActivateAbility(Spec->Handle))
	{
		ClearInputBuffer();
		if (!bButtonIsDown)
		{
			AbilityLocalInputReleased(ID); // it was only tapped, and let go before the move began
		}
	}
}

void ULarchAbilitySystemComponent::NoteGroupUse(const FGameplayTag& Group, float BusySeconds)
{
	const UWorld* World = GetWorld();
	if (!World || !Group.IsValid())
	{
		return;
	}

	FGroupUse& Use = GroupUses.FindOrAdd(Group);
	Use.Time = World->GetTimeSeconds();
	Use.BusySeconds = BusySeconds;
}

bool ULarchAbilitySystemComponent::IsGroupBusy(const FGameplayTag& Group, float ToleranceSeconds) const
{
	const UWorld* World = GetWorld();
	const FGroupUse* Use = Group.IsValid() ? GroupUses.Find(Group) : nullptr;
	if (!World || !Use)
	{
		return false;
	}

	const float RequiredGap = Use->BusySeconds - ToleranceSeconds;
	return RequiredGap > 0.f && World->GetTimeSeconds() - Use->Time < RequiredGap;
}

void ULarchAbilitySystemComponent::ClearGroupUse(const FGameplayTag& Group)
{
	GroupUses.Remove(Group);
}

bool ULarchAbilitySystemComponent::IsAbilityWithInputActive(int32 InputID) const
{
	const FGameplayAbilitySpec* Spec = FindAbilitySpecFromInputID(InputID);
	return Spec && Spec->IsActive();
}

void ULarchAbilitySystemComponent::ClearInputBuffer()
{
	BufferedInputID = INDEX_NONE;
	BufferedInputTime = 0.0;
}
