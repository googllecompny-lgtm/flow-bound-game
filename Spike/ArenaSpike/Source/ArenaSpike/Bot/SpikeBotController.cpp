#include "Bot/SpikeBotController.h"
#include "Abilities/SpikeAbilitySystemComponent.h"
#include "Abilities/SpikeAttributeSet.h"
#include "ArenaSpike.h"
#include "Character/SpikeCharacter.h"
#include "Combat/SpikeMoveData.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Player/SpikePlayerState.h"
#include "SpikeGameplayTags.h"

namespace
{
	const FName LightShotRow(TEXT("LightShot"));
	const FName HeavyShotRow(TEXT("HeavyShot"));
	const FName DashRow(TEXT("Dash"));

	/** Turns a level direction by this many degrees, clockwise seen from above. */
	FVector TurnFlat(const FVector& Direction, float Degrees)
	{
		return Direction.RotateAngleAxis(Degrees, FVector::UpVector);
	}

	/** A wait that is not always the same length, so the bot has no rhythm to learn. */
	float Vary(float Seconds)
	{
		return Seconds * FMath::FRandRange(0.6f, 1.4f);
	}
}

ASpikeBotController::ASpikeBotController()
{
	// The ability system lives on the PlayerState, and bots use the same code path as players.
	bWantsPlayerState = true;
}

void ASpikeBotController::SetLevel(ESpikeBotLevel NewLevel)
{
	Level = NewLevel;
	Skill = FSpikeBotSkill::Load(NewLevel);
	NextDashTime = Now() + Vary(Skill.DashInterval); // the first one was planned before the level was known
	UE_LOG(LogArenaSpike, Log, TEXT("%s: ready. Reaction %.2f s, aim error up to %.1f degrees, turns %.0f degrees/s, likes %.0f m +- %.1f."),
		*Describe(), Skill.ReactionTime, Skill.AimErrorDegrees, Skill.TurnRateDegrees, Skill.PreferredDistance / 100.f, Skill.DistanceSlack / 100.f);
}

void ASpikeBotController::OnPossess(APawn* InPawn)
{
	// Super links the character to its ability system (ASpikeCharacter::PossessedBy).
	Super::OnPossess(InPawn);

	Self = Cast<ASpikeCharacter>(InPawn);
	Abilities = Self.IsValid() ? Self->GetSpikeAbilitySystemComponent() : nullptr;
	Tally = FTally();
	ForgetFight();

	if (Self.IsValid())
	{
		WantedView = Self->GetActorRotation();
		SetControlRotation(WantedView);
		LastLocation = Self->GetActorLocation();
		NextSummaryTime = Now() + SummarySeconds;
	}

	const ASpikePlayerState* MyState = GetPlayerState<ASpikePlayerState>();
	if (USpikeAttributeSet* Attributes = MyState ? MyState->GetAttributeSet() : nullptr)
	{
		Attributes->OnOutOfHealth.RemoveAll(this);
		Attributes->OnOutOfHealth.AddUObject(this, &ASpikeBotController::OnKnockedOut);
	}
}

void ASpikeBotController::OnUnPossess()
{
	ReleaseButtons(true);
	SetTarget(nullptr);

	const ASpikePlayerState* MyState = GetPlayerState<ASpikePlayerState>();
	if (USpikeAttributeSet* Attributes = MyState ? MyState->GetAttributeSet() : nullptr)
	{
		Attributes->OnOutOfHealth.RemoveAll(this);
	}

	Self = nullptr;
	Abilities = nullptr;
	Super::OnUnPossess();
}

// ------------------------------------------------------------------------------------------------
// One thought
// ------------------------------------------------------------------------------------------------

void ASpikeBotController::Tick(float DeltaSeconds)
{
	// The controller ticks before its character's movement (AController::AddPawnTickDependency), so
	// what is decided here is walked in the same frame.
	Think(DeltaSeconds);

	// Super calls UpdateControlRotation, which turns the view towards WantedView.
	Super::Tick(DeltaSeconds);
}

