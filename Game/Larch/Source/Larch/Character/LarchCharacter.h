#pragma once

#include "CoreMinimal.h"
#include "AbilitySystemInterface.h"
#include "Engine/NetSerialization.h"
#include "GameFramework/Character.h"
#include "LarchTypes.h"
#include "LarchCharacter.generated.h"

class UCameraComponent;
class UGameplayAbility;
class UInputAction;
class UInputMappingContext;
class ULarchAbilitySystemComponent;
class ULarchAnimInstance;
class ULarchCharacterMovementComponent;
class ULarchPieceSet;
class USpringArmComponent;
class UStaticMeshComponent;
struct FInputActionValue;

/** One ability to give a character, and the button it answers to. */
USTRUCT()
struct FLarchAbilityGrant
{
	GENERATED_BODY()

	UPROPERTY(EditDefaultsOnly, Category = "Abilities")
	TSubclassOf<UGameplayAbility> Ability;

	UPROPERTY(EditDefaultsOnly, Category = "Abilities")
	ELarchAbilityInputID InputID = ELarchAbilityInputID::None;
};

/** What the body is doing, for everybody who does not run the ability themselves. */
USTRUCT()
struct FLarchActState
{
	GENERATED_BODY()

	UPROPERTY()
	ELarchAct Act = ELarchAct::None;
	/** Which of several clips, or the direction of a dash or flinch: 0 front, 1 back, 2 left, 3 right. */
	UPROPERTY()
	uint8 Variant = 0;
	/** Goes up every time, so that the same act twice in a row is seen twice. */
	UPROPERTY()
	uint8 Count = 0;
};

/**
 * A fighter: strafing movement that faces the camera, an over-the-shoulder camera with shoulder
 * swap, a double jump, three pieces, and the link to the ability system on the PlayerState.
 * Works without any imported art (two plain shapes stand in for the body).
 */
UCLASS()
class LARCH_API ALarchCharacter : public ACharacter, public IAbilitySystemInterface
{
	GENERATED_BODY()

public:
	ALarchCharacter(const FObjectInitializer& ObjectInitializer);

	virtual UAbilitySystemComponent* GetAbilitySystemComponent() const override;
	ULarchAbilitySystemComponent* GetLarchAbilitySystemComponent() const;
	ULarchPieceSet* GetPieces() const { return Pieces; }
	ULarchCharacterMovementComponent* GetLarchMovement() const;

	uint8 GetSide() const;
	ELarchElement GetElement() const;
	bool IsGuarding() const;
	bool IsDashing() const;
	/** Throwing, calling or making a shape. */
	bool IsCommitted() const;
	bool IsKnockedOut() const { return bKnockedOut; }

	// Aim. Only meaningful on the machine that controls this character. ------------------------------

	/** A point given as forward, right and up of the capsule's middle, in world space. Never a bone. */
	FVector GetMuzzleLocation(const FVector& LocalOffset) const;
	void ComputeAim(float MaxRange, const FVector& MuzzleLocalOffset, FVector& OutMuzzle, FVector& OutDirection) const;
	/** The place on the ground the camera points at, brought within these distances of the character. */
	FVector ComputeGroundAim(float MinRange, float MaxRange) const;
	static FVector ClampGroundAim(const FVector& Fighter, const FVector& Wanted, float MinRange, float MaxRange);

	// What others see. -----------------------------------------------------------------------------

	/** On this machine: this fighter began an act, or was struck. The guided training listens. */
	TMulticastDelegate<void(ELarchAct)> OnAct;
	TMulticastDelegate<void(ELarchImpact)> OnImpactSeen;

