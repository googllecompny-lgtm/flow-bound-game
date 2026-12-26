#include "Character/LarchCharacter.h"
#include "Abilities/LarchAbilities.h"
#include "Abilities/LarchAbilitySystemComponent.h"
#include "Abilities/LarchAbility_HitReact.h"
#include "Abilities/LarchAttributeSet.h"
#include "Abilities/LarchGameplayEffects.h"
#include "Animation/LarchAnimInstance.h"
#include "Camera/CameraComponent.h"
#include "Character/LarchCharacterMovementComponent.h"
#include "Character/LarchFeel.h"
#include "Combat/LarchMoveData.h"
#include "Combat/LarchRules.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/LocalPlayer.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "Fx/LarchBurst.h"
#include "Fx/LarchMarks.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/SpringArmComponent.h"
#include "InputAction.h"
#include "InputActionValue.h"
#include "InputMappingContext.h"
#include "InputModifiers.h"
#include "Larch.h"
#include "LarchGameplayTags.h"
#include "Match/LarchGameMode.h"
#include "Match/LarchPlayerState.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "Pieces/LarchPiece.h"
#include "Pieces/LarchPieceSet.h"
#include "Settings/LarchUserSettings.h"
#include "TimerManager.h"
#include "World/LarchAssets.h"

ALarchCharacter::ALarchCharacter(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer.SetDefaultSubobjectClass<ULarchCharacterMovementComponent>(ACharacter::CharacterMovementComponentName))
{
	PrimaryActorTick.bCanEverTick = true;

	UCapsuleComponent* Capsule = GetCapsuleComponent();
	Capsule->InitCapsuleSize(LarchNumbers::CapsuleRadius, LarchNumbers::CapsuleHalfHeight);
	// Characters do not block each other, so two predicted players never rubber-band.
	Capsule->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
	Capsule->SetCollisionResponseToChannel(LARCH_ECC_Projectile, ECR_Overlap);
	Capsule->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);

	// The mesh faces +Y in its own space, feet at the bottom of the capsule.
	GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	GetMesh()->SetLightingChannels(true, true, false); // the second is the soft light beside the camera (World/LarchSky)
	GetMesh()->SetRelativeLocationAndRotation(FVector(0.0, 0.0, -LarchNumbers::CapsuleHalfHeight), FRotator(0.f, -90.f, 0.f));
	GetMesh()->SetAnimationMode(EAnimationMode::AnimationCustomMode);
	GetMesh()->bEnableUpdateRateOptimizations = false;

	bUseControllerRotationPitch = false;
	bUseControllerRotationYaw = true;
	bUseControllerRotationRoll = false;

	UCharacterMovementComponent* Move = GetCharacterMovement();
	Move->bOrientRotationToMovement = false;
	Move->MaxWalkSpeed = 620.f;
	Move->MaxAcceleration = 4200.f;            // full speed in about 0.15 s
	Move->BrakingDecelerationWalking = 3400.f; // stops in about 0.18 s
	Move->GroundFriction = 9.f;
	Move->GravityScale = 2.f;                  // short, decisive jumps
	Move->JumpZVelocity = 760.f;               // about 147 cm high
	Move->AirControl = 0.55f;
	Move->BrakingDecelerationFalling = 300.f;
	JumpMaxCount = 2;
	JumpMaxHoldTime = 0.f;

	CameraBoom = CreateDefaultSubobject<USpringArmComponent>(TEXT("CameraBoom"));
	CameraBoom->SetupAttachment(RootComponent);
	CameraBoom->TargetArmLength = CameraDistance;
	CameraBoom->SocketOffset = ShoulderOffset;
	CameraBoom->bUsePawnControlRotation = true;
	CameraBoom->ProbeSize = 14.f;

	FollowCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("FollowCamera"));
	FollowCamera->SetupAttachment(CameraBoom, USpringArmComponent::SocketName);
	FollowCamera->bUsePawnControlRotation = false;
	FollowCamera->SetFieldOfView(82.f);

	Pieces = CreateDefaultSubobject<ULarchPieceSet>(TEXT("Pieces"));

	auto MakeStandIn = [this](const TCHAR* Name, const FVector& Place, const FVector& Size)
	{
		UStaticMeshComponent* Part = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		Part->SetupAttachment(RootComponent);
		Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Part->SetGenerateOverlapEvents(false);
		Part->SetRelativeLocation(Place);
		Part->SetRelativeScale3D(Size);
		return Part;
	};
	PlaceholderBody = MakeStandIn(TEXT("PlaceholderBody"), FVector::ZeroVector, FVector(0.6, 0.6, 1.84));
	PlaceholderFacing = MakeStandIn(TEXT("PlaceholderFacing"), FVector(34.0, 0.0, 55.0), FVector(0.3, 0.14, 0.14));

	ThrowMark = CreateDefaultSubobject<ULarchMarks>(TEXT("ThrowMark"));
	ThrowMark->SetupAttachment(RootComponent);

	auto Grant = [this](TSubclassOf<UGameplayAbility> Ability, ELarchAbilityInputID InputID)
	{
		FLarchAbilityGrant& New = DefaultAbilities.AddDefaulted_GetRef();
		New.Ability = Ability;
		New.InputID = InputID;
	};
	Grant(ULarchAbility_Flick::StaticClass(), ELarchAbilityInputID::Flick);
	Grant(ULarchAbility_Throw::StaticClass(), ELarchAbilityInputID::Throw);
	Grant(ULarchAbility_Call::StaticClass(), ELarchAbilityInputID::Call);
	Grant(ULarchAbility_Go::StaticClass(), ELarchAbilityInputID::Go);
	Grant(ULarchAbility_Guard::StaticClass(), ELarchAbilityInputID::Guard);
	Grant(ULarchAbility_Dash::StaticClass(), ELarchAbilityInputID::Dash);
	Grant(ULarchAbility_Shape::StaticClass(), ELarchAbilityInputID::Shape);
	Grant(ULarchAbility_HitReact::StaticClass(), ELarchAbilityInputID::None);
}

