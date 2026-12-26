#pragma once

#include "NativeGameplayTags.h"

/** Every gameplay tag, declared in C++ so no tag table has to be edited in the editor. */
namespace LarchTags
{
	// What an ability is. Used to cancel abilities by kind.
	LARCH_API UE_DECLARE_GAMEPLAY_TAG_EXTERN(Ability_Attack);
	LARCH_API UE_DECLARE_GAMEPLAY_TAG_EXTERN(Ability_Dash);
	LARCH_API UE_DECLARE_GAMEPLAY_TAG_EXTERN(Ability_Guard);
	LARCH_API UE_DECLARE_GAMEPLAY_TAG_EXTERN(Ability_Call);
	LARCH_API UE_DECLARE_GAMEPLAY_TAG_EXTERN(Ability_HitReact);

	// What the character is doing. The movement component reads Stunned, Guarding, Rooted, Slowed and Frozen.
	LARCH_API UE_DECLARE_GAMEPLAY_TAG_EXTERN(State_Attacking);
	LARCH_API UE_DECLARE_GAMEPLAY_TAG_EXTERN(State_Dashing);
	LARCH_API UE_DECLARE_GAMEPLAY_TAG_EXTERN(State_Guarding);
	LARCH_API UE_DECLARE_GAMEPLAY_TAG_EXTERN(State_Rooted);
	/** In the middle of a throw, a call or a shape: light hits hurt, but do not stop it. */
	LARCH_API UE_DECLARE_GAMEPLAY_TAG_EXTERN(State_Committed);
	LARCH_API UE_DECLARE_GAMEPLAY_TAG_EXTERN(State_Slowed);
	LARCH_API UE_DECLARE_GAMEPLAY_TAG_EXTERN(State_Stunned);
	LARCH_API UE_DECLARE_GAMEPLAY_TAG_EXTERN(State_KnockedOut);
	/** Before a round starts and after it ends: look around, but do nothing. */
	LARCH_API UE_DECLARE_GAMEPLAY_TAG_EXTERN(State_Frozen);

	// Numbers handed to a gameplay effect at the moment it is applied.
	LARCH_API UE_DECLARE_GAMEPLAY_TAG_EXTERN(Data_Damage);
	LARCH_API UE_DECLARE_GAMEPLAY_TAG_EXTERN(Data_DashCost);

	// Sent by the server to the character that was hit.
	LARCH_API UE_DECLARE_GAMEPLAY_TAG_EXTERN(Event_HitReact);
}
