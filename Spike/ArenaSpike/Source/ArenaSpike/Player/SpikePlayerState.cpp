#include "Player/SpikePlayerState.h"
#include "Abilities/SpikeAbilitySystemComponent.h"
#include "Abilities/SpikeAttributeSet.h"

ASpikePlayerState::ASpikePlayerState()
{
	AbilitySystemComponent = CreateDefaultSubobject<USpikeAbilitySystemComponent>(TEXT("AbilitySystemComponent"));
	AbilitySystemComponent->SetIsReplicated(true);

	// Mixed: the owner receives full effect data, everyone else receives tags and cues only.
	AbilitySystemComponent->SetReplicationMode(EGameplayEffectReplicationMode::Mixed);

	// Found and registered by the ability system component because it is a subobject of the same actor.
	AttributeSet = CreateDefaultSubobject<USpikeAttributeSet>(TEXT("AttributeSet"));

	// A PlayerState updates about once a second by default, which is far too slow for health and energy.
	SetNetUpdateFrequency(100.f);
}

UAbilitySystemComponent* ASpikePlayerState::GetAbilitySystemComponent() const
{
	return AbilitySystemComponent;
}
