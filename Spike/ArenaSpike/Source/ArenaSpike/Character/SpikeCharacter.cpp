#include "Character/SpikeCharacter.h"
#include "Abilities/SpikeAbilitySystemComponent.h"
#include "Abilities/SpikeAbility_Dash.h"
#include "Abilities/SpikeAbility_HitReact.h"
#include "Abilities/SpikeAbility_ProjectileAttack.h"
#include "Abilities/SpikeAttributeSet.h"
#include "Abilities/SpikeGameplayEffects.h"
#include "ArenaSpike.h"
#include "Camera/CameraComponent.h"
#include "Character/SpikeCharacterMovementComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/LocalPlayer.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "GameFramework/Controller.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/SpringArmComponent.h"
#include "InputAction.h"
#include "InputActionValue.h"
#include "InputMappingContext.h"
#include "InputModifiers.h"
#include "Player/SpikePlayerState.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"

ASpikeCharacter::ASpikeCharacter(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer.SetDefaultSubobjectClass<USpikeCharacterMovementComponent>(ACharacter::CharacterMovementComponentName))
{
	PrimaryActorTick.bCanEverTick = true;

	// --- Collision -------------------------------------------------------------------------
	UCapsuleComponent* Capsule = GetCapsuleComponent();
	Capsule->InitCapsuleSize(38.f, 92.f);
	// Version 1 rule: characters do not block each other, so two predicted players never rubber-band.
	Capsule->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
	// Shots hit characters by overlap, so a shot can never act as a wall for the character.
	Capsule->SetCollisionResponseToChannel(SPIKE_ECC_Projectile, ECR_Overlap);
	// Other characters must not push the camera around.
	Capsule->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);

	GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	// --- Strafing: the character faces where the camera looks ----------------------------------
	bUseControllerRotationPitch = false;
	bUseControllerRotationYaw = true;
	bUseControllerRotationRoll = false;

	UCharacterMovementComponent* Move = GetCharacterMovement();
	Move->bOrientRotationToMovement = false;

	// --- Movement feel. Our own starting numbers; tune them by playtest -------------------------
	Move->MaxWalkSpeed = 620.f;                // used only until the MoveSpeed attribute is linked
	Move->MaxAcceleration = 4200.f;            // reaches full speed in about 0.15 s
	Move->BrakingDecelerationWalking = 3400.f; // stops in about 0.18 s
	Move->GroundFriction = 9.f;
	Move->GravityScale = 2.f;                  // heavier than real gravity, so jumps are short and decisive
	Move->JumpZVelocity = 760.f;               // about 147 cm high, 0.39 s up and 0.39 s down
	Move->AirControl = 0.55f;
	Move->BrakingDecelerationFalling = 300.f;
	JumpMaxCount = 2;                          // double jump is built into the engine
	JumpMaxHoldTime = 0.f;                     // every jump is the same height

	// --- Camera --------------------------------------------------------------------------------
	CameraBoom = CreateDefaultSubobject<USpringArmComponent>(TEXT("CameraBoom"));
	CameraBoom->SetupAttachment(RootComponent);
	CameraBoom->TargetArmLength = 330.f;
	CameraBoom->SocketOffset = ShoulderOffset;
	CameraBoom->bUsePawnControlRotation = true;
	CameraBoom->bEnableCameraLag = false;

	FollowCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("FollowCamera"));
	FollowCamera->SetupAttachment(CameraBoom, USpringArmComponent::SocketName);
	FollowCamera->bUsePawnControlRotation = false;

	// --- Placeholder body ----------------------------------------------------------------------
	PlaceholderBody = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PlaceholderBody"));
	PlaceholderBody->SetupAttachment(RootComponent);
	PlaceholderBody->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	PlaceholderBody->SetGenerateOverlapEvents(false);
	PlaceholderBody->SetRelativeScale3D(FVector(0.76f, 0.76f, 1.84f)); // engine cylinder is 100 cm wide and tall

	PlaceholderFacing = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PlaceholderFacing"));
	PlaceholderFacing->SetupAttachment(RootComponent);
	PlaceholderFacing->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	PlaceholderFacing->SetGenerateOverlapEvents(false);
	PlaceholderFacing->SetRelativeLocation(FVector(42.f, 0.f, 50.f));
	PlaceholderFacing->SetRelativeScale3D(FVector(0.3f, 0.14f, 0.14f));

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CylinderMesh(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	if (CylinderMesh.Succeeded())
	{
		PlaceholderBody->SetStaticMesh(CylinderMesh.Object);
	}

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeMesh(TEXT("/Engine/BasicShapes/Cube.Cube"));
	if (CubeMesh.Succeeded())
	{
		PlaceholderFacing->SetStaticMesh(CubeMesh.Object);
	}

	// --- Abilities -----------------------------------------------------------------------------
	FSpikeAbilityGrant LightShot;
	LightShot.Ability = USpikeAbility_LightShot::StaticClass();
	LightShot.InputID = ESpikeAbilityInputID::LightAttack;
	DefaultAbilities.Add(LightShot);

	FSpikeAbilityGrant HeavyShot;
	HeavyShot.Ability = USpikeAbility_HeavyShot::StaticClass();
	HeavyShot.InputID = ESpikeAbilityInputID::HeavyAttack;
	DefaultAbilities.Add(HeavyShot);

	FSpikeAbilityGrant Dash;
	Dash.Ability = USpikeAbility_Dash::StaticClass();
	Dash.InputID = ESpikeAbilityInputID::Dash;
	DefaultAbilities.Add(Dash);

	FSpikeAbilityGrant HitReact;
	HitReact.Ability = USpikeAbility_HitReact::StaticClass();
	HitReact.InputID = ESpikeAbilityInputID::None;
	DefaultAbilities.Add(HitReact);
}