	/** Plays an act on this machine. On the server it is also sent to everybody else. */
	void PlayAct(ELarchAct Act, uint8 Variant = 0);
	/** 0 front, 1 back, 2 left, 3 right: which way this direction points for the character. */
	uint8 DirectionVariant(const FVector& WorldDirection) const;
	/** Server: shows an impact on every machine. */
	void ShowImpact(ELarchImpact Impact, const FVector& Location, const FVector& Direction, uint8 AttackerSide);
	/** Shows it on this machine only: burst, sound, camera shake, the short stop of both bodies. */
	void PlayImpactHere(ELarchImpact Impact, const FVector& Location, const FVector& Direction, uint8 AttackerSide);
	void AddCameraShake(float Strength);
	/** The spot a throw being wound up will land on. Drawn for the thrower only. */
	void ShowThrowMark(bool bShow) { bShowsThrowMark = bShow; }

	// Server: the match. -----------------------------------------------------------------------------

	void ResetForRound(const FVector& Location, const FRotator& Rotation);
	void SetFrozen(bool bNewFrozen);
	/** Applies outfit and side colour. Called again whenever side or element change. */
	void RefreshOutfit();

	virtual void Tick(float DeltaSeconds) override;
	virtual void PossessedBy(AController* NewController) override;
	virtual void OnRep_PlayerState() override;
	virtual void PawnClientRestart() override;
	virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void OnJumped_Implementation() override;
	virtual void Destroyed() override;

protected:
	virtual void BeginPlay() override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<USpringArmComponent> CameraBoom;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UCameraComponent> FollowCamera;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<ULarchPieceSet> Pieces;
	/** Stand-ins until the fighter meshes are imported. */
	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<UStaticMeshComponent> PlaceholderBody;
	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<UStaticMeshComponent> PlaceholderFacing;
	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<class ULarchMarks> ThrowMark;

	UPROPERTY(EditDefaultsOnly, Category = "Abilities")
	TArray<FLarchAbilityGrant> DefaultAbilities;

	/** Camera offset from the character: back or forward, to the shoulder, up. */
	UPROPERTY(EditDefaultsOnly, Category = "Camera")
	FVector ShoulderOffset = FVector(0.f, 58.f, 62.f);
	UPROPERTY(EditDefaultsOnly, Category = "Camera")
	float CameraDistance = 310.f;

private:
	void InitAbilitySystem();
	void GrantStartupAbilities();
	void HandleOutOfHealth(AActor* InstigatorActor);
	ULarchAnimInstance* GetLarchAnim() const;
	void ApplyStateTags();
	void UpdateCamera(float DeltaSeconds);
	void UpdateThrowMark();

	UFUNCTION(NetMulticast, Unreliable)
	void MulticastImpact(ELarchImpact Impact, FVector_NetQuantize Location, FVector_NetQuantizeNormal Direction, uint8 AttackerSide);
	UFUNCTION()
	void OnRep_ActState();
	UFUNCTION()
	void OnRep_MatchState();

	void BuildRuntimeInput();
	void OnMove(const FInputActionValue& Value);
	void OnLookMouse(const FInputActionValue& Value);
	void OnLookStick(const FInputActionValue& Value);
	void OnJumpPressed();
	void OnJumpReleased();
	void OnSwapShoulder();
	void OnAbilityInputPressed(int32 InputID);
	void OnAbilityInputReleased(int32 InputID);

	TWeakObjectPtr<ULarchAbilitySystemComponent> AbilitySystem;

	UPROPERTY(ReplicatedUsing = OnRep_ActState)
	FLarchActState ActState;
	UPROPERTY(ReplicatedUsing = OnRep_MatchState)
	bool bKnockedOut = false;
	UPROPERTY(ReplicatedUsing = OnRep_MatchState)
	bool bFrozen = false;

	bool bGuardButtonDown = false;
	double NextGuardTry = 0.0;
	bool bShowsThrowMark = false;
	float ShakeStrength = 0.f;
	float ShoulderBlend = 1.f;
	float ShoulderGoal = 1.f;
	int32 OutfitKey = -1;

	UPROPERTY(Transient)
	TObjectPtr<UInputMappingContext> MappingContext;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UInputAction>> Actions;
};
