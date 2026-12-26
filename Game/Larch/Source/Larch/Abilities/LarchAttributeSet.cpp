#include "Abilities/LarchAttributeSet.h"
#include "GameplayEffectExtension.h"
#include "Net/UnrealNetwork.h"

ULarchAttributeSet::ULarchAttributeSet()
{
	InitHealth(100.f);
	InitMaxHealth(100.f);
	InitDashCharges(2.f);
	InitMaxDashCharges(2.f);
	InitCharge(0.f);
	InitMoveSpeed(620.f);
	InitDamage(0.f);
}

void ULarchAttributeSet::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	// REPNOTIFY_Always: the notify must run even when the replicated value equals the predicted one.
	DOREPLIFETIME_CONDITION_NOTIFY(ULarchAttributeSet, Health, COND_None, REPNOTIFY_Always);
	DOREPLIFETIME_CONDITION_NOTIFY(ULarchAttributeSet, MaxHealth, COND_None, REPNOTIFY_Always);
	DOREPLIFETIME_CONDITION_NOTIFY(ULarchAttributeSet, DashCharges, COND_None, REPNOTIFY_Always);
	DOREPLIFETIME_CONDITION_NOTIFY(ULarchAttributeSet, MaxDashCharges, COND_None, REPNOTIFY_Always);
	DOREPLIFETIME_CONDITION_NOTIFY(ULarchAttributeSet, Charge, COND_None, REPNOTIFY_Always);
	DOREPLIFETIME_CONDITION_NOTIFY(ULarchAttributeSet, MoveSpeed, COND_None, REPNOTIFY_Always);
}

void ULarchAttributeSet::PreAttributeChange(const FGameplayAttribute& Attribute, float& NewValue)
{
	Super::PreAttributeChange(Attribute, NewValue);

	if (Attribute == GetHealthAttribute())
	{
		NewValue = FMath::Clamp(NewValue, 0.f, GetMaxHealth());
	}
	else if (Attribute == GetDashChargesAttribute())
	{
		NewValue = FMath::Clamp(NewValue, 0.f, GetMaxDashCharges());
	}
	else if (Attribute == GetChargeAttribute())
	{
		NewValue = FMath::Clamp(NewValue, 0.f, 100.f);
	}
	else if (Attribute == GetMoveSpeedAttribute())
	{
		NewValue = FMath::Max(NewValue, 0.f);
	}
}

void ULarchAttributeSet::PostGameplayEffectExecute(const FGameplayEffectModCallbackData& Data)
{
	Super::PostGameplayEffectExecute(Data);

	if (Data.EvaluatedData.Attribute == GetDamageAttribute())
	{
		const float DamageDone = GetDamage();
		SetDamage(0.f);
		if (DamageDone > 0.f)
		{
			const float OldHealth = GetHealth();
			SetHealth(FMath::Clamp(OldHealth - DamageDone, 0.f, GetMaxHealth()));
			if (OldHealth > 0.f && GetHealth() <= 0.f)
			{
				OnOutOfHealth.Broadcast(Data.EffectSpec.GetContext().GetOriginalInstigator());
			}
		}
	}
	else if (Data.EvaluatedData.Attribute == GetDashChargesAttribute())
	{
		SetDashCharges(FMath::Clamp(GetDashCharges(), 0.f, GetMaxDashCharges()));
	}
	else if (Data.EvaluatedData.Attribute == GetChargeAttribute())
	{
		SetCharge(FMath::Clamp(GetCharge(), 0.f, 100.f));
	}
}

void ULarchAttributeSet::OnRep_Health(const FGameplayAttributeData& OldValue) { GAMEPLAYATTRIBUTE_REPNOTIFY(ULarchAttributeSet, Health, OldValue); }
void ULarchAttributeSet::OnRep_MaxHealth(const FGameplayAttributeData& OldValue) { GAMEPLAYATTRIBUTE_REPNOTIFY(ULarchAttributeSet, MaxHealth, OldValue); }
void ULarchAttributeSet::OnRep_DashCharges(const FGameplayAttributeData& OldValue) { GAMEPLAYATTRIBUTE_REPNOTIFY(ULarchAttributeSet, DashCharges, OldValue); }
void ULarchAttributeSet::OnRep_MaxDashCharges(const FGameplayAttributeData& OldValue) { GAMEPLAYATTRIBUTE_REPNOTIFY(ULarchAttributeSet, MaxDashCharges, OldValue); }
void ULarchAttributeSet::OnRep_Charge(const FGameplayAttributeData& OldValue) { GAMEPLAYATTRIBUTE_REPNOTIFY(ULarchAttributeSet, Charge, OldValue); }
void ULarchAttributeSet::OnRep_MoveSpeed(const FGameplayAttributeData& OldValue) { GAMEPLAYATTRIBUTE_REPNOTIFY(ULarchAttributeSet, MoveSpeed, OldValue); }