UAbilitySystemComponent* ASpikeCharacter::GetAbilitySystemComponent() const
{
	return AbilitySystem.Get();
}

USpikeAbilitySystemComponent* ASpikeCharacter::GetSpikeAbilitySystemComponent() const
{
	return AbilitySystem.Get();
}

// ------------------------------------------------------------------------------------------------
// Ability system link
// ------------------------------------------------------------------------------------------------

void ASpikeCharacter::PossessedBy(AController* NewController)
{
	Super::PossessedBy(NewController);

	// Server (and the listen-server host for its own character).
	InitAbilitySystem();
}

void ASpikeCharacter::OnRep_PlayerState()
{
	Super::OnRep_PlayerState();

	// Every client, for its own character and for everyone else's.
	InitAbilitySystem();
}

void ASpikeCharacter::InitAbilitySystem()
{
	ASpikePlayerState* SpikePlayerState = GetPlayerState<ASpikePlayerState>();
	USpikeAbilitySystemComponent* ASC = SpikePlayerState ? SpikePlayerState->GetSpikeAbilitySystemComponent() : nullptr;
	if (!ASC)
	{
		return;
	}

	AbilitySystem = ASC;

	// Owner is the PlayerState, avatar is this character.
	ASC->InitAbilityActorInfo(SpikePlayerState, this);

	if (HasAuthority())
	{
		GrantStartupAbilities();

		if (USpikeAttributeSet* Attributes = SpikePlayerState->GetAttributeSet())
		{
			Attributes->OnOutOfHealth.RemoveAll(this);
			Attributes->OnOutOfHealth.AddUObject(this, &ASpikeCharacter::HandleOutOfHealth);
		}
	}
}

void ASpikeCharacter::GrantStartupAbilities()
{
	USpikeAbilitySystemComponent* ASC = AbilitySystem.Get();
	if (!ASC || ASC->bStartupGranted)
	{
		return;
	}
	ASC->bStartupGranted = true;

	for (const FSpikeAbilityGrant& Grant : DefaultAbilities)
	{
		if (Grant.Ability)
		{
			const int32 InputID = Grant.InputID == ESpikeAbilityInputID::None ? INDEX_NONE : static_cast<int32>(Grant.InputID);
			ASC->GiveAbility(FGameplayAbilitySpec(Grant.Ability, 1, InputID));
		}
	}

	ASC->ApplyGameplayEffectToSelf(GetDefault<USpikeGE_EnergyRegen>(), 1.f, ASC->MakeEffectContext());
}

void ASpikeCharacter::HandleOutOfHealth(AActor* InstigatorActor)
{
	UE_LOG(LogArenaSpike, Log, TEXT("%s was knocked out by %s."), *GetNameSafe(this), *GetNameSafe(InstigatorActor));

	// This is called while the damage effect is still being applied, so reset on the next tick.
	GetWorldTimerManager().SetTimerForNextTick(this, &ASpikeCharacter::ResetAfterKnockout);
}

