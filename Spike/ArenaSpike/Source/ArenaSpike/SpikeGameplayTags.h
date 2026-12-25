#pragma once

#include "NativeGameplayTags.h"

/** Every gameplay tag the spike uses, declared in C++ so no tag table has to be edited in the editor. */
namespace SpikeTags
{
	// What an ability is. Used to cancel abilities by kind.
	ARENASPIKE_API UE_DECLARE_GAMEPLAY_TAG_EXTERN(Ability_Attack);
	ARENASPIKE_API UE_DECLARE_GAMEPLAY_TAG_EXTERN(Ability_Dash);
	ARENASPIKE_API UE_DECLARE_GAMEPLAY_TAG_EXTERN(Ability_HitReact);

	// What the character is doing. The movement component reads State_Stunned.
	ARENASPIKE_API UE_DECLARE_GAMEPLAY_TAG_EXTERN(State_Attacking);
	ARENASPIKE_API UE_DECLARE_GAMEPLAY_TAG_EXTERN(State_Dashing);
	ARENASPIKE_API UE_DECLARE_GAMEPLAY_TAG_EXTERN(State_Stunned);

	// Numbers handed to a gameplay effect at the moment it is applied.
	ARENASPIKE_API UE_DECLARE_GAMEPLAY_TAG_EXTERN(Data_Damage);
	ARENASPIKE_API UE_DECLARE_GAMEPLAY_TAG_EXTERN(Data_EnergyCost);

	// Sent by the server to the character that was hit.
	ARENASPIKE_API UE_DECLARE_GAMEPLAY_TAG_EXTERN(Event_HitReact);

	// One cue per hit. No cue asset exists yet, so this plays nothing until one is made.
	ARENASPIKE_API UE_DECLARE_GAMEPLAY_TAG_EXTERN(GameplayCue_Hit_Impact);
}