void ASpikeBotController::Think(float DeltaSeconds)
{
	if (!Self.IsValid() || !Abilities.IsValid())
	{
		return;
	}

	// Distance walked, for the log. A jump of several metres in one tick is the knockout reset.
	const FVector Location = Self->GetActorLocation();
	const double Step = FVector::Dist2D(Location, LastLocation);
	Tally.Walked += Step < 300.0 ? Step : 0.0;
	LastLocation = Location;

	if (SummarySeconds > 0.f && Now() >= NextSummaryTime)
	{
		LogSummary();
		NextSummaryTime = Now() + SummarySeconds;
	}

	ReleaseButtons(false);

	// Stunned: hands off everything, and hold the view where it is. The abilities and the movement
	// component refuse a stunned character anyway; the bot does not even try.
	if (Abilities->HasMatchingGameplayTag(SpikeTags::State_Stunned))
	{
		if (!bStunned)
		{
			bStunned = true;
			++Tally.Stuns;
			ReleaseButtons(true);
			bDashNextTick = false;
			HeavyAimUntil = 0.0;
			WantedView = GetControlRotation();
		}
		return;
	}
	if (bStunned)
	{
		// Awake again. A person needs a moment to pick up where they were.
		bStunned = false;
		NextShotTime = FMath::Max(NextShotTime, Now() + Skill.ReactionTime * 0.5);
		ProgressSince = Now();
		ProgressFrom = Location;
	}

	if (Now() < ActAgainTime)
	{
		return;
	}

	ChooseTarget();
	if (!Target.IsValid())
	{
		return; // alone in the arena: stand and wait
	}

	UpdateSight();
	Aim(DeltaSeconds);
	Walk();
	DashSometimes();
	ShootWhenReady();
}

void ASpikeBotController::ChooseTarget()
{
	if (Target.IsValid() && Now() < NextTargetTime)
	{
		return;
	}
	NextTargetTime = Now() + 0.5;

	ASpikeCharacter* Nearest = nullptr;
	double NearestDistance = TNumericLimits<double>::Max();
	for (TActorIterator<ASpikeCharacter> It(GetWorld()); It; ++It)
	{
		if (*It == Self.Get() || !IsValid(*It))
		{
			continue;
		}

		// The present target counts as a fifth nearer than it is. Otherwise a bot between two
		// characters would turn from one to the other all the time.
		const double Distance = FVector::Dist(It->GetActorLocation(), Self->GetActorLocation()) * (*It == Target.Get() ? 0.8 : 1.0);
		if (Distance < NearestDistance)
		{
			Nearest = *It;
			NearestDistance = Distance;
		}
	}

	if (Nearest != Target.Get())
	{
		SetTarget(Nearest);
	}
}

void ASpikeBotController::SetTarget(ASpikeCharacter* NewTarget)
{
	if (UAbilitySystemComponent* OldAbilities = Target.IsValid() ? Target->GetAbilitySystemComponent() : nullptr)
	{
		OldAbilities->GetGameplayAttributeValueChangeDelegate(USpikeAttributeSet::GetHealthAttribute()).Remove(TargetHealthHandle);
	}
	TargetHealthHandle.Reset();

	Target = NewTarget;
	bSeesTarget = false;
	bShotIsClear = false;

	if (UAbilitySystemComponent* NewAbilities = NewTarget ? NewTarget->GetAbilitySystemComponent() : nullptr)
	{
		// Only to count hits for the log.
		TargetHealthHandle = NewAbilities->GetGameplayAttributeValueChangeDelegate(USpikeAttributeSet::GetHealthAttribute())
			.AddUObject(this, &ASpikeBotController::OnTargetHealthChanged);
	}
}

void ASpikeBotController::ForgetFight()
{
	bSeesTarget = false;
	bShotIsClear = false;
	bDashNextTick = false;
	bResting = false;
	HeavyAimUntil = 0.0;
	DetourSide = 0.f;
	EscapeUntil = 0.0;
	Move = ESpikeBotMove::Approach;
	ProgressSince = Now();
	ProgressFrom = Self.IsValid() ? Self->GetActorLocation() : FVector::ZeroVector;
	LastNoShotTime = Now();
	NearWithoutShotSince = Now();
	NextDashTime = Now() + Vary(Skill.DashInterval);
}

void ASpikeBotController::OnTargetHealthChanged(const FOnAttributeChangeData& Data)
{
	if (Data.NewValue < Data.OldValue)
	{
		++Tally.TargetHurt;
	}
}

