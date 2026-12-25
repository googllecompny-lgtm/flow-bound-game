#include "SpikeGameplayTags.h"

namespace SpikeTags
{
	UE_DEFINE_GAMEPLAY_TAG_COMMENT(Ability_Attack, "Ability.Attack", "Any attack ability.");
	UE_DEFINE_GAMEPLAY_TAG_COMMENT(Ability_Dash, "Ability.Dash", "The dash ability.");
	UE_DEFINE_GAMEPLAY_TAG_COMMENT(Ability_HitReact, "Ability.HitReact", "The reaction every character plays when hit.");

	UE_DEFINE_GAMEPLAY_TAG_COMMENT(State_Attacking, "State.Attacking", "An attack is in start-up or recovery.");
	UE_DEFINE_GAMEPLAY_TAG_COMMENT(State_Dashing, "State.Dashing", "A dash is moving the character.");
	UE_DEFINE_GAMEPLAY_TAG_COMMENT(State_Stunned, "State.Stunned", "Hit-stun: no walking, no jumping, no abilities.");

	UE_DEFINE_GAMEPLAY_TAG_COMMENT(Data_Damage, "Data.Damage", "Damage amount set by the caller.");
	UE_DEFINE_GAMEPLAY_TAG_COMMENT(Data_EnergyCost, "Data.EnergyCost", "Energy change set by the caller. Negative spends energy.");

	UE_DEFINE_GAMEPLAY_TAG_COMMENT(Event_HitReact, "Event.HitReact", "Server tells a character to play its hit reaction.");

	UE_DEFINE_GAMEPLAY_TAG_COMMENT(GameplayCue_Hit_Impact, "GameplayCue.Hit.Impact", "The one cue played for a hit.");
}