void ASpikeCharacter::ResetAfterKnockout()
{
	// The spike has no rounds yet: a knocked-out character is refilled and sent back to a start point.
	USpikeAbilitySystemComponent* ASC = AbilitySystem.Get();
	if (!HasAuthority() || !ASC)
	{
		return;
	}

	ASC->CancelAllAbilities();
	ASC->SetNumericAttributeBase(USpikeAttributeSet::GetHealthAttribute(), ASC->GetNumericAttribute(USpikeAttributeSet::GetMaxHealthAttribute()));
	ASC->SetNumericAttributeBase(USpikeAttributeSet::GetEnergyAttribute(), ASC->GetNumericAttribute(USpikeAttributeSet::GetMaxEnergyAttribute()));

	GetCharacterMovement()->StopMovementImmediately();

	AGameModeBase* GameMode = GetWorld()->GetAuthGameMode();
	AController* MyController = GetController();
	if (GameMode && MyController)
	{
		if (const AActor* StartSpot = GameMode->FindPlayerStart(MyController))
		{
			TeleportTo(StartSpot->GetActorLocation(), StartSpot->GetActorRotation());
		}
	}
}

// ------------------------------------------------------------------------------------------------
// Aim
// ------------------------------------------------------------------------------------------------

FVector ASpikeCharacter::GetMuzzleLocation(const FVector& LocalOffset) const
{
	const FVector Centre = GetActorLocation();
	const FRotator YawOnly(0.f, GetActorRotation().Yaw, 0.f);
	const FVector Muzzle = Centre + YawOnly.RotateVector(LocalOffset);

	// If a wall stands between the body and the muzzle, fire from the body so a shot cannot start behind cover.
	FCollisionQueryParams Params(SCENE_QUERY_STAT(SpikeMuzzle), false, this);
	FHitResult Hit;
	const FCollisionObjectQueryParams WorldOnly(ECC_WorldStatic);
	if (GetWorld() && GetWorld()->LineTraceSingleByObjectType(Hit, Centre, Muzzle, WorldOnly, Params))
	{
		return Centre;
	}
	return Muzzle;
}

void ASpikeCharacter::ComputeAim(float MaxRange, const FVector& MuzzleLocalOffset, FVector& OutMuzzle, FVector& OutDirection) const
{
	OutMuzzle = GetMuzzleLocation(MuzzleLocalOffset);
	OutDirection = GetBaseAimRotation().Vector();

	const AController* MyController = GetController();
	UWorld* World = GetWorld();
	if (!MyController || !World)
	{
		return;
	}

	FVector ViewLocation;
	FRotator ViewRotation;
	MyController->GetPlayerViewPoint(ViewLocation, ViewRotation);
	const FVector ViewDirection = ViewRotation.Vector();

	// Start the trace at the character's depth, not at the camera. Otherwise something between the
	// camera and the character's back is "aimed at" and the shot turns backwards.
	const float DepthOfCharacter = FMath::Max(FVector::DotProduct(GetActorLocation() - ViewLocation, ViewDirection), 0.f);
	const FVector TraceStart = ViewLocation + ViewDirection * DepthOfCharacter;
	const FVector TraceEnd = ViewLocation + ViewDirection * (DepthOfCharacter + FMath::Max(MaxRange, 100.f));

	// World geometry and characters stop the trace. Shots and the shooter do not.
	FCollisionObjectQueryParams ObjectTypes;
	ObjectTypes.AddObjectTypesToQuery(ECC_WorldStatic);
	ObjectTypes.AddObjectTypesToQuery(ECC_WorldDynamic);
	ObjectTypes.AddObjectTypesToQuery(ECC_Pawn);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(SpikeAim), false, this);

	FHitResult Hit;
	const bool bHit = World->LineTraceSingleByObjectType(Hit, TraceStart, TraceEnd, ObjectTypes, Params);
	const FVector AimPoint = bHit ? FVector(Hit.ImpactPoint) : TraceEnd; // with no hit, aim at a point at maximum range

	// Fly from the muzzle towards that point. If the point is so close that this would bend the shot
	// sharply away from the crosshair, fly along the view direction instead.
	const FVector FromMuzzle = (AimPoint - OutMuzzle).GetSafeNormal();
	OutDirection = FVector::DotProduct(FromMuzzle, ViewDirection) > 0.5f ? FromMuzzle : ViewDirection;
}

// ------------------------------------------------------------------------------------------------
// Input
// ------------------------------------------------------------------------------------------------

void ASpikeCharacter::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (IsLocallyControlled())
	{
		if (USpikeAbilitySystemComponent* ASC = AbilitySystem.Get())
		{
			ASC->ProcessInputBuffer();
		}
	}
}