void ALarchCharacter::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ALarchCharacter, ActState);
	DOREPLIFETIME(ALarchCharacter, bKnockedOut);
	DOREPLIFETIME(ALarchCharacter, bFrozen);
}

void ALarchCharacter::BeginPlay()
{
	Super::BeginPlay();
	FLarchFeel::Get().ApplyTo(*this);
	RefreshOutfit();
}

void ALarchCharacter::Destroyed()
{
	if (HasAuthority() && Pieces)
	{
		Pieces->DestroyPieces();
	}
	Super::Destroyed();
}

// ------------------------------------------------------------------------------------------------
// Who it is
// ------------------------------------------------------------------------------------------------

UAbilitySystemComponent* ALarchCharacter::GetAbilitySystemComponent() const { return AbilitySystem.Get(); }
ULarchAbilitySystemComponent* ALarchCharacter::GetLarchAbilitySystemComponent() const { return AbilitySystem.Get(); }
ULarchCharacterMovementComponent* ALarchCharacter::GetLarchMovement() const { return Cast<ULarchCharacterMovementComponent>(GetCharacterMovement()); }
ULarchAnimInstance* ALarchCharacter::GetLarchAnim() const { return Cast<ULarchAnimInstance>(GetMesh()->GetAnimInstance()); }

uint8 ALarchCharacter::GetSide() const
{
	const ALarchPlayerState* State = GetPlayerState<ALarchPlayerState>();
	return State ? State->GetSide() : 0;
}

ELarchElement ALarchCharacter::GetElement() const
{
	const ALarchPlayerState* State = GetPlayerState<ALarchPlayerState>();
	return State ? State->GetElement() : ELarchElement::Burr;
}

bool ALarchCharacter::IsGuarding() const { return AbilitySystem.IsValid() && AbilitySystem->HasMatchingGameplayTag(LarchTags::State_Guarding); }
bool ALarchCharacter::IsDashing() const { return AbilitySystem.IsValid() && AbilitySystem->HasMatchingGameplayTag(LarchTags::State_Dashing); }
bool ALarchCharacter::IsCommitted() const { return AbilitySystem.IsValid() && AbilitySystem->HasMatchingGameplayTag(LarchTags::State_Committed); }

