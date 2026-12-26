#include "Pieces/LarchPiece.h"
#include "Character/LarchCharacter.h"
#include "Combat/LarchCombat.h"
#include "Combat/LarchMoveData.h"
#include "Combat/LarchRules.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Fx/LarchBurst.h"
#include "Fx/LarchMarks.h"
#include "GameFramework/GameStateBase.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "World/LarchAssets.h"

ALarchPiece::ALarchPiece()
{
	PrimaryActorTick.bCanEverTick = true;
	// After the characters have moved, so that held pieces do not trail behind by a frame.
	PrimaryActorTick.TickGroup = TG_PostPhysics;

	bReplicates = true;
	bAlwaysRelevant = true;
	SetReplicatingMovement(false);
	SetNetUpdateFrequency(60.f);
	SetCanBeDamaged(false);

	// Only shots care about it, and only while it lies there.
	Body = CreateDefaultSubobject<USphereComponent>(TEXT("Body"));
	Body->InitSphereRadius(BodyRadius * 1.6f);
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Body->SetCollisionObjectType(ECC_WorldDynamic);
	Body->SetCollisionResponseToAllChannels(ECR_Ignore);
	Body->SetCollisionResponseToChannel(LARCH_ECC_Projectile, ECR_Overlap);
	Body->SetGenerateOverlapEvents(true);
	Body->SetCanEverAffectNavigation(false);
	SetRootComponent(Body);

	Visual = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Visual"));
	Visual->SetLightingChannels(true, true, false);
	Visual->SetupAttachment(Body);
	Visual->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Visual->SetGenerateOverlapEvents(false);
	Visual->SetCanEverAffectNavigation(false);

	Marks = CreateDefaultSubobject<ULarchMarks>(TEXT("Marks"));
	Marks->SetupAttachment(Body);

	Tether = CreateDefaultSubobject<ULarchMarks>(TEXT("Tether"));
	Tether->SetupAttachment(Body);
}

void ALarchPiece::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ALarchPiece, Holder);
	DOREPLIFETIME(ALarchPiece, Slot);
	DOREPLIFETIME(ALarchPiece, Move);
	DOREPLIFETIME(ALarchPiece, PinnedUntil);
}

void ALarchPiece::BeginPlay()
{
	Super::BeginPlay();
	RefreshMeshes();
}

// ------------------------------------------------------------------------------------------------
// Server: what it is told to do
// ------------------------------------------------------------------------------------------------

void ALarchPiece::Init(ALarchCharacter* InHolder, int32 InSlot)
{
	Holder = InHolder;
	Slot = static_cast<uint8>(InSlot);
	PutInHand();
	SetActorLocation(FindHeldPlace());
}

void ALarchPiece::SetMove(ELarchPieceState State, const FVector& From, const FVector& To, float Duration, bool bHurts)
{
	Move.State = State;
	Move.StartTime = ServerNow();
	Move.Duration = Duration;
	Move.From = From;
	Move.To = To;
	Move.bHurts = bHurts;
	bHasHit = false;
	OnMoveChanged();
	ForceNetUpdate();
}

void ALarchPiece::Throw(const FVector& From, const FVector& To)
{
	const FLarchMoveRow& Row = ULarchMoveLibrary::Get(this, TEXT("Throw"));
	SetMove(ELarchPieceState::Flying, From, To, LarchRules::ThrowSeconds(FVector::Dist(From, To), Row.Speed));
}

void ALarchPiece::KnockOut(const FVector& To)
{
	SetMove(ELarchPieceState::Flying, GetActorLocation(), To, 0.45f, false);
}

void ALarchPiece::CallHome()
{
	if (!IsLodged() || IsPinned() || !Holder)
	{
		return;
	}
	const FLarchMoveRow& Row = ULarchMoveLibrary::Get(this, TEXT("Call"));
	const float Distance = FVector::Dist(GetActorLocation(), Holder->GetActorLocation());
	SetMove(ELarchPieceState::Returning, Move.To, Move.To, FMath::Clamp(Distance / FMath::Max(Row.Speed, 1.f), 0.18f, 1.2f));
}