void ASpikeBotController::OnKnockedOut(AActor* InstigatorActor)
{
	// The character refills itself and goes back to its start on the next tick
	// (ASpikeCharacter::ResetAfterKnockout). Start the fight afresh from there.
	++Tally.KnockedOut;
	ReleaseButtons(true);
	ForgetFight();
	ActAgainTime = Now() + 0.5;
	UE_LOG(LogArenaSpike, Log, TEXT("%s: knocked out, starting again."), *Describe());
}

// ------------------------------------------------------------------------------------------------
// Seeing and aiming
// ------------------------------------------------------------------------------------------------

bool ASpikeBotController::IsClear(const FVector& From, const FVector& To, float Radius) const
{
	// Level geometry only: characters and shots do not hide anything.
	FCollisionObjectQueryParams ObjectTypes;
	ObjectTypes.AddObjectTypesToQuery(ECC_WorldStatic);
	ObjectTypes.AddObjectTypesToQuery(ECC_WorldDynamic);
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(SpikeBotSight), false, Self.Get());

	FHitResult Hit;
	return Radius > 0.f
		? !GetWorld()->SweepSingleByObjectType(Hit, From, To, FQuat::Identity, ObjectTypes, FCollisionShape::MakeSphere(Radius), Params)
		: !GetWorld()->LineTraceSingleByObjectType(Hit, From, To, ObjectTypes, Params);
}

void ASpikeBotController::UpdateSight()
{
	const FVector Eye = Self->GetPawnViewLocation();
	const FVector TargetCentre = Target->GetActorLocation();
	const FSpikeMoveRow* Light = USpikeMoveLibrary::FindMove(this, LightShotRow);
	const FVector Muzzle = Self->GetMuzzleLocation(Light ? Light->GetMuzzleOffset() : FVector::ZeroVector);
	const float ShotRadius = Light ? Light->ProjectileRadius : 10.f;

	// Two points on the target: the middle, and the head, which shows over a low wall.
	bool bVisibleNow = false;
	bShotIsClear = false;
	for (const float Height : { 0.f, 60.f })
	{
		const FVector Point = TargetCentre + FVector(0.0, 0.0, Height);
		bVisibleNow |= IsClear(Eye, Point, 0.f);

		// The eye is above and beside the point a shot leaves from, so the shot needs its own check.
		if (!bShotIsClear && IsClear(Muzzle, Point, ShotRadius))
		{
			bShotIsClear = true;
			AimHeight = Height;
		}
	}

	if (bVisibleNow)
	{
		if (!bSeesTarget)
		{
			bSeesTarget = true;
			SeenSince = Now();
			UE_LOG(LogArenaSpike, Log, TEXT("%s: sees %s at %.1f m, standing at %s%s."), *Describe(), *GetNameSafe(Target.Get()),
				FVector::Dist(Eye, TargetCentre) / 100.0, *Self->GetActorLocation().ToCompactString(),
				bEverSawTarget ? TEXT("") : *FString::Printf(TEXT(", for the first time, after walking %.0f m"), Tally.Walked / 100.0));
			bEverSawTarget = true;
		}
		LastSeenTime = Now();
	}
	else if (bSeesTarget && Now() - LastSeenTime > SightMemorySeconds)
	{
		bSeesTarget = false;
		UE_LOG(LogArenaSpike, Log, TEXT("%s: lost sight of %s."), *Describe(), *GetNameSafe(Target.Get()));
	}
}