void ASpikeCharacter::PawnClientRestart()
{
	// Super creates the input component and calls SetupPlayerInputComponent.
	Super::PawnClientRestart();

	const APlayerController* PlayerController = Cast<APlayerController>(GetController());
	const ULocalPlayer* LocalPlayer = PlayerController ? PlayerController->GetLocalPlayer() : nullptr;
	if (UEnhancedInputLocalPlayerSubsystem* InputSubsystem = LocalPlayer ? LocalPlayer->GetSubsystem<UEnhancedInputLocalPlayerSubsystem>() : nullptr)
	{
		BuildRuntimeInput();
		InputSubsystem->RemoveMappingContext(MappingContext);
		InputSubsystem->AddMappingContext(MappingContext, 0);
	}
}

void ASpikeCharacter::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);

	UEnhancedInputComponent* Input = Cast<UEnhancedInputComponent>(PlayerInputComponent);
	if (!Input)
	{
		UE_LOG(LogArenaSpike, Error, TEXT("%s needs an Enhanced Input component. Check DefaultInput.ini."), *GetNameSafe(this));
		return;
	}

	BuildRuntimeInput();

	Input->BindAction(MoveAction, ETriggerEvent::Triggered, this, &ASpikeCharacter::OnMove);
	Input->BindAction(LookMouseAction, ETriggerEvent::Triggered, this, &ASpikeCharacter::OnLookMouse);
	Input->BindAction(LookStickAction, ETriggerEvent::Triggered, this, &ASpikeCharacter::OnLookStick);
	Input->BindAction(JumpAction, ETriggerEvent::Started, this, &ASpikeCharacter::OnJumpPressed);
	Input->BindAction(JumpAction, ETriggerEvent::Completed, this, &ASpikeCharacter::OnJumpReleased);
	Input->BindAction(SwapShoulderAction, ETriggerEvent::Started, this, &ASpikeCharacter::OnSwapShoulder);

	// The bridge from buttons to abilities: both the press and the release are passed on.
	const int32 LightID = static_cast<int32>(ESpikeAbilityInputID::LightAttack);
	const int32 HeavyID = static_cast<int32>(ESpikeAbilityInputID::HeavyAttack);
	const int32 DashID = static_cast<int32>(ESpikeAbilityInputID::Dash);

	Input->BindAction(LightAttackAction, ETriggerEvent::Started, this, &ASpikeCharacter::OnAbilityInputPressed, LightID);
	Input->BindAction(LightAttackAction, ETriggerEvent::Completed, this, &ASpikeCharacter::OnAbilityInputReleased, LightID);
	Input->BindAction(HeavyAttackAction, ETriggerEvent::Started, this, &ASpikeCharacter::OnAbilityInputPressed, HeavyID);
	Input->BindAction(HeavyAttackAction, ETriggerEvent::Completed, this, &ASpikeCharacter::OnAbilityInputReleased, HeavyID);
	Input->BindAction(DashAction, ETriggerEvent::Started, this, &ASpikeCharacter::OnAbilityInputPressed, DashID);
	Input->BindAction(DashAction, ETriggerEvent::Completed, this, &ASpikeCharacter::OnAbilityInputReleased, DashID);
}