void ALarchPiece::PutInHand()
{
	PinnedUntil = 0.f;
	SetMove(ELarchPieceState::Held, GetActorLocation(), GetActorLocation(), 0.f);
}

void ALarchPiece::Break(bool bByEnemy)
{
	if (bByEnemy && Holder)
	{
		Holder->ShowImpact(ELarchImpact::PieceBroken, GetActorLocation(), FVector::UpVector, GetSide());
	}
	PinnedUntil = 0.f;
	SetMove(ELarchPieceState::Reforming, GetActorLocation(), GetActorLocation(), ReformSeconds);
}

void ALarchPiece::TakeHit(bool bHeavy)
{
	if (!HasAuthority() || !IsLodged() || IsPinned())
	{
		return;
	}
	HitsLeft -= bHeavy ? 4 : 1;
	if (HitsLeft <= 0)
	{
		Break(true);
	}
}

void ALarchPiece::PinFor(float Seconds)
{
	PinnedUntil = ServerNow() + Seconds;
	ForceNetUpdate();
}

// ------------------------------------------------------------------------------------------------
// Everywhere: where it is
// ------------------------------------------------------------------------------------------------

float ALarchPiece::ServerNow() const
{
	return LarchCombat::ServerTime(this);
}

float ALarchPiece::GetStateSeconds() const
{
	return FMath::Max(ServerNow() - Move.StartTime, 0.f);
}

bool ALarchPiece::IsPinned() const
{
	return ServerNow() < PinnedUntil;
}

float ALarchPiece::GetRestRadius() const
{
	return IsLodged() ? LarchRules::RestRadius(GetElement(), GetStateSeconds()) : 0.f;
}

uint8 ALarchPiece::GetSide() const
{
	return Holder ? Holder->GetSide() : 0;
}

ELarchElement ALarchPiece::GetElement() const
{
	return Holder ? Holder->GetElement() : ELarchElement::Burr;
}

FVector ALarchPiece::FindHeldPlace() const
{
	if (!Holder)
	{
		return GetActorLocation();
	}
	const FVector Centre = Holder->GetActorLocation();
	const float Now = GetWorld()->GetTimeSeconds();
	if (Holder->IsGuarding())
	{
		// Close together in front of the chest.
		const float Yaw = Holder->GetActorRotation().Yaw + (static_cast<float>(Slot) - 1.f) * 36.f;
		return Centre + FRotator(0.f, Yaw, 0.f).Vector() * 66.f + FVector(0.0, 0.0, 26.0 + (Slot == 1 ? 14.0 : 0.0));
	}
	const float Yaw = Slot * 120.f + Now * 55.f;
	return Centre + FRotator(0.f, Yaw, 0.f).Vector() * 74.f + FVector(0.0, 0.0, -4.0 + 7.0 * FMath::Sin(Now * 2.1f + Slot * 2.f));
}

FVector ALarchPiece::FindPlace(float DeltaSeconds) const
{
	switch (Move.State)
	{
	case ELarchPieceState::Flying:
		return LarchRules::ArcPoint(Move.From, Move.To, Move.bHurts ? LarchRules::ThrowApex(FVector::Dist(Move.From, Move.To)) : 90.f, GetStateSeconds() / FMath::Max(Move.Duration, 0.01f));
	case ELarchPieceState::Lodged:
		return Move.To;
	case ELarchPieceState::Returning:
	{
		const FVector Hand = Holder ? Holder->GetActorLocation() + FVector(0.0, 0.0, 20.0) : FVector(Move.To);
		return FMath::Lerp(FVector(Move.From), Hand, LarchRules::ReturnAlpha(GetStateSeconds(), Move.Duration));
	}
	case ELarchPieceState::Reforming:
		return FindHeldPlace();
	default:
	{
		// Held: swing after the owner instead of being nailed to them.
		const FVector Wanted = FindHeldPlace();
		const float Speed = Holder && Holder->IsGuarding() ? 26.f : 15.f;
		return FVector::DistSquared(Wanted, GetActorLocation()) > FMath::Square(900.f) ? Wanted : FMath::VInterpTo(GetActorLocation(), Wanted, DeltaSeconds, Speed);
	}
	}
}