void ASpikeBotController::Aim(float DeltaSeconds)
{
	const FVector Eye = Self->GetPawnViewLocation();
	const FVector TargetCentre = Target->GetActorLocation();

	if (!bSeesTarget)
	{
		// Look level, towards where the target must be. No lead and no pitch: it is a guess.
		WantedView = FRotator(0.f, (TargetCentre - Eye).Rotation().Yaw, 0.f);
		return;
	}

	const FSpikeMoveRow* Row = USpikeMoveLibrary::FindMove(this, Now() < HeavyAimUntil ? HeavyShotRow : LightShotRow);
	if (!Row)
	{
		return;
	}

	// The shot leaves at the end of its wind-up and is aimed at that moment (OnStartupElapsed in the
	// shot's ability). The bot keeps correcting its view until then, so only the flight needs a lead.
	// A jumping target's rise and fall is left out: where it lands is anybody's guess.
	FVector TargetVelocity = Target->GetVelocity();
	if (Target->GetCharacterMovement()->IsFalling())
	{
		TargetVelocity.Z = 0.0;
	}
	// A dash or a push from a hit is over long before the shot arrives. Leading a target by its dash
	// speed (four times its walk) would aim metres past the place where the dash ends.
	TargetVelocity = TargetVelocity.GetClampedToMaxSize(Target->GetCharacterMovement()->GetMaxSpeed());
	const FVector Muzzle = Self->GetMuzzleLocation(Row->GetMuzzleOffset());
	const float Gravity = -GetWorld()->GetGravityZ() * Row->ProjectileGravityScale;
	float FlightSeconds = 0.f;
	const FVector AimPoint = SpikeBotRules::SolveAimPoint(Muzzle, TargetCentre + FVector(0.0, 0.0, AimHeight), TargetVelocity, Row->ProjectileSpeed, Gravity, FlightSeconds);

	// The mistake wanders instead of jumping, so the view drifts around the target like a hand does.
	if (Now() >= NextAimErrorTime)
	{
		NextAimErrorTime = Now() + Vary(0.6f);
		AimErrorGoal = FMath::RandPointInCircle(Skill.AimErrorDegrees);
	}
	AimError = FMath::Vector2DInterpTo(AimError, AimErrorGoal, DeltaSeconds, 6.f);

	WantedView = (AimPoint - Eye).Rotation();
	WantedView.Yaw += AimError.X;
	WantedView.Pitch = FMath::Clamp(WantedView.Pitch + AimError.Y, -80.0, 80.0);
}

void ASpikeBotController::UpdateControlRotation(float DeltaTime, bool bUpdatePawn)
{
	// Super is not called. It would overwrite the view with the character's own rotation and set the
	// pitch to zero (AAIController::UpdateControlRotation).
	APawn* MyPawn = GetPawn();
	if (!MyPawn)
	{
		return;
	}

	SetControlRotation(SpikeBotRules::TurnTowards(GetControlRotation(), WantedView, Skill.TurnRateDegrees, DeltaTime));

	if (bUpdatePawn)
	{
		// The character takes over the yaw only, as it does for a player (bUseControllerRotationYaw).
		MyPawn->FaceRotation(GetControlRotation(), DeltaTime);
	}
}

// ------------------------------------------------------------------------------------------------
// Walking
// ------------------------------------------------------------------------------------------------

void ASpikeBotController::Walk()
{
	const FVector Location = Self->GetActorLocation();
	FVector ToTarget = Target->GetActorLocation() - Location;
	ToTarget.Z = 0.0;
	const float Distance = ToTarget.Size();
	if (!ToTarget.Normalize())
	{
		ToTarget = Self->GetActorForwardVector(); // exactly above or below the target
	}

	const bool bHasShot = bSeesTarget && bShotIsClear;
	if (!bHasShot)
	{
		LastNoShotTime = Now();
	}

	// Without a clear shot the distance does not matter: go and find one. And when the shot opens
	// while it comes round a corner, walk on for a moment. On the very edge of cover the shot opens
	// and closes from one tick to the next, and the bot would turn on the spot each time.
	const bool bOutOfCover = bHasShot && (Move != ESpikeBotMove::Approach || Now() - LastNoShotTime >= ClearOfCoverSeconds);
	const ESpikeBotMove NewMove = bOutOfCover
		? SpikeBotRules::ChooseMove(Distance, Skill.PreferredDistance, Skill.DistanceSlack, Move)
		: ESpikeBotMove::Approach;
	if (NewMove != Move)
	{
		Move = NewMove;
		DetourSide = 0.f;
		ProgressSince = Now();
		ProgressFrom = Location;
	}

	if (Now() >= NextStrafeChange)
	{
		NextStrafeChange = Now() + Vary(1.6f);
		StrafeSide = FMath::RandBool() ? 1.f : -1.f;
	}

	FVector Wanted = ToTarget;
	if (Move != ESpikeBotMove::Approach)
	{
		// Backing off is back and to the side, a harder target than straight back.
		const float Angle = Move == ESpikeBotMove::Strafe ? 90.f : 135.f;
		if (!KeepsShot(TurnFlat(ToTarget, Angle * StrafeSide)) && KeepsShot(TurnFlat(ToTarget, -Angle * StrafeSide)))
		{
			StrafeSide = -StrafeSide; // that way is behind cover, the other way is not
			NextStrafeChange = Now() + Vary(1.6f);
		}
		Wanted = TurnFlat(ToTarget, Angle * StrafeSide);
	}

	// Near the target, but no shot at it. Coming closer goes round what is in the way, and that can
	// go on for ever: round a block whose top the target stands on, or round a block with another
	// bot on the far side of it doing the same. The progress check below does not see it, because
	// the bot is walking at full speed.
	if (bHasShot || Now() < EscapeUntil || Distance > Skill.PreferredDistance + Skill.DistanceSlack)
	{
		NearWithoutShotSince = Now();
	}
	else if (Now() - NearWithoutShotSince >= (IsTargetAbove() ? PatienceBelowSeconds : PatienceSeconds))
	{
		ChangePlan(ToTarget);
	}
	if (Now() < EscapeUntil)
	{
		Wanted = EscapeDirection;
	}

	Self->AddMovementInput(Steer(Wanted), 1.f);

	// Coming closer, but still in the same place? Then the feelers are being fooled by a corner.
	if (Move == ESpikeBotMove::Approach && Now() - ProgressSince >= ProgressCheckSeconds)
	{
		if (FVector::Dist2D(Location, ProgressFrom) < ProgressMinDistance)
		{
			TrySomethingElse();
		}
		ProgressSince = Now();
		ProgressFrom = Location;
	}

	if (JumpReleaseTime > 0.0 && Now() >= JumpReleaseTime)
	{
		JumpReleaseTime = 0.0;
		Self->StopJumping();
	}
}

