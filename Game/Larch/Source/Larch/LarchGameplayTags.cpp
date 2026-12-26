#include "LarchGameplayTags.h"

namespace LarchTags
{
	UE_DEFINE_GAMEPLAY_TAG(Ability_Attack, "Ability.Attack");
	UE_DEFINE_GAMEPLAY_TAG(Ability_Dash, "Ability.Dash");
	UE_DEFINE_GAMEPLAY_TAG(Ability_Guard, "Ability.Guard");
	UE_DEFINE_GAMEPLAY_TAG(Ability_Call, "Ability.Call");
	UE_DEFINE_GAMEPLAY_TAG(Ability_HitReact, "Ability.HitReact");

	UE_DEFINE_GAMEPLAY_TAG(State_Attacking, "State.Attacking");
	UE_DEFINE_GAMEPLAY_TAG(State_Dashing, "State.Dashing");
	UE_DEFINE_GAMEPLAY_TAG(State_Guarding, "State.Guarding");
	UE_DEFINE_GAMEPLAY_TAG(State_Rooted, "State.Rooted");
	UE_DEFINE_GAMEPLAY_TAG(State_Committed, "State.Committed");
	UE_DEFINE_GAMEPLAY_TAG(State_Slowed, "State.Slowed");
	UE_DEFINE_GAMEPLAY_TAG(State_Stunned, "State.Stunned");
	UE_DEFINE_GAMEPLAY_TAG(State_KnockedOut, "State.KnockedOut");
	UE_DEFINE_GAMEPLAY_TAG(State_Frozen, "State.Frozen");

	UE_DEFINE_GAMEPLAY_TAG(Data_Damage, "Data.Damage");
	UE_DEFINE_GAMEPLAY_TAG(Data_DashCost, "Data.DashCost");

	UE_DEFINE_GAMEPLAY_TAG(Event_HitReact, "Event.HitReact");
}