void ALarchCharacter::RefreshOutfit()
{
	if (GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	const uint8 Side = GetSide();
	const ELarchElement Element = GetElement();
	const int32 Key = Side * 16 + static_cast<int32>(Element);
	if (Key == OutfitKey)
	{
		return;
	}
	OutfitKey = Key;

	// The outfit tells the element, the colour on it tells the side.
	USkeletalMesh* Outfit = LarchAssets::FighterMesh(Element == ELarchElement::Burr ? TEXT("SK_Fighter_A") : TEXT("SK_Fighter_B"));
	PlaceholderBody->SetVisibility(!Outfit);
	PlaceholderFacing->SetVisibility(!Outfit);
	if (Outfit)
	{
		GetMesh()->EmptyOverrideMaterials();
		GetMesh()->SetSkeletalMeshAsset(Outfit);
		if (!GetLarchAnim())
		{
			GetMesh()->SetAnimationMode(EAnimationMode::AnimationBlueprint);
			GetMesh()->SetAnimInstanceClass(ULarchAnimInstance::StaticClass());
		}
		const TArray<FName> Slots = GetMesh()->GetMaterialSlotNames();
		for (int32 Index = 0; Index < Slots.Num(); ++Index)
		{
			if (Slots[Index].ToString().EndsWith(TEXT("_Side")))
			{
				if (UMaterialInstanceDynamic* Cloth = GetMesh()->CreateDynamicMaterialInstance(Index))
				{
					Cloth->SetVectorParameterValue(TEXT("Tint"), LarchSides::Colour(Side));
				}
			}
		}
	}
	else
	{
		PlaceholderBody->SetStaticMesh(LarchAssets::BasicShape(TEXT("Cylinder")));
		PlaceholderFacing->SetStaticMesh(LarchAssets::BasicShape(TEXT("Cube")));
		for (UStaticMeshComponent* Part : { PlaceholderBody.Get(), PlaceholderFacing.Get() })
		{
			if (UMaterialInstanceDynamic* Look = Part->CreateDynamicMaterialInstance(0))
			{
				Look->SetVectorParameterValue(TEXT("Color"), Part == PlaceholderBody ? LarchSides::Colour(Side) * 0.35f : FLinearColor::White);
			}
		}
	}
	ThrowMark->SetSide(Side);
}

// ------------------------------------------------------------------------------------------------
// Ability system link
// ------------------------------------------------------------------------------------------------

void ALarchCharacter::PossessedBy(AController* NewController)
{
	Super::PossessedBy(NewController);
	InitAbilitySystem(); // the server, and the host for its own character
	Pieces->SpawnPieces();
	RefreshOutfit();
}

void ALarchCharacter::OnRep_PlayerState()
{
	Super::OnRep_PlayerState();
	InitAbilitySystem(); // every client, for every character
	RefreshOutfit();
}

void ALarchCharacter::InitAbilitySystem()
{
	ALarchPlayerState* State = GetPlayerState<ALarchPlayerState>();
	ULarchAbilitySystemComponent* ASC = State ? State->GetLarchAbilitySystemComponent() : nullptr;
	if (!ASC)
	{
		return;
	}
	AbilitySystem = ASC;
	ASC->InitAbilityActorInfo(State, this);
	FLarchFeel::Get().ApplyTo(*this);
	if (HasAuthority())
	{
		GrantStartupAbilities();
		if (ULarchAttributeSet* Attributes = State->GetAttributeSet())
		{
			Attributes->OnOutOfHealth.RemoveAll(this);
			Attributes->OnOutOfHealth.AddUObject(this, &ALarchCharacter::HandleOutOfHealth);
		}
	}
	ApplyStateTags();
}

void ALarchCharacter::GrantStartupAbilities()
{
	ULarchAbilitySystemComponent* ASC = AbilitySystem.Get();
	if (!ASC || ASC->bStartupGranted)
	{
		return;
	}
	ASC->bStartupGranted = true;
	for (const FLarchAbilityGrant& Grant : DefaultAbilities)
	{
		if (Grant.Ability)
		{
			ASC->GiveAbility(FGameplayAbilitySpec(Grant.Ability, 1, Grant.InputID == ELarchAbilityInputID::None ? INDEX_NONE : static_cast<int32>(Grant.InputID)));
		}
	}
	ASC->ApplyGameplayEffectToSelf(GetDefault<ULarchGE_Regen>(), 1.f, ASC->MakeEffectContext());
}

void ALarchCharacter::ApplyStateTags()
{
	if (ULarchAbilitySystemComponent* ASC = AbilitySystem.Get())
	{
		ASC->SetLooseGameplayTagCount(LarchTags::State_KnockedOut, bKnockedOut ? 1 : 0);
		ASC->SetLooseGameplayTagCount(LarchTags::State_Frozen, bFrozen ? 1 : 0);
	}
}

void ALarchCharacter::OnRep_MatchState()
{
	ApplyStateTags();
}

// ------------------------------------------------------------------------------------------------
// The match (server)
// ------------------------------------------------------------------------------------------------

void ALarchCharacter::HandleOutOfHealth(AActor* InstigatorActor)
{
	if (bKnockedOut)
	{
		return;
	}
	UE_LOG(LogLarch, Log, TEXT("%s was knocked out by %s."), *GetNameSafe(this), *GetNameSafe(InstigatorActor));
	bKnockedOut = true;
	ApplyStateTags();
	PlayAct(ELarchAct::Knockout);

	// This runs while the damage effect is still being applied, so the abilities end on the next tick.
	GetWorldTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this, [this]()
	{
		if (AbilitySystem.IsValid() && bKnockedOut)
		{
			AbilitySystem->CancelAllAbilities();
		}
	}));
	if (ALarchGameMode* GameMode = GetWorld()->GetAuthGameMode<ALarchGameMode>())
	{
		GameMode->OnFighterDown(this);
	}
}