FVector ASpikeBotController::Steer(const FVector& Wanted)
{
	float Distance = 0.f;
	const EPath Ahead = Feel(Wanted, FeelerLength, Distance);
	if (Ahead == EPath::Free)
	{
		DetourSide = 0.f;
		return Wanted;
	}
	if (Ahead == EPath::Low)
	{
		if (Distance <= JumpDistance)
		{
			JumpNow();
		}
		return Wanted;
	}

	// A wall. Decide once which way to go round it and stay with that until the way ahead is free.
	// Deciding again every tick would make the bot tremble in front of the middle of the wall.
	if (DetourSide == 0.f)
	{
		DetourSide = FMath::RandBool() ? 1.f : -1.f;
		for (float Angle = 30.f; Angle <= 90.f; Angle += 30.f)
		{
			float Unused = 0.f;
			const bool bRight = Feel(TurnFlat(Wanted, Angle), FeelerLength * 2.f, Unused) != EPath::Blocked;
			const bool bLeft = Feel(TurnFlat(Wanted, -Angle), FeelerLength * 2.f, Unused) != EPath::Blocked;
			if (bRight != bLeft)
			{
				DetourSide = bRight ? 1.f : -1.f;
				break;
			}
			if (bRight)
			{
				break; // both open: as good as each other
			}
		}
	}

	// The smallest turn to that side that is open. That walks along the wall at a short distance.
	for (int32 Attempt = 0; Attempt < 2; ++Attempt)
	{
		for (float Angle = 20.f; Angle <= 160.f; Angle += 20.f)
		{
			const FVector Direction = TurnFlat(Wanted, Angle * DetourSide);
			const EPath Path = Feel(Direction, FeelerLength, Distance);
			if (Path == EPath::Blocked)
			{
				continue;
			}
			if (Path == EPath::Low && Distance <= JumpDistance)
			{
				JumpNow();
			}
			return Direction;
		}
		DetourSide = -DetourSide; // a dead end on this side
	}

	return -Wanted;
}

