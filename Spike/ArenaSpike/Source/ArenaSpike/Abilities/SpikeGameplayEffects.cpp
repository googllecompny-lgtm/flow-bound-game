#include "Abilities/SpikeGameplayEffects.h"
#include "Abilities/SpikeAttributeSet.h"
#include "SpikeGameplayTags.h"

namespace
{
	/** Energy returned per second by the regeneration effect. Tune freely. */
	const float EnergyRegenPerSecond = 12.f;
	const float EnergyRegenPeriod = 0.1f;

	FGameplayModifierInfo MakeSetByCallerModifier(const FGameplayAttribute& Attribute, const FGameplayTag& DataTag)
	{
		FSetByCallerFloat SetByCaller;
		SetByCaller.DataTag = DataTag;

		FGameplayModifierInfo Modifier;
		Modifier.Attribute = Attribute;
		Modifier.ModifierOp = EGameplayModOp::Additive;
		Modifier.ModifierMagnitude = FGameplayEffectModifierMagnitude(SetByCaller);
		return Modifier;
	}
}

USpikeGE_Damage::USpikeGE_Damage()
{
	DurationPolicy = EGameplayEffectDurationType::Instant;
	Modifiers.Add(MakeSetByCallerModifier(USpikeAttributeSet::GetDamageAttribute(), SpikeTags::Data_Damage.GetTag()));
}

USpikeGE_EnergyCost::USpikeGE_EnergyCost()
{
	DurationPolicy = EGameplayEffectDurationType::Instant;
	Modifiers.Add(MakeSetByCallerModifier(USpikeAttributeSet::GetEnergyAttribute(), SpikeTags::Data_EnergyCost.GetTag()));
}

USpikeGE_EnergyRegen::USpikeGE_EnergyRegen()
{
	DurationPolicy = EGameplayEffectDurationType::Infinite;
	Period = FScalableFloat(EnergyRegenPeriod);
	bExecutePeriodicEffectOnApplication = false;

	FGameplayModifierInfo Modifier;
	Modifier.Attribute = USpikeAttributeSet::GetEnergyAttribute();
	Modifier.ModifierOp = EGameplayModOp::Additive;
	Modifier.ModifierMagnitude = FGameplayEffectModifierMagnitude(FScalableFloat(EnergyRegenPerSecond * EnergyRegenPeriod));
	Modifiers.Add(Modifier);
}