void ALarchCharacter::SetFrozen(bool bNewFrozen)
{
	bFrozen = bNewFrozen;
	ApplyStateTags();
	if (bFrozen && AbilitySystem.IsValid())
	{
		AbilitySystem->CancelAllAbilities();
	}
}

void ALarchCharacter::ResetForRound(const FVector& Location, const FRotator& Rotation)
{
	ULarchAbilitySystemComponent* ASC = AbilitySystem.Get();
	if (!HasAuthority() || !ASC)
	{
		return;
	}
	bKnockedOut = false;
	ApplyStateTags();
	ASC->CancelAllAbilities();
	ASC->SetNumericAttributeBase(ULarchAttributeSet::GetHealthAttribute(), ASC->GetNumericAttribute(ULarchAttributeSet::GetMaxHealthAttribute()));
	ASC->SetNumericAttributeBase(ULarchAttributeSet::GetDashChargesAttribute(), ASC->GetNumericAttribute(ULarchAttributeSet::GetMaxDashChargesAttribute()));

	GetCharacterMovement()->StopMovementImmediately();
	GetLarchMovement()->SetPace(ELarchPace::Normal);
	TeleportTo(Location, Rotation, false, true);
	if (AController* MyController = GetController())
	{
		MyController->SetControlRotation(Rotation);
		if (APlayerController* Player = Cast<APlayerController>(MyController))
		{
			Player->ClientSetRotation(Rotation, true);
		}
	}
	Pieces->TakeAllInHand();
	PlayAct(ELarchAct::None);
}

// ------------------------------------------------------------------------------------------------
// What others see
// ------------------------------------------------------------------------------------------------

void ALarchCharacter::PlayAct(ELarchAct Act, uint8 Variant)
{
	if (ULarchAnimInstance* Anim = GetLarchAnim())
	{
		Anim->Play(Act, Variant);
	}
	OnAct.Broadcast(Act);
	if (HasAuthority())
	{
		ActState.Act = Act;
		ActState.Variant = Variant;
		++ActState.Count;
	}
}

void ALarchCharacter::OnRep_ActState()
{
	// A player's own machine plays its own moves the moment the button goes down. What the server
	// alone decides must still be shown there.
	const bool bServerDecides = ActState.Act == ELarchAct::Knockout || ActState.Act == ELarchAct::Win || ActState.Act == ELarchAct::Lose;
	if (IsLocallyControlled() && !bServerDecides && ActState.Act != ELarchAct::None)
	{
		return;
	}
	if (ULarchAnimInstance* Anim = GetLarchAnim())
	{
		Anim->Play(ActState.Act, ActState.Variant);
	}
}

uint8 ALarchCharacter::DirectionVariant(const FVector& WorldDirection) const
{
	const FVector Local = GetActorRotation().UnrotateVector(WorldDirection);
	return FMath::Abs(Local.X) >= FMath::Abs(Local.Y) ? (Local.X >= 0.0 ? 0 : 1) : (Local.Y < 0.0 ? 2 : 3);
}

void ALarchCharacter::ShowImpact(ELarchImpact Impact, const FVector& Location, const FVector& Direction, uint8 AttackerSide)
{
	if (HasAuthority())
	{
		MulticastImpact(Impact, Location, Direction.GetSafeNormal(), AttackerSide);
	}
}

void ALarchCharacter::MulticastImpact_Implementation(ELarchImpact Impact, FVector_NetQuantize Location, FVector_NetQuantizeNormal Direction, uint8 AttackerSide)
{
	PlayImpactHere(Impact, Location, Direction, AttackerSide);
}