ASpikeBotController::EPath ASpikeBotController::Feel(const FVector& Direction, float Length, float& OutDistance) const
{
	const UCapsuleComponent* Capsule = Self->GetCapsuleComponent();
	const float HalfHeight = Capsule->GetScaledCapsuleHalfHeight();
	const float Radius = Capsule->GetScaledCapsuleRadius() - 4.f; // a little slimmer, so a wall beside the bot is not "in front"
	const float WalkableZ = Self->GetCharacterMovement()->GetWalkableFloorZ();
	const FVector Feet = Self->GetActorLocation() - FVector(0.0, 0.0, HalfHeight);

	// The body without its lowest part. What is lower than a step does not block walking.
	auto IsOpenAbove = [&](float Lift, float& OutHitDistance) -> bool
	{
		const float BodyHalfHeight = FMath::Max((HalfHeight * 2.f - Lift) * 0.5f, Radius);
		const FVector From = Feet + FVector(0.0, 0.0, Lift + BodyHalfHeight);
		const FCollisionQueryParams Params(SCENE_QUERY_STAT(SpikeBotFeeler), false, Self.Get());

		FHitResult Hit;
		// The Pawn channel: exactly what stops a walking character. Other characters do not.
		const bool bHit = GetWorld()->SweepSingleByChannel(Hit, From, From + Direction * Length, FQuat::Identity, ECC_Pawn,
			FCollisionShape::MakeCapsule(Radius, BodyHalfHeight), Params);
		OutHitDistance = bHit ? Hit.Distance : Length;

		// A ramp is touched too, but it can be walked up. And a feeler that starts inside something
		// knows nothing; leave that case to the progress check.
		return !bHit || Hit.bStartPenetrating || Hit.ImpactNormal.Z >= WalkableZ;
	};

	const float StepHeight = Self->GetCharacterMovement()->MaxStepHeight + 5.f;
	if (IsOpenAbove(StepHeight, OutDistance))
	{
		// Nothing in the way, but is there anything to walk on? The arena has walls all round it.
		// The bare level (?Arena=0) ends in thin air.
		const float Ahead = FMath::Min(Length, FeelerLength);
		if (HasFloorBelow(Self->GetActorLocation() + Direction * Ahead))
		{
			return EPath::Free;
		}
		OutDistance = 0.f;
		return EPath::Blocked;
	}

	float DistanceAbove = 0.f;
	return IsOpenAbove(JumpableHeight, DistanceAbove) ? EPath::Low : EPath::Blocked;
}

void ASpikeBotController::TrySomethingElse()
{
	++Tally.Stuck;

	// Walk for a moment in the most open of a few random directions, then come back to the task and
	// go round the other way.
	float BestLength = -1.f;
	const float FirstAngle = FMath::FRandRange(0.f, 360.f);
	for (int32 Index = 0; Index < 6; ++Index)
	{
		const FVector Direction = TurnFlat(FVector::ForwardVector, FirstAngle + Index * 60.f);
		float Length = 0.f;
		if (Feel(Direction, FeelerLength * 3.f, Length) == EPath::Free)
		{
			Length = FeelerLength * 3.f;
		}
		if (Length > BestLength)
		{
			BestLength = Length;
			EscapeDirection = Direction;
		}
	}
	EscapeUntil = Now() + 0.8;
	DetourSide = DetourSide != 0.f ? -DetourSide : 0.f;
	JumpNow();

	UE_LOG(LogArenaSpike, Log, TEXT("%s: no progress at %s, trying another way."), *Describe(), *Self->GetActorLocation().ToCompactString());
}

void ASpikeBotController::ChangePlan(const FVector& ToTarget)
{
	++Tally.NewPlans;

	// Three things a person would try: step back to see over the edge, step aside, or turn round and
	// go the other way about. Stepping back is the only one that helps against a target high above.
	// Chance decides, so that two bots do not go on mirroring each other.
	const float Dice = IsTargetAbove() ? 0.f : FMath::FRand();
	if (Dice < 0.7f)
	{
		EscapeDirection = Dice < 0.4f ? -ToTarget : TurnFlat(ToTarget, FMath::RandBool() ? 90.f : -90.f);
		EscapeUntil = Now() + Vary(1.f);
	}
	DetourSide = FMath::RandBool() ? 1.f : -1.f;
	NearWithoutShotSince = Now();
}

bool ASpikeBotController::IsTargetAbove() const
{
	return Target->GetActorLocation().Z - Self->GetActorLocation().Z > JumpableHeight;
}

bool ASpikeBotController::KeepsShot(const FVector& Direction) const
{
	const FSpikeMoveRow* Light = USpikeMoveLibrary::FindMove(this, LightShotRow);
	const FVector Muzzle = Self->GetMuzzleLocation(Light ? Light->GetMuzzleOffset() : FVector::ZeroVector);
	return IsClear(Muzzle + Direction * LookAheadDistance, Target->GetActorLocation() + FVector(0.0, 0.0, AimHeight), Light ? Light->ProjectileRadius : 10.f);
}