void ALarchPiece::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	const FVector Before = GetActorLocation();
	const FVector Now = FindPlace(DeltaSeconds);
	SetActorLocation(Now);
	if (HasAuthority())
	{
		ServerTick(Before, Now);
	}
	if (GetNetMode() != NM_DedicatedServer)
	{
		UpdateLook(DeltaSeconds);
	}
}

void ALarchPiece::ServerTick(const FVector& Before, const FVector& Now)
{
	if (!Holder)
	{
		return;
	}
	const float Seconds = GetStateSeconds();

	if (Move.State == ELarchPieceState::Flying || Move.State == ELarchPieceState::Returning)
	{
		const bool bThrown = Move.State == ELarchPieceState::Flying;
		if (Move.bHurts && !bHasHit)
		{
			const FLarchMoveRow& Row = ULarchMoveLibrary::Get(this, bThrown ? TEXT("Throw") : TEXT("Call"));
			for (TActorIterator<ALarchCharacter> It(GetWorld()); It; ++It)
			{
				ALarchCharacter* Victim = *It;
				FVector Nearest;
				if (!LarchCombat::CanBeHitBy(Victim, Holder)
					|| LarchRules::SegmentToCapsuleAxis(Before, Now, Victim->GetActorLocation(), LarchNumbers::CapsuleHalfHeight, LarchNumbers::CapsuleRadius, Nearest) > LarchNumbers::CapsuleRadius + Row.Radius)
				{
					continue;
				}
				bHasHit = true;
				FLarchHit Hit;
				Hit.Attacker = Holder;
				Hit.Victim = Victim;
				Hit.Location = Nearest;
				Hit.Direction = Now - Before;
				Hit.Damage = bThrown ? Row.Damage : LarchRules::CallDamage(FVector::Dist2D(Move.From, Holder->GetActorLocation()), Row.Damage);
				Hit.bHeavy = bThrown;
				Hit.TakePushFrom(Row);
				LarchCombat::Apply(Hit);
				break;
			}
		}

		if (Seconds >= Move.Duration)
		{
			if (bThrown)
			{
				const FVector Place = Move.To;
				HitsLeft = 4;
				NextHurtTime = ServerNow() + 0.35f; // whoever it lands beside may step out
				SetMove(ELarchPieceState::Lodged, Place, Place, 0.f);
				if (Holder)
				{
					// A thrown piece that comes down on a lying piece of the other side breaks it.
					for (TActorIterator<ALarchPiece> It(GetWorld()); It; ++It)
					{
						if (*It != this && It->IsLodged() && It->GetSide() != GetSide() && FVector::Dist2D(It->GetActorLocation(), Place) < 90.f)
						{
							It->TakeHit(true);
						}
					}
				}
			}
			else
			{
				PutInHand();
			}
		}
	}
	else if (Move.State == ELarchPieceState::Lodged)
	{
		HurtWhoStandsNear();
	}
	else if (Move.State == ELarchPieceState::Reforming && Seconds >= Move.Duration)
	{
		PutInHand();
	}
}

