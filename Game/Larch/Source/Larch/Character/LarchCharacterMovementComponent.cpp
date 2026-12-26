#include "Character/LarchCharacterMovementComponent.h"
#include "Abilities/LarchAttributeSet.h"
#include "AbilitySystemComponent.h"
#include "Character/LarchCharacter.h"
#include "LarchGameplayTags.h"

/** One remembered step of a client. Carries the pace as two bits. */
class FLarchSavedMove : public FSavedMove_Character
{
public:
	using Super = FSavedMove_Character;
	ELarchPace Pace = ELarchPace::Normal;

	virtual void Clear() override
	{
		Super::Clear();
		Pace = ELarchPace::Normal;
	}

	virtual uint8 GetCompressedFlags() const override
	{
		uint8 Flags = Super::GetCompressedFlags();
		const uint8 Bits = static_cast<uint8>(Pace);
		Flags |= (Bits & 1) ? FLAG_Custom_0 : 0;
		Flags |= (Bits & 2) ? FLAG_Custom_1 : 0;
		return Flags;
	}

	virtual bool CanCombineWith(const FSavedMovePtr& NewMove, ACharacter* InCharacter, float MaxDelta) const override
	{
		return Pace == static_cast<const FLarchSavedMove*>(NewMove.Get())->Pace && Super::CanCombineWith(NewMove, InCharacter, MaxDelta);
	}

	virtual void SetMoveFor(ACharacter* C, float InDeltaTime, FVector const& NewAccel, FNetworkPredictionData_Client_Character& ClientData) override
	{
		Super::SetMoveFor(C, InDeltaTime, NewAccel, ClientData);
		if (const ULarchCharacterMovementComponent* Movement = Cast<ULarchCharacterMovementComponent>(C->GetCharacterMovement()))
		{
			Pace = Movement->GetPace();
		}
	}
	// A replayed step gets its pace back through UpdateFromCompressedFlags, so PrepMoveFor needs nothing.
};

class FLarchPredictionData : public FNetworkPredictionData_Client_Character
{
public:
	using Super = FNetworkPredictionData_Client_Character;
	explicit FLarchPredictionData(const UCharacterMovementComponent& Movement) : Super(Movement) {}

	virtual FSavedMovePtr AllocateNewMove() override
	{
		return FSavedMovePtr(new FLarchSavedMove());
	}
};

FNetworkPredictionData_Client* ULarchCharacterMovementComponent::GetPredictionData_Client() const
{
	if (!ClientPredictionData)
	{
		ULarchCharacterMovementComponent* Mutable = const_cast<ULarchCharacterMovementComponent*>(this);
		Mutable->ClientPredictionData = new FLarchPredictionData(*this);
	}
	return ClientPredictionData;
}

void ULarchCharacterMovementComponent::UpdateFromCompressedFlags(uint8 Flags)
{
	Super::UpdateFromCompressedFlags(Flags);
	const uint8 Bits = ((Flags & FSavedMove_Character::FLAG_Custom_0) ? 1 : 0) | ((Flags & FSavedMove_Character::FLAG_Custom_1) ? 2 : 0);
	Pace = static_cast<ELarchPace>(Bits);
}

bool ULarchCharacterMovementComponent::ClientUpdatePositionAfterServerUpdate()
{
	// After a correction the client walks its last steps again, each at the pace it had then. The engine puts
	// back what it knows of (crouching, jumping); the pace of now has to be put back here.
	const ELarchPace Now = Pace;
	const bool bResult = Super::ClientUpdatePositionAfterServerUpdate();
	Pace = Now;
	return bResult;
}

const UAbilitySystemComponent* ULarchCharacterMovementComponent::GetOwnerAbilitySystem() const
{
	const ALarchCharacter* Fighter = Cast<ALarchCharacter>(CharacterOwner);
	return Fighter ? Fighter->GetAbilitySystemComponent() : nullptr;
}

bool ULarchCharacterMovementComponent::CannotMove() const
{
	const UAbilitySystemComponent* ASC = GetOwnerAbilitySystem();
	return ASC && (ASC->HasMatchingGameplayTag(LarchTags::State_Stunned) || ASC->HasMatchingGameplayTag(LarchTags::State_Frozen) || ASC->HasMatchingGameplayTag(LarchTags::State_KnockedOut));
}

float ULarchCharacterMovementComponent::GetMaxSpeed() const
{
	if (CannotMove() || Pace == ELarchPace::Rooted)
	{
		return 0.f;
	}
	float Speed = Super::GetMaxSpeed();
	const UAbilitySystemComponent* ASC = GetOwnerAbilitySystem();
	if (ASC && (MovementMode == MOVE_Walking || MovementMode == MOVE_NavWalking || MovementMode == MOVE_Falling))
	{
		const float MoveSpeed = ASC->GetNumericAttribute(ULarchAttributeSet::GetMoveSpeedAttribute());
		Speed = MoveSpeed > 0.f ? MoveSpeed : Speed;
	}
	return Speed * (Pace == ELarchPace::Guarding ? 0.48f : Pace == ELarchPace::Slowed ? 0.55f : 1.f);
}

float ULarchCharacterMovementComponent::GetMaxAcceleration() const
{
	return CannotMove() || Pace == ELarchPace::Rooted ? 0.f : Super::GetMaxAcceleration();
}

bool ULarchCharacterMovementComponent::CanAttemptJump() const
{
	return !CannotMove() && Pace != ELarchPace::Rooted && Super::CanAttemptJump();
}