bool ASpikeBotController::HasFloorBelow(const FVector& Point) const
{
	// Ten metres is far more than any drop inside an arena.
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(SpikeBotFloor), false, Self.Get());
	FHitResult Hit;
	return GetWorld()->LineTraceSingleByChannel(Hit, Point, Point - FVector(0.0, 0.0, 1000.0), ECC_Pawn, Params);
}

void ASpikeBotController::JumpNow()
{
	// The same two calls the player's jump button makes: Jump now, StopJumping when it comes up.
	if (JumpReleaseTime == 0.0 && !Self->GetCharacterMovement()->IsFalling() && Self->CanJump())
	{
		Self->Jump();
		JumpReleaseTime = Now() + ButtonHoldSeconds;
		++Tally.Jumps;
	}
}

// ------------------------------------------------------------------------------------------------
// Buttons
// ------------------------------------------------------------------------------------------------

void ASpikeBotController::DashSometimes()
{
	const FSpikeMoveRow* Row = USpikeMoveLibrary::FindMove(this, DashRow);
	if (!Row || Skill.DashInterval <= 0.f)
	{
		return;
	}

	if (bDashNextTick)
	{
		// The movement component has taken in last tick's direction by now, and that is where the
		// dash ability looks (USpikeAbility_Dash::ChooseLocalDirection).
		bDashNextTick = false;
		NextDashTime = Now() + Vary(Skill.DashInterval);
		if (Press(ESpikeAbilityInputID::Dash, SpikeTags::State_Dashing))
		{
			++Tally.Dashes;
		}
		return;
	}

	if (Now() < NextDashTime || !bSeesTarget || Now() - SeenSince < Skill.ReactionTime || GetEnergy() < Row->EnergyCost + 10.f)
	{
		return;
	}

	FVector ToTarget = Target->GetActorLocation() - Self->GetActorLocation();
	ToTarget.Z = 0.0;
	if (!ToTarget.Normalize())
	{
		return;
	}

	for (const float Side : { StrafeSide, -StrafeSide })
	{
		const FVector Direction = TurnFlat(ToTarget, 90.f * Side);
		float Unused = 0.f;
		if (Feel(Direction, Row->DashDistance, Unused) == EPath::Free && HasFloorBelow(Self->GetActorLocation() + Direction * Row->DashDistance))
		{
			StrafeSide = Side;
			DashDirection = Direction;
			bDashNextTick = true;

			// Replaces the direction Walk just asked for.
			Self->ConsumeMovementInputVector();
			Self->AddMovementInput(DashDirection, 1.f);
			return;
		}
	}
	NextDashTime = Now() + 0.5; // no room here; ask again soon
}

void ASpikeBotController::ShootWhenReady()
{
	const FSpikeMoveRow* Light = USpikeMoveLibrary::FindMove(this, LightShotRow);
	const FSpikeMoveRow* Heavy = USpikeMoveLibrary::FindMove(this, HeavyShotRow);
	if (!Light || !Heavy)
	{
		return;
	}

	const float Energy = GetEnergy();
	if (Energy < Light->EnergyCost)
	{
		bResting = true;
	}
	else if (Energy >= RestUntilEnergy)
	{
		bResting = false;
	}

	const bool bHasReacted = bSeesTarget && Now() - SeenSince >= Skill.ReactionTime;
	if (!bHasReacted || !bShotIsClear || bResting || Now() < NextShotTime || Abilities->HasMatchingGameplayTag(SpikeTags::State_Attacking))
	{
		return;
	}

	const double OffDegrees = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(GetControlRotation().Vector(), WantedView.Vector()), -1.0, 1.0)));
	const float Distance = FVector::Dist(Self->GetActorLocation(), Target->GetActorLocation());
	if (OffDegrees > AimedWithinDegrees || Distance > Light->MaxRange * 0.9f)
	{
		return;
	}

	// The heavy shot is slow to start and slow to fly, so it is for a target that is far away or
	// cannot move. A player sees a stun too: the target slides and stands still.
	const UAbilitySystemComponent* TargetAbilities = Target->GetAbilitySystemComponent();
	const bool bTargetStunned = TargetAbilities && TargetAbilities->HasMatchingGameplayTag(SpikeTags::State_Stunned);
	const bool bFar = Distance > Skill.PreferredDistance + Skill.DistanceSlack;
	const float HeavyChance = (bFar || bTargetStunned) ? Skill.HeavyChance : Skill.HeavyChance * 0.25f;
	const bool bHeavy = Energy >= Heavy->EnergyCost && Distance < Heavy->MaxRange * 0.9f && FMath::FRand() < HeavyChance;
	const FSpikeMoveRow* Row = bHeavy ? Heavy : Light;

	if (Press(bHeavy ? ESpikeAbilityInputID::HeavyAttack : ESpikeAbilityInputID::LightAttack, SpikeTags::State_Attacking))
	{
		++(bHeavy ? Tally.HeavyShots : Tally.LightShots);
		HeavyAimUntil = bHeavy ? Now() + Heavy->StartupTime + 0.05 : 0.0;
	}
	NextShotTime = Now() + Row->StartupTime + Row->RecoveryTime + Vary(Skill.ShotPause);
}