void ASpikeCharacter::BuildRuntimeInput()
{
	if (MappingContext)
	{
		return;
	}

	auto MakeAction = [this](const TCHAR* Name, EInputActionValueType ValueType)
	{
		UInputAction* Action = NewObject<UInputAction>(this, FName(Name));
		Action->ValueType = ValueType;
		return Action;
	};

	MoveAction = MakeAction(TEXT("IA_Move"), EInputActionValueType::Axis2D);
	LookMouseAction = MakeAction(TEXT("IA_LookMouse"), EInputActionValueType::Axis2D);
	LookStickAction = MakeAction(TEXT("IA_LookStick"), EInputActionValueType::Axis2D);
	JumpAction = MakeAction(TEXT("IA_Jump"), EInputActionValueType::Boolean);
	SwapShoulderAction = MakeAction(TEXT("IA_SwapShoulder"), EInputActionValueType::Boolean);
	LightAttackAction = MakeAction(TEXT("IA_LightAttack"), EInputActionValueType::Boolean);
	HeavyAttackAction = MakeAction(TEXT("IA_HeavyAttack"), EInputActionValueType::Boolean);
	DashAction = MakeAction(TEXT("IA_Dash"), EInputActionValueType::Boolean);

	MappingContext = NewObject<UInputMappingContext>(this, TEXT("IMC_Spike"));
	UInputMappingContext* Context = MappingContext;

	// A key gives a value on the X axis. "Swizzle" moves it to the Y axis, "Negate" flips its sign.
	auto MapKey = [Context](const UInputAction* Action, const FKey& Key, bool bToYAxis = false, bool bNegate = false, bool bDeadZone = false)
	{
		FEnhancedActionKeyMapping& Mapping = Context->MapKey(Action, Key);
		if (bDeadZone)
		{
			Mapping.Modifiers.Add(NewObject<UInputModifierDeadZone>(Context));
		}
		if (bToYAxis)
		{
			Mapping.Modifiers.Add(NewObject<UInputModifierSwizzleAxis>(Context));
		}
		if (bNegate)
		{
			Mapping.Modifiers.Add(NewObject<UInputModifierNegate>(Context));
		}
	};

	// Keyboard and mouse.
	MapKey(MoveAction, EKeys::W, true, false);
	MapKey(MoveAction, EKeys::S, true, true);
	MapKey(MoveAction, EKeys::D, false, false);
	MapKey(MoveAction, EKeys::A, false, true);
	MapKey(LookMouseAction, EKeys::Mouse2D);
	MapKey(JumpAction, EKeys::SpaceBar);
	MapKey(LightAttackAction, EKeys::LeftMouseButton);
	MapKey(HeavyAttackAction, EKeys::RightMouseButton);
	MapKey(DashAction, EKeys::LeftShift);
	MapKey(SwapShoulderAction, EKeys::C);

	// Gamepad.
	MapKey(MoveAction, EKeys::Gamepad_Left2D, false, false, true);
	MapKey(LookStickAction, EKeys::Gamepad_Right2D, false, false, true);
	MapKey(JumpAction, EKeys::Gamepad_FaceButton_Bottom);
	MapKey(LightAttackAction, EKeys::Gamepad_RightTrigger);
	MapKey(HeavyAttackAction, EKeys::Gamepad_LeftTrigger);
	MapKey(DashAction, EKeys::Gamepad_FaceButton_Right);
	MapKey(SwapShoulderAction, EKeys::Gamepad_RightThumbstick);
}

void ASpikeCharacter::OnMove(const FInputActionValue& Value)
{
	const AController* MyController = GetController();
	if (!MyController)
	{
		return;
	}

	// X is right/left, Y is forward/back, both relative to where the camera looks.
	const FVector2D Input = Value.Get<FVector2D>();
	const FRotator YawOnly(0.f, MyController->GetControlRotation().Yaw, 0.f);
	const FRotationMatrix YawMatrix(YawOnly);

	AddMovementInput(YawMatrix.GetUnitAxis(EAxis::X), Input.Y);
	AddMovementInput(YawMatrix.GetUnitAxis(EAxis::Y), Input.X);
}

void ASpikeCharacter::OnLookMouse(const FInputActionValue& Value)
{
	const FVector2D Input = Value.Get<FVector2D>();
	AddControllerYawInput(Input.X * MouseDegreesPerCount);
	AddControllerPitchInput(Input.Y * MouseDegreesPerCount * (bInvertLookY ? -1.f : 1.f));
}

void ASpikeCharacter::OnLookStick(const FInputActionValue& Value)
{
	const FVector2D Input = Value.Get<FVector2D>();
	const float Step = StickDegreesPerSecond * GetWorld()->GetDeltaSeconds();
	AddControllerYawInput(Input.X * Step);
	AddControllerPitchInput(Input.Y * Step * (bInvertLookY ? -1.f : 1.f));
}

void ASpikeCharacter::OnJumpPressed()
{
	Jump();
}

void ASpikeCharacter::OnJumpReleased()
{
	StopJumping();
}

void ASpikeCharacter::OnSwapShoulder()
{
	// Local only. The server never needs to know: it receives the finished aim from this machine.
	ShoulderOffset.Y = -ShoulderOffset.Y;
	CameraBoom->SocketOffset = ShoulderOffset;
}

void ASpikeCharacter::OnAbilityInputPressed(int32 InputID)
{
	if (USpikeAbilitySystemComponent* ASC = AbilitySystem.Get())
	{
		ASC->AbilityInputPressed(static_cast<ESpikeAbilityInputID>(InputID));
	}
}

void ASpikeCharacter::OnAbilityInputReleased(int32 InputID)
{
	if (USpikeAbilitySystemComponent* ASC = AbilitySystem.Get())
	{
		ASC->AbilityInputReleased(static_cast<ESpikeAbilityInputID>(InputID));
	}
}
