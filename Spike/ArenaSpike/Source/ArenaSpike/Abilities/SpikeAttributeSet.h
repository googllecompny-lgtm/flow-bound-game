#pragma once

#include "CoreMinimal.h"
#include "AttributeSet.h"
#include "AbilitySystemComponent.h"
#include "SpikeAttributeSet.generated.h"

// Getter, setter and initialiser for one attribute, built from the engine's own helper macros.
#define SPIKE_ATTRIBUTE_ACCESSORS(ClassName, PropertyName) \
	GAMEPLAYATTRIBUTE_PROPERTY_GETTER(ClassName, PropertyName) \
	GAMEPLAYATTRIBUTE_VALUE_GETTER(PropertyName) \
	GAMEPLAYATTRIBUTE_VALUE_SETTER(PropertyName) \
	GAMEPLAYATTRIBUTE_VALUE_INITTER(PropertyName)

DECLARE_MULTICAST_DELEGATE_OneParam(FSpikeOutOfHealthDelegate, AActor* /*InstigatorActor*/);

/**
 * The numbers every character has. The set lives on the PlayerState next to the ability system.
 * Damage is a meta attribute: effects write to it, and the server turns it into lost Health.
 */
UCLASS()
class ARENASPIKE_API USpikeAttributeSet : public UAttributeSet
{
	GENERATED_BODY()

public:
	USpikeAttributeSet();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void PreAttributeChange(const FGameplayAttribute& Attribute, float& NewValue) override;
	virtual void PostGameplayEffectExecute(const struct FGameplayEffectModCallbackData& Data) override;

	UPROPERTY(BlueprintReadOnly, ReplicatedUsing = OnRep_Health, Category = "Attributes")
	FGameplayAttributeData Health;
	SPIKE_ATTRIBUTE_ACCESSORS(USpikeAttributeSet, Health)

	UPROPERTY(BlueprintReadOnly, ReplicatedUsing = OnRep_MaxHealth, Category = "Attributes")
	FGameplayAttributeData MaxHealth;
	SPIKE_ATTRIBUTE_ACCESSORS(USpikeAttributeSet, MaxHealth)

	UPROPERTY(BlueprintReadOnly, ReplicatedUsing = OnRep_Energy, Category = "Attributes")
	FGameplayAttributeData Energy;
	SPIKE_ATTRIBUTE_ACCESSORS(USpikeAttributeSet, Energy)

	UPROPERTY(BlueprintReadOnly, ReplicatedUsing = OnRep_MaxEnergy, Category = "Attributes")
	FGameplayAttributeData MaxEnergy;
	SPIKE_ATTRIBUTE_ACCESSORS(USpikeAttributeSet, MaxEnergy)

	/** Reserved for the ultimate move. Nothing fills or spends it yet. */
	UPROPERTY(BlueprintReadOnly, ReplicatedUsing = OnRep_UltimateCharge, Category = "Attributes")
	FGameplayAttributeData UltimateCharge;
	SPIKE_ATTRIBUTE_ACCESSORS(USpikeAttributeSet, UltimateCharge)

	/** Ground speed in cm/s. The movement component reads this, so slows and hastes go through here. */
	UPROPERTY(BlueprintReadOnly, ReplicatedUsing = OnRep_MoveSpeed, Category = "Attributes")
	FGameplayAttributeData MoveSpeed;
	SPIKE_ATTRIBUTE_ACCESSORS(USpikeAttributeSet, MoveSpeed)

	/** Meta attribute. Server only, never replicated. */
	UPROPERTY(BlueprintReadOnly, Category = "Attributes")
	FGameplayAttributeData Damage;
	SPIKE_ATTRIBUTE_ACCESSORS(USpikeAttributeSet, Damage)

	/** Fires on the server when Health reaches zero. */
	FSpikeOutOfHealthDelegate OnOutOfHealth;

protected:
	UFUNCTION()
	void OnRep_Health(const FGameplayAttributeData& OldValue);

	UFUNCTION()
	void OnRep_MaxHealth(const FGameplayAttributeData& OldValue);

	UFUNCTION()
	void OnRep_Energy(const FGameplayAttributeData& OldValue);

	UFUNCTION()
	void OnRep_MaxEnergy(const FGameplayAttributeData& OldValue);

	UFUNCTION()
	void OnRep_UltimateCharge(const FGameplayAttributeData& OldValue);

	UFUNCTION()
	void OnRep_MoveSpeed(const FGameplayAttributeData& OldValue);
};
