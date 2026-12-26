#pragma once

#include "CoreMinimal.h"
#include "AttributeSet.h"
#include "AbilitySystemComponent.h"
#include "LarchAttributeSet.generated.h"

#define LARCH_ATTRIBUTE_ACCESSORS(ClassName, PropertyName) \
	GAMEPLAYATTRIBUTE_PROPERTY_GETTER(ClassName, PropertyName) \
	GAMEPLAYATTRIBUTE_VALUE_GETTER(PropertyName) \
	GAMEPLAYATTRIBUTE_VALUE_SETTER(PropertyName) \
	GAMEPLAYATTRIBUTE_VALUE_INITTER(PropertyName)

DECLARE_MULTICAST_DELEGATE_OneParam(FLarchOutOfHealthDelegate, AActor* /*InstigatorActor*/);

/**
 * The numbers every fighter has. There is no energy: what limits a fighter is where their three
 * pieces are. Damage is a meta attribute: effects write to it, and the server turns it into lost Health.
 */
UCLASS()
class LARCH_API ULarchAttributeSet : public UAttributeSet
{
	GENERATED_BODY()

public:
	ULarchAttributeSet();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void PreAttributeChange(const FGameplayAttribute& Attribute, float& NewValue) override;
	virtual void PostGameplayEffectExecute(const struct FGameplayEffectModCallbackData& Data) override;

	UPROPERTY(BlueprintReadOnly, ReplicatedUsing = OnRep_Health, Category = "Attributes")
	FGameplayAttributeData Health;
	LARCH_ATTRIBUTE_ACCESSORS(ULarchAttributeSet, Health)

	UPROPERTY(BlueprintReadOnly, ReplicatedUsing = OnRep_MaxHealth, Category = "Attributes")
	FGameplayAttributeData MaxHealth;
	LARCH_ATTRIBUTE_ACCESSORS(ULarchAttributeSet, MaxHealth)

	/** One whole charge is one dash, or one trip along a tether. */
	UPROPERTY(BlueprintReadOnly, ReplicatedUsing = OnRep_DashCharges, Category = "Attributes")
	FGameplayAttributeData DashCharges;
	LARCH_ATTRIBUTE_ACCESSORS(ULarchAttributeSet, DashCharges)

	UPROPERTY(BlueprintReadOnly, ReplicatedUsing = OnRep_MaxDashCharges, Category = "Attributes")
	FGameplayAttributeData MaxDashCharges;
	LARCH_ATTRIBUTE_ACCESSORS(ULarchAttributeSet, MaxDashCharges)

	/** Fills up to 100 for the triangle, from time and from fighting. */
	UPROPERTY(BlueprintReadOnly, ReplicatedUsing = OnRep_Charge, Category = "Attributes")
	FGameplayAttributeData Charge;
	LARCH_ATTRIBUTE_ACCESSORS(ULarchAttributeSet, Charge)

	/** Ground speed in cm/s. */
	UPROPERTY(BlueprintReadOnly, ReplicatedUsing = OnRep_MoveSpeed, Category = "Attributes")
	FGameplayAttributeData MoveSpeed;
	LARCH_ATTRIBUTE_ACCESSORS(ULarchAttributeSet, MoveSpeed)

	/** Meta attribute. Server only, never replicated. */
	UPROPERTY(BlueprintReadOnly, Category = "Attributes")
	FGameplayAttributeData Damage;
	LARCH_ATTRIBUTE_ACCESSORS(ULarchAttributeSet, Damage)

	/** Fires on the server when Health reaches zero, once per knockout. */
	FLarchOutOfHealthDelegate OnOutOfHealth;

protected:
	UFUNCTION()
	void OnRep_Health(const FGameplayAttributeData& OldValue);
	UFUNCTION()
	void OnRep_MaxHealth(const FGameplayAttributeData& OldValue);
	UFUNCTION()
	void OnRep_DashCharges(const FGameplayAttributeData& OldValue);
	UFUNCTION()
	void OnRep_MaxDashCharges(const FGameplayAttributeData& OldValue);
	UFUNCTION()
	void OnRep_Charge(const FGameplayAttributeData& OldValue);
	UFUNCTION()
	void OnRep_MoveSpeed(const FGameplayAttributeData& OldValue);
};
