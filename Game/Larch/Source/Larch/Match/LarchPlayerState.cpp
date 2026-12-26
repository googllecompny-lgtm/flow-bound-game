#include "Match/LarchPlayerState.h"
#include "Abilities/LarchAbilitySystemComponent.h"
#include "Abilities/LarchAttributeSet.h"
#include "Net/UnrealNetwork.h"

ALarchPlayerState::ALarchPlayerState()
{
	AbilitySystemComponent = CreateDefaultSubobject<ULarchAbilitySystemComponent>(TEXT("AbilitySystemComponent"));
	AbilitySystemComponent->SetIsReplicated(true);
	// Mixed: the owner receives full effect data, everyone else tags and cues only.
	AbilitySystemComponent->SetReplicationMode(EGameplayEffectReplicationMode::Mixed);
	AttributeSet = CreateDefaultSubobject<ULarchAttributeSet>(TEXT("AttributeSet"));
	// A PlayerState updates about once a second by default, far too slow for health.
	SetNetUpdateFrequency(100.f);
}

UAbilitySystemComponent* ALarchPlayerState::GetAbilitySystemComponent() const { return AbilitySystemComponent; }

void ALarchPlayerState::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ALarchPlayerState, Side);
	DOREPLIFETIME(ALarchPlayerState, Element);
	DOREPLIFETIME(ALarchPlayerState, RoundsWon);
	DOREPLIFETIME(ALarchPlayerState, bWantsRematch);
}