bool ASpikeBotController::Press(ESpikeAbilityInputID InputID, const FGameplayTag& StateWhileActive)
{
	const bool bWasActive = Abilities->HasMatchingGameplayTag(StateWhileActive);
	Abilities->AbilityInputPressed(InputID);
	HeldButtons.Add({ InputID, Now() + ButtonHoldSeconds });
	return !bWasActive && Abilities->HasMatchingGameplayTag(StateWhileActive);
}

void ASpikeBotController::ReleaseButtons(bool bAll)
{
	for (int32 Index = HeldButtons.Num() - 1; Index >= 0; --Index)
	{
		if (bAll || Now() >= HeldButtons[Index].ReleaseTime)
		{
			if (Abilities.IsValid())
			{
				Abilities->AbilityInputReleased(HeldButtons[Index].InputID);
			}
			HeldButtons.RemoveAt(Index);
		}
	}

	if (bAll && JumpReleaseTime > 0.0)
	{
		JumpReleaseTime = 0.0;
		if (Self.IsValid())
		{
			Self->StopJumping();
		}
	}
}

// ------------------------------------------------------------------------------------------------
// Small helpers and the log
// ------------------------------------------------------------------------------------------------

float ASpikeBotController::GetEnergy() const
{
	return Abilities.IsValid() ? Abilities->GetNumericAttribute(USpikeAttributeSet::GetEnergyAttribute()) : 0.f;
}

double ASpikeBotController::Now() const
{
	const UWorld* World = GetWorld();
	return World ? World->GetTimeSeconds() : 0.0;
}

FString ASpikeBotController::Describe() const
{
	return FString::Printf(TEXT("Bot %s (%s)"), *GetNameSafe(GetPawn()), SpikeBotRules::LevelToText(Level));
}

void ASpikeBotController::LogSummary()
{
	const TCHAR* Doing = Move == ESpikeBotMove::Approach ? TEXT("coming closer") : Move == ESpikeBotMove::Strafe ? TEXT("strafing") : TEXT("backing off");
	const FString About = Target.IsValid()
		? FString::Printf(TEXT("%s, %s %.1f m away and %s"), Doing, *GetNameSafe(Target.Get()), FVector::Dist(Self->GetActorLocation(), Target->GetActorLocation()) / 100.0, bSeesTarget ? TEXT("in sight") : TEXT("hidden"))
		: FString(TEXT("no target"));

	UE_LOG(LogArenaSpike, Log, TEXT("%s: at %s, %s. Health %.0f, energy %.0f. So far: walked %.0f m, %d light and %d heavy shots, target hurt %d times, %d dashes, %d jumps, stunned %d times, knocked out %d times, stuck %d times, %d changes of plan."),
		*Describe(), *Self->GetActorLocation().ToCompactString(), *About,
		Abilities->GetNumericAttribute(USpikeAttributeSet::GetHealthAttribute()), GetEnergy(),
		Tally.Walked / 100.0, Tally.LightShots, Tally.HeavyShots, Tally.TargetHurt, Tally.Dashes, Tally.Jumps, Tally.Stuns, Tally.KnockedOut, Tally.Stuck, Tally.NewPlans);
}