void ALarchCharacter::PlayImpactHere(ELarchImpact Impact, const FVector& Location, const FVector& Direction, uint8 AttackerSide)
{
	if (GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	ALarchBurst::PlayImpact(this, Impact, Location, Direction, AttackerSide);
	OnImpactSeen.Broadcast(Impact);

	const bool bHurt = Impact == ELarchImpact::Heavy || Impact == ELarchImpact::GuardBroken;
	const bool bGuarded = Impact == ELarchImpact::Guarded || Impact == ELarchImpact::GuardedHeavy;
	ULarchAnimInstance* Anim = GetLarchAnim();
	if (bHurt || Impact == ELarchImpact::GuardedHeavy)
	{
		AddCameraShake(bHurt ? 1.f : 0.55f);
		if (Anim)
		{
			Anim->Stop((bHurt ? 0.07f : 0.045f) * FLarchFeel::Get().HitPause); // both bodies hold still for a moment; that is what weight feels like
		}
	}
	else if (Impact == ELarchImpact::Light)
	{
		AddCameraShake(0.3f);
	}
	if (bGuarded && Anim)
	{
		Anim->Play(ELarchAct::GuardHit, 0);
	}
}

void ALarchCharacter::AddCameraShake(float Strength)
{
	if (IsLocallyControlled() && IsPlayerControlled())
	{
		ShakeStrength = FMath::Min(ShakeStrength + Strength * ULarchUserSettings::GetShakeScale(), 1.5f);
	}
}

void ALarchCharacter::OnJumped_Implementation()
{
	Super::OnJumped_Implementation();
	if (JumpCurrentCount >= 2)
	{
		PlayAct(ELarchAct::JumpDouble);
	}
}

// ------------------------------------------------------------------------------------------------
// Every frame
// ------------------------------------------------------------------------------------------------

void ALarchCharacter::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (GetNetMode() != NM_DedicatedServer)
	{
		RefreshOutfit(); // does nothing unless side or element have changed
	}
	if (!IsLocallyControlled())
	{
		return;
	}
	if (ULarchAbilitySystemComponent* ASC = AbilitySystem.Get())
	{
		ASC->ProcessInputBuffer();

		// Holding the guard button means "guard as soon as you can", also after being hit.
		if (bGuardButtonDown && !IsGuarding() && GetWorld()->GetTimeSeconds() >= NextGuardTry)
		{
			NextGuardTry = GetWorld()->GetTimeSeconds() + 0.08;
			ASC->AbilityInputPressed(ELarchAbilityInputID::Guard);
		}
	}
	if (IsPlayerControlled())
	{
		UpdateCamera(DeltaSeconds);
	}
	UpdateThrowMark();
}

void ALarchCharacter::UpdateCamera(float DeltaSeconds)
{
	ShoulderBlend = FMath::FInterpTo(ShoulderBlend, ShoulderGoal, DeltaSeconds, 9.f);

	// Leaning back a little when running, moving in when guarding or winding up.
	const ELarchPace Pace = GetLarchMovement()->GetPace();
	const float Speed = GetVelocity().Size2D() / 620.f;
	const float Distance = FLarchFeel::Get().CameraDistance + 22.f * FMath::Min(Speed, 1.5f) - (Pace == ELarchPace::Normal ? 0.f : 38.f);
	CameraBoom->TargetArmLength = FMath::FInterpTo(CameraBoom->TargetArmLength, Distance, DeltaSeconds, 6.f);

	const float FieldOfView = ULarchUserSettings::GetFieldOfView() + (IsDashing() ? 7.f : 0.f);
	FollowCamera->SetFieldOfView(FMath::FInterpTo(FollowCamera->FieldOfView, FieldOfView, DeltaSeconds, 12.f));

	// Shake: smooth noise that dies away quickly. Squared, so small knocks stay small.
	ShakeStrength = FMath::Max(ShakeStrength - DeltaSeconds * 2.6f, 0.f);
	const float Shake = FMath::Square(ShakeStrength);
	const float Now = GetWorld()->GetTimeSeconds() * 22.f;
	const FVector Jolt(0.0, FMath::PerlinNoise1D(Now) * 9.0 * Shake, FMath::PerlinNoise1D(Now + 40.f) * 9.0 * Shake);
	CameraBoom->SocketOffset = FVector(ShoulderOffset.X, ShoulderOffset.Y * ShoulderBlend, ShoulderOffset.Z) + Jolt;
	FollowCamera->SetRelativeRotation(FRotator(FMath::PerlinNoise1D(Now + 80.f) * 1.4f * Shake, FMath::PerlinNoise1D(Now + 120.f) * 1.4f * Shake, FMath::PerlinNoise1D(Now + 160.f) * 2.f * Shake));
}

