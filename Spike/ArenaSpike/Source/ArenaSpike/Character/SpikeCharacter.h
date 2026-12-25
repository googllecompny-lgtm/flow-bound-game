#pragma once

#include "CoreMinimal.h"
#include "AbilitySystemInterface.h"
#include "GameFramework/Character.h"
#include "SpikeTypes.h"
#include "SpikeCharacter.generated.h"

class UCameraComponent;
class UGameplayAbility;
class UInputAction;
class UInputMappingContext;
class USpikeAbilitySystemComponent;
class USpringArmComponent;
class UStaticMeshComponent;
struct FInputActionValue;

/** One ability to give a character, and the button it answers to. */
USTRUCT()
struct FSpikeAbilityGrant
{
	GENERATED_BODY()

	UPROPERTY(EditDefaultsOnly, Category = "Abilities")
	TSubclassOf<UGameplayAbility> Ability;

	UPROPERTY(EditDefaultsOnly, Category = "Abilities")
	ESpikeAbilityInputID InputID = ESpikeAbilityInputID::None;
};

/**
 * The player character for the spike: strafing movement that faces the camera, an over-the-shoulder
 * camera with shoulder swap, a double jump, and the link to the ability system on the PlayerState.
 *
 * It needs no assets. The body is two engine shapes and the input actions are made in code, so the
 * project runs straight after compiling. Replace both with real assets in a Blueprint child later.
 */
UCLASS()
class ARENASPIKE_API ASpikeCharacter : public ACharacter, public IAbilitySystemInterface
{
	GENERATED_BODY()

public:
	ASpikeCharacter(const FObjectInitializer& ObjectInitializer);

	virtual UAbilitySystemComponent* GetAbilitySystemComponent() const override;
	USpikeAbilitySystemComponent* GetSpikeAbilitySystemComponent() const;

	/**
	 * A point given as forward, right and up of the capsule centre, in world space.
	 * Bones are never used, so the answer is the same on a server that draws nothing.
	 */
	FVector GetMuzzleLocation(const FVector& LocalOffset) const;

	/**
	 * Works out where a shot leaves the character and which way it flies, by tracing through the
	 * camera. Only meaningful on the machine that controls this character.
	 */
	void ComputeAim(float MaxRange, const FVector& MuzzleLocalOffset, FVector& OutMuzzle, FVector& OutDirection) const;

	virtual void Tick(float DeltaSeconds) override;
	virtual void PossessedBy(AController* NewController) override;
	virtual void OnRep_PlayerState() override;
	virtual void PawnClientRestart() override;
	virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<USpringArmComponent> CameraBoom;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UCameraComponent> FollowCamera;

	/** Placeholder body until there is a character mesh. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UStaticMeshComponent> PlaceholderBody;

	/** Placeholder marker on the front of the body, so facing can be read. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UStaticMeshComponent> PlaceholderFacing;

	/** Abilities given by the server the first time a player's character is set up. */
	UPROPERTY(EditDefaultsOnly, Category = "Abilities")
	TArray<FSpikeAbilityGrant> DefaultAbilities;

	/** Camera offset from the character: X back/forward, Y to the shoulder, Z up. */
	UPROPERTY(EditDefaultsOnly, Category = "Camera")
	FVector ShoulderOffset = FVector(0.f, 55.f, 62.f);

	/**
	 * Multiplier on mouse movement. Enhanced Input already scales mouse movement by the engine's
	 * default mouse sensitivity of 0.07, so 2.5 here gives 0.175 degrees per mouse count, the same
	 * as the engine's third-person template.
	 */
	UPROPERTY(EditDefaultsOnly, Category = "Input")
	float MouseLookScale = 2.5f;

	/** Degrees per second at full stick deflection. */
	UPROPERTY(EditDefaultsOnly, Category = "Input")
	float StickDegreesPerSecond = 200.f;

	UPROPERTY(EditDefaultsOnly, Category = "Input")
	bool bInvertLookY = false;

private:
	/** Links this character to the ability system on its PlayerState. Runs on every machine. */
	void InitAbilitySystem();

	/** Server only: gives the starting abilities and effects, once per player. */
	void GrantStartupAbilities();

	/** Server only. */
	void HandleOutOfHealth(AActor* InstigatorActor);
	void ResetAfterKnockout();

	/** Creates the input actions and key mappings in code. */
	void BuildRuntimeInput();

	void OnMove(const FInputActionValue& Value);
	void OnLookMouse(const FInputActionValue& Value);
	void OnLookStick(const FInputActionValue& Value);
	void OnJumpPressed();
	void OnJumpReleased();
	void OnSwapShoulder();
	void OnAbilityInputPressed(int32 InputID);
	void OnAbilityInputReleased(int32 InputID);

	TWeakObjectPtr<USpikeAbilitySystemComponent> AbilitySystem;

	UPROPERTY(Transient)
	TObjectPtr<UInputMappingContext> MappingContext;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> MoveAction;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> LookMouseAction;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> LookStickAction;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> JumpAction;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> SwapShoulderAction;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> LightAttackAction;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> HeavyAttackAction;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> DashAction;
};