void ALarchPiece::HurtWhoStandsNear()
{
	if (ServerNow() < NextHurtTime)
	{
		return;
	}
	const FLarchMoveRow& Row = ULarchMoveLibrary::Get(this, TEXT("Rest"));
	NextHurtTime = ServerNow() + FMath::Max(Row.ActiveTime, 0.05f);

	const float Radius = GetRestRadius();
	for (TActorIterator<ALarchCharacter> It(GetWorld()); It; ++It)
	{
		ALarchCharacter* Victim = *It;
		const float Feet = Victim->GetActorLocation().Z - LarchNumbers::CapsuleHalfHeight;
		if (Radius > 0.f && LarchCombat::CanBeHitBy(Victim, Holder)
			&& FVector::Dist2D(Victim->GetActorLocation(), Move.To) <= Radius
			&& FMath::Abs(Feet - Move.To.Z) < 90.f)
		{
			LarchCombat::Burn(Holder, Victim, Row.Damage);
		}
	}
}

// ------------------------------------------------------------------------------------------------
// Everywhere: how it looks
// ------------------------------------------------------------------------------------------------

void ALarchPiece::OnRep_Move()
{
	OnMoveChanged();
}

void ALarchPiece::OnRep_Holder()
{
	RefreshMeshes();
}

void ALarchPiece::OnMoveChanged()
{
	Body->SetCollisionEnabled(IsLodged() ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
	if (GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	RefreshMeshes();
	if (Move.State == ELarchPieceState::Flying && Move.bHurts)
	{
		ALarchBurst::PlaySound(this, TEXT("S_Throw"), Move.From);
	}
	else if (Move.State == ELarchPieceState::Returning)
	{
		ALarchBurst::PlaySound(this, TEXT("S_Call"), Move.From);
	}
	else if (IsLodged() && Holder)
	{
		Holder->PlayImpactHere(ELarchImpact::PieceLodged, Move.To, FVector::UpVector, GetSide());
	}
}

void ALarchPiece::RefreshMeshes()
{
	if (GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	const bool bOpen = IsLodged();
	const uint8 Side = GetSide();
	const ELarchElement Element = GetElement();
	if (Visual->GetStaticMesh() && bOpen == bShowsOpen && Side == LookSide && Element == LookElement)
	{
		return;
	}
	bShowsOpen = bOpen;
	LookSide = Side;
	LookElement = Element;

	const TCHAR* Name = Element == ELarchElement::Burr ? (bOpen ? TEXT("SM_Piece_BurrOpen") : TEXT("SM_Piece_Burr")) : (bOpen ? TEXT("SM_Piece_CoalLit") : TEXT("SM_Piece_Coal"));
	UStaticMesh* Mesh = LarchAssets::WorldMesh(Name);
	const bool bReal = Mesh != nullptr;
	Visual->EmptyOverrideMaterials();
	Visual->SetStaticMesh(bReal ? Mesh : LarchAssets::BasicShape(Element == ELarchElement::Burr ? TEXT("Sphere") : TEXT("Cube")));
	Visual->SetRelativeScale3D(FVector(bReal ? 1.f : 0.3f));

	Looks.Reset();
	for (int32 Index = 0; Index < Visual->GetNumMaterials(); ++Index)
	{
		if (UMaterialInstanceDynamic* Look = Visual->CreateDynamicMaterialInstance(Index))
		{
			Look->SetVectorParameterValue(TEXT("GlowColor"), LarchSides::Glow(Side));
			Look->SetVectorParameterValue(TEXT("Color"), LarchSides::Colour(Side) * 0.4f); // the basic shape's own colour input
			Looks.Add(Look);
		}
	}
	Marks->SetSide(Side);
	Tether->SetSide(Side);
}

void ALarchPiece::UpdateLook(float DeltaSeconds)
{
	const float Seconds = GetStateSeconds();
	const float Now = GetWorld()->GetTimeSeconds();
	if (GetSide() != LookSide || GetElement() != LookElement)
	{
		RefreshMeshes(); // the owner's side or element arrived after the piece did
	}

	// Turning: lazily in the hand, fast in the air, not at all on the ground.
	float Glow = 1.2f;
	switch (Move.State)
	{
	case ELarchPieceState::Flying: Spin += DeltaSeconds * 900.f; Glow = 3.f; break;
	case ELarchPieceState::Returning: Spin -= DeltaSeconds * 700.f; Glow = 4.f; break;
	case ELarchPieceState::Held: Spin += DeltaSeconds * 40.f; break;
	default: Glow = 2.2f + 0.8f * FMath::Sin(Now * 5.f); break;
	}
	if (!IsLodged())
	{
		Visual->SetRelativeRotation(FRotator(Spin * 0.7f, Spin + Slot * 77.f, 0.f));
	}
	else
	{
		Visual->SetRelativeRotation(FRotator(0.f, Slot * 77.f, 0.f));
	}
	for (UMaterialInstanceDynamic* Look : Looks)
	{
		if (Look)
		{
			Look->SetScalarParameterValue(TEXT("Glow"), Glow);
		}
	}

	// Re-forming: nothing to see until the last second, then it gathers in place.
	float Size = 1.f;
	if (Move.State == ELarchPieceState::Reforming)
	{
		Size = FMath::Clamp(1.f - (Move.Duration - Seconds), 0.f, 1.f);
	}
	const bool bHolderGone = !Holder || Holder->IsHidden();
	Visual->SetVisibility(Size > 0.02f && !bHolderGone);
	if (Move.State == ELarchPieceState::Reforming || Visual->GetRelativeScale3D().X < 0.99f)
	{
		const bool bBasic = Visual->GetStaticMesh() && Visual->GetStaticMesh()->GetPathName().StartsWith(TEXT("/Engine/"));
		Visual->SetRelativeScale3D(FVector(Size * (bBasic ? 0.3f : 1.f)));
	}

	// The marks. -----------------------------------------------------------------------------------
	const FVector Foot = FVector(Move.To) - FVector(0.0, 0.0, BodyRadius);
	Marks->Begin();
	if (IsLodged())
	{
		Marks->AddRing(Foot, GetRestRadius(), 26.f, true);
		float Coming = 0.f;
		if (LarchRules::ComingRestRadius(GetElement(), Seconds, ULarchMoveLibrary::Get(this, TEXT("Rest")).WarnTime, Coming))
		{
			Marks->AddRing(Foot, Coming, 80.f, false);
		}
	}
	else if (Move.State == ELarchPieceState::Flying && Move.bHurts)
	{
		// Where it comes down, and a short tail behind it.
		Marks->AddRing(Foot, LarchRules::RestRadius(GetElement(), 0.f), 80.f, false);
		const float Apex = LarchRules::ThrowApex(FVector::Dist(Move.From, Move.To));
		for (int32 Step = 1; Step <= 7; ++Step)
		{
			const float Alpha = Seconds / FMath::Max(Move.Duration, 0.01f) - Step * 0.035f;
			if (Alpha > 0.f)
			{
				const float Width = 13.f * (1.f - Step / 8.f);
				Marks->AddMark(LarchRules::ArcPoint(Move.From, Move.To, Apex, Alpha) - FVector(0.0, 0.0, Width * 0.5), 0.f, FVector(Width));
			}
		}
	}
	Marks->SetGlow(IsLodged() ? 1.f : 1.6f);
	Marks->Commit();

	Tether->Begin();
	if (Holder && (IsLodged() || Move.State == ELarchPieceState::Returning) && !Holder->IsKnockedOut())
	{
		const FVector HolderFoot = Holder->GetActorLocation() - FVector(0.0, 0.0, LarchNumbers::CapsuleHalfHeight);
		const FVector PieceFoot = GetActorLocation() - FVector(0.0, 0.0, BodyRadius);
		const FVector Way = (PieceFoot - HolderFoot).GetSafeNormal2D();
		const bool bPulled = Move.State == ELarchPieceState::Returning;
		Tether->AddWall(HolderFoot + Way * 70.0, PieceFoot - Way * 40.0, bPulled ? 60.f : 18.f, bPulled);
	}
	Tether->SetGlow(Move.State == ELarchPieceState::Returning ? 3.f : 0.8f);
	Tether->Commit();
}