void ALarchCharacter::UpdateThrowMark()
{
	ThrowMark->Begin();
	if (bShowsThrowMark && IsPlayerControlled())
	{
		const FLarchMoveRow& Row = ULarchMoveLibrary::Get(this, TEXT("Throw"));
		const FVector Hand = GetMuzzleLocation(Row.GetMuzzleOffset());
		const FVector Place = Pieces->SolveLanding(Hand, ComputeGroundAim(Row.MinRange, Row.MaxRange));
		const FVector Foot = Place - FVector(0.0, 0.0, ALarchPiece::BodyRadius);
		ThrowMark->AddRing(Foot, LarchRules::RestRadius(GetElement(), 0.f), 14.f, false);
		ThrowMark->AddMark(Foot, 0.f, FVector(14.0, 14.0, 70.0));
	}
	ThrowMark->Commit();
}

// ------------------------------------------------------------------------------------------------
// Aim
// ------------------------------------------------------------------------------------------------

FVector ALarchCharacter::GetMuzzleLocation(const FVector& LocalOffset) const
{
	const FVector Centre = GetActorLocation();
	const FRotator YawOnly(0.f, GetActorRotation().Yaw, 0.f);
	const FVector Muzzle = Centre + YawOnly.RotateVector(LocalOffset);

	// If a wall stands between the body and the muzzle, fire from the body so a shot cannot start behind cover.
	FCollisionQueryParams Params(SCENE_QUERY_STAT(LarchMuzzle), false, this);
	FHitResult Hit;
	const FCollisionObjectQueryParams WorldOnly(ECC_WorldStatic);
	if (GetWorld() && GetWorld()->LineTraceSingleByObjectType(Hit, Centre, Muzzle, WorldOnly, Params))
	{
		return Centre;
	}
	return Muzzle;
}

void ALarchCharacter::ComputeAim(float MaxRange, const FVector& MuzzleLocalOffset, FVector& OutMuzzle, FVector& OutDirection) const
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
	FCollisionQueryParams Params(SCENE_QUERY_STAT(LarchAim), false, this);

	FHitResult Hit;
	const bool bHit = World->LineTraceSingleByObjectType(Hit, TraceStart, TraceEnd, ObjectTypes, Params);
	const FVector AimPoint = bHit ? FVector(Hit.ImpactPoint) : TraceEnd; // with no hit, aim at a point at maximum range

	// Fly from the muzzle towards that point. If the point is so close that this would bend the shot
	// sharply away from the crosshair, fly along the view direction instead.
	const FVector FromMuzzle = (AimPoint - OutMuzzle).GetSafeNormal();
	OutDirection = FVector::DotProduct(FromMuzzle, ViewDirection) > 0.5f ? FromMuzzle : ViewDirection;
}

FVector ALarchCharacter::ClampGroundAim(const FVector& Fighter, const FVector& Wanted, float MinRange, float MaxRange)
{
	FVector Way(Wanted.X - Fighter.X, Wanted.Y - Fighter.Y, 0.0);
	const double Distance = Way.Size();
	Way = Distance > 1.0 ? Way / Distance : FVector::ForwardVector;
	FVector Place = Fighter + Way * FMath::Clamp(Distance, static_cast<double>(MinRange), static_cast<double>(MaxRange));
	Place.Z = Wanted.Z;
	return Place;
}

FVector ALarchCharacter::ComputeGroundAim(float MinRange, float MaxRange) const
{
	const AController* MyController = GetController();
	const UWorld* World = GetWorld();
	const FVector Feet = GetActorLocation() - FVector(0.0, 0.0, LarchNumbers::CapsuleHalfHeight);
	if (!MyController || !World)
	{
		return Feet + GetActorForwardVector() * MinRange;
	}
	FVector Eye;
	FRotator View;
	MyController->GetPlayerViewPoint(Eye, View);
	const FVector Look = View.Vector();
	const float Depth = FMath::Max(FVector::DotProduct(GetActorLocation() - Eye, Look), 0.f);

	FCollisionObjectQueryParams ObjectTypes(ECC_WorldStatic);
	ObjectTypes.AddObjectTypesToQuery(ECC_Pawn);
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(LarchGroundAim), false, this);
	FHitResult Hit;
	FVector Wanted = Eye + Look * (Depth + MaxRange);
	if (World->LineTraceSingleByObjectType(Hit, Eye + Look * Depth, Eye + Look * (Depth + MaxRange * 1.5f), ObjectTypes, Params))
	{
		Wanted = Hit.ImpactPoint;
		if (Hit.GetActor() && Hit.GetActor()->IsA<APawn>())
		{
			// Pointing at a fighter means: at their feet.
			Wanted = Hit.GetActor()->GetActorLocation() - FVector(0.0, 0.0, LarchNumbers::CapsuleHalfHeight);
		}
	}
	else
	{
		Wanted.Z = Feet.Z;
	}
	return ClampGroundAim(Feet, Wanted, MinRange, MaxRange);
}

