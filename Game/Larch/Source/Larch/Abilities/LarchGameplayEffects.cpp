#include "Abilities/LarchGameplayEffects.h"
#include "Abilities/LarchAttributeSet.h"
#include "LarchGameplayTags.h"

namespace
{
	const float RegenPeriod = 0.1f;
	/** One dash charge comes back in four seconds. */
	const float DashChargesPerSecond = 0.25f;
	/** Time alone fills the triangle's charge in about 70 seconds. The rest comes from hitting and being hit. */
	const float ChargePerSecond = 1.4f;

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

	FGameplayModifierInfo MakeFixedModifier(const FGameplayAttribute& Attribute, float Amount)
	{
		FGameplayModifierInfo Modifier;
		Modifier.Attribute = Attribute;
		Modifier.ModifierOp = EGameplayModOp::Additive;
		Modifier.ModifierMagnitude = FGameplayEffectModifierMagnitude(FScalableFloat(Amount));
		return Modifier;
	}
}

ULarchGE_Damage::ULarchGE_Damage()
{
	DurationPolicy = EGameplayEffectDurationType::Instant;
	Modifiers.Add(MakeSetByCallerModifier(ULarchAttributeSet::GetDamageAttribute(), LarchTags::Data_Damage.GetTag()));
}

ULarchGE_DashCost::ULarchGE_DashCost()
{
	DurationPolicy = EGameplayEffectDurationType::Instant;
	Modifiers.Add(MakeSetByCallerModifier(ULarchAttributeSet::GetDashChargesAttribute(), LarchTags::Data_DashCost.GetTag()));
}

ULarchGE_Regen::ULarchGE_Regen()
{
	DurationPolicy = EGameplayEffectDurationType::Infinite;
	Period = FScalableFloat(RegenPeriod);
	bExecutePeriodicEffectOnApplication = false;
	Modifiers.Add(MakeFixedModifier(ULarchAttributeSet::GetDashChargesAttribute(), DashChargesPerSecond * RegenPeriod));
	Modifiers.Add(MakeFixedModifier(ULarchAttributeSet::GetChargeAttribute(), ChargePerSecond * RegenPeriod));
}