// ------------------------------------------------------------------------------------------------
// Input
// ------------------------------------------------------------------------------------------------

void ALarchCharacter::PawnClientRestart()
{
	Super::PawnClientRestart();

	const APlayerController* PlayerController = Cast<APlayerController>(GetController());
	const ULocalPlayer* LocalPlayer = PlayerController ? PlayerController->GetLocalPlayer() : nullptr;
	if (UEnhancedInputLocalPlayerSubsystem* InputSubsystem = LocalPlayer ? LocalPlayer->GetSubsystem<UEnhancedInputLocalPlayerSubsystem>() : nullptr)
	{
		BuildRuntimeInput();
		InputSubsystem->ClearAllMappings(); // only one fighter at a time has the keys
		InputSubsystem->AddMappingContext(MappingContext, 0);
	}
}

void ALarchCharacter::BuildRuntimeInput()
{
	if (MappingContext)
	{
		return;
	}
	MappingContext = NewObject<UInputMappingContext>(this, TEXT("IMC_Larch"));
	Actions.Reset();
	auto MakeAction = [this](const TCHAR* Name, EInputActionValueType ValueType)
	{
		UInputAction* Action = NewObject<UInputAction>(this, FName(Name));
		Action->ValueType = ValueType;
		Actions.Add(Action);
		return Action;
	};
	// A key gives a value on the X axis. "Swizzle" moves it to the Y axis, "Negate" flips its sign.
	auto MapKey = [this](const UInputAction* Action, const FKey& Key, bool bToYAxis = false, bool bNegate = false, bool bDeadZone = false)
	{
		FEnhancedActionKeyMapping& Mapping = MappingContext->MapKey(Action, Key);
		if (bDeadZone) { Mapping.Modifiers.Add(NewObject<UInputModifierDeadZone>(MappingContext)); }
		if (bToYAxis) { Mapping.Modifiers.Add(NewObject<UInputModifierSwizzleAxis>(MappingContext)); }
		if (bNegate) { Mapping.Modifiers.Add(NewObject<UInputModifierNegate>(MappingContext)); }
	};

	// The order matters: SetupPlayerInputComponent binds by position in this list.
	const UInputAction* Move = MakeAction(TEXT("IA_Move"), EInputActionValueType::Axis2D);
	MapKey(Move, EKeys::W, true, false);
	MapKey(Move, EKeys::S, true, true);
	MapKey(Move, EKeys::D, false, false);
	MapKey(Move, EKeys::A, false, true);
	MapKey(Move, EKeys::Gamepad_Left2D, false, false, true);
	const UInputAction* LookMouse = MakeAction(TEXT("IA_LookMouse"), EInputActionValueType::Axis2D);
	MapKey(LookMouse, EKeys::Mouse2D);
	const UInputAction* LookStick = MakeAction(TEXT("IA_LookStick"), EInputActionValueType::Axis2D);
	MapKey(LookStick, EKeys::Gamepad_Right2D, false, false, true);

	auto MakeButton = [&](const TCHAR* Name, std::initializer_list<FKey> Keys)
	{
		const UInputAction* Button = MakeAction(Name, EInputActionValueType::Boolean);
		for (const FKey& Key : Keys)
		{
			MapKey(Button, Key);
		}
	};
	MakeButton(TEXT("IA_Jump"), { EKeys::SpaceBar, EKeys::Gamepad_FaceButton_Bottom });
	MakeButton(TEXT("IA_SwapShoulder"), { EKeys::V, EKeys::Gamepad_RightThumbstick });
	MakeButton(TEXT("IA_Flick"), { EKeys::LeftMouseButton, EKeys::Gamepad_RightTrigger });
	MakeButton(TEXT("IA_Throw"), { EKeys::RightMouseButton, EKeys::Gamepad_LeftTrigger });
	MakeButton(TEXT("IA_Call"), { EKeys::Q, EKeys::Gamepad_LeftShoulder });
	MakeButton(TEXT("IA_Go"), { EKeys::E, EKeys::Gamepad_FaceButton_Top });
	MakeButton(TEXT("IA_Guard"), { EKeys::LeftControl, EKeys::F, EKeys::Gamepad_RightShoulder });
	MakeButton(TEXT("IA_Dash"), { EKeys::LeftShift, EKeys::Gamepad_FaceButton_Right });
	MakeButton(TEXT("IA_Shape"), { EKeys::R, EKeys::Gamepad_FaceButton_Left });
}

void ALarchCharacter::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);
	UEnhancedInputComponent* Input = Cast<UEnhancedInputComponent>(PlayerInputComponent);
	if (!Input)
	{
		UE_LOG(LogLarch, Error, TEXT("%s needs an Enhanced Input component. Check DefaultInput.ini."), *GetNameSafe(this));
		return;
	}
	BuildRuntimeInput();

	Input->BindAction(Actions[0], ETriggerEvent::Triggered, this, &ALarchCharacter::OnMove);
	Input->BindAction(Actions[1], ETriggerEvent::Triggered, this, &ALarchCharacter::OnLookMouse);
	Input->BindAction(Actions[2], ETriggerEvent::Triggered, this, &ALarchCharacter::OnLookStick);
	Input->BindAction(Actions[3], ETriggerEvent::Started, this, &ALarchCharacter::OnJumpPressed);
	Input->BindAction(Actions[3], ETriggerEvent::Completed, this, &ALarchCharacter::OnJumpReleased);
	Input->BindAction(Actions[4], ETriggerEvent::Started, this, &ALarchCharacter::OnSwapShoulder);

	const ELarchAbilityInputID Buttons[] = { ELarchAbilityInputID::Flick, ELarchAbilityInputID::Throw, ELarchAbilityInputID::Call, ELarchAbilityInputID::Go,
		ELarchAbilityInputID::Guard, ELarchAbilityInputID::Dash, ELarchAbilityInputID::Shape };
	for (int32 Index = 0; Index < UE_ARRAY_COUNT(Buttons); ++Index)
	{
		Input->BindAction(Actions[5 + Index], ETriggerEvent::Started, this, &ALarchCharacter::OnAbilityInputPressed, static_cast<int32>(Buttons[Index]));
		Input->BindAction(Actions[5 + Index], ETriggerEvent::Completed, this, &ALarchCharacter::OnAbilityInputReleased, static_cast<int32>(Buttons[Index]));
	}
}

void ALarchCharacter::OnMove(const FInputActionValue& Value)
{
	if (const AController* MyController = GetController())
	{
		const FVector2D Input = Value.Get<FVector2D>();
		const FRotationMatrix YawMatrix(FRotator(0.f, MyController->GetControlRotation().Yaw, 0.f));
		AddMovementInput(YawMatrix.GetUnitAxis(EAxis::X), Input.Y);
		AddMovementInput(YawMatrix.GetUnitAxis(EAxis::Y), Input.X);
	}
}

void ALarchCharacter::OnLookMouse(const FInputActionValue& Value)
{
	// Enhanced Input already scales the mouse by the engine's 0.07; 2.5 gives Epic's third-person feel.
	const FVector2D Input = Value.Get<FVector2D>() * 2.5 * ULarchUserSettings::GetLookSpeed();
	AddControllerYawInput(Input.X);
	AddControllerPitchInput(Input.Y * (ULarchUserSettings::IsLookInverted() ? -1.0 : 1.0));
}

void ALarchCharacter::OnLookStick(const FInputActionValue& Value)
{
	const FVector2D Input = Value.Get<FVector2D>() * 200.0 * GetWorld()->GetDeltaSeconds() * ULarchUserSettings::GetLookSpeed();
	AddControllerYawInput(Input.X);
	AddControllerPitchInput(Input.Y * (ULarchUserSettings::IsLookInverted() ? -1.0 : 1.0));
}

void ALarchCharacter::OnJumpPressed() { Jump(); }
void ALarchCharacter::OnJumpReleased() { StopJumping(); }
void ALarchCharacter::OnSwapShoulder() { ShoulderGoal = -ShoulderGoal; }

void ALarchCharacter::OnAbilityInputPressed(int32 InputID)
{
	bGuardButtonDown |= InputID == static_cast<int32>(ELarchAbilityInputID::Guard);
	if (ULarchAbilitySystemComponent* ASC = AbilitySystem.Get())
	{
		ASC->AbilityInputPressed(static_cast<ELarchAbilityInputID>(InputID));
	}
}

void ALarchCharacter::OnAbilityInputReleased(int32 InputID)
{
	bGuardButtonDown &= InputID != static_cast<int32>(ELarchAbilityInputID::Guard);
	if (ULarchAbilitySystemComponent* ASC = AbilitySystem.Get())
	{
		ASC->AbilityInputReleased(static_cast<ELarchAbilityInputID>(InputID));
	}
}
