// Plays rounds of Larch between two fighters in a simple stand-in world. See README.md.
#include "FakeLarch.h"
#include <cstring>
#include <fstream>
#include <sstream>
#define private public
#define protected public
#include "Bot/LarchBotController.h"
#include "Combat/LarchCombat.h"
#include "Combat/LarchRules.h"
#include "Combat/LarchZone.h"
#include "Pieces/LarchPiece.h"
#include "Pieces/LarchPieceSet.h"
#undef private
#undef protected

std::mt19937 BenchRandom;
static UWorld World;
static bool bVerbose = false;
static int NoProgress = 0;
static const char* Source = "";       // what is dealing damage right now
static double LastDamage = 0, LongestQuiet = 0;

void BenchLog(const FString& Line)
{
	NoProgress += Line.S.find("no progress") != std::string::npos;
	if (bVerbose) { printf("%7.2f  %s\n", World.Time, *Line); }
}

// --------------------------------------------------------------------------------------- tables
static std::string DataDir;
static std::map<std::string, std::map<std::string, float>> ReadCsv(const std::string& Path)
{
	std::ifstream In(Path);
	if (!In) { fprintf(stderr, "cannot read %s\n", Path.c_str()); exit(2); }
	std::map<std::string, std::map<std::string, float>> Table;
	std::vector<std::string> Head;
	for (std::string Line; std::getline(In, Line);)
	{
		if (!Line.empty() && Line.back() == '\r') { Line.pop_back(); }
		std::stringstream Cells(Line);
		std::vector<std::string> Row;
		for (std::string Cell; std::getline(Cells, Cell, ',');) { Row.push_back(Cell); }
		if (Head.empty()) { Head = Row; continue; }
		for (size_t I = 1; I < Row.size(); ++I) { Table[Row[0]][Head[I]] = std::stof(Row[I]); }
	}
	return Table;
}
static std::vector<std::string> Changes; // "Throw.Damage=20" from the command line
static void Override(const std::string& Row, std::map<std::string, float>& Cells)
{
	for (const std::string& C : Changes)
	{
		const size_t Dot = C.find('.'), Is = C.find('=');
		if (C.substr(0, Dot) == Row) { Cells.at(C.substr(Dot + 1, Is - Dot - 1)) = std::stof(C.substr(Is + 1)); }
	}
}
const FLarchMoveRow& ULarchMoveLibrary::Get(const UObject*, FName Name)
{
	static std::map<std::string, FLarchMoveRow> Rows;
	if (Rows.empty())
	{
		for (auto& [Key, C] : ReadCsv(DataDir + "/LarchMoves.csv"))
		{
			Override(Key, C);
			FLarchMoveRow& R = Rows[Key];
#define COPY(F) R.F = C.at(#F);
			COPY(StartupTime) COPY(RecoveryTime) COPY(Damage) COPY(MinRange) COPY(MaxRange) COPY(Speed) COPY(Radius) COPY(WarnTime) COPY(ActiveTime)
			COPY(PushbackDistance) COPY(PushbackDuration) COPY(HitStunTime) COPY(DashCost) COPY(MuzzleForward) COPY(MuzzleRight) COPY(MuzzleUp)
		}
	}
	return Rows.at(Name.S);
}
void ULarchMoveLibrary::Initialize(FSubsystemCollectionBase&) {}
FLarchBotSkill FLarchBotSkill::Load(ELarchBotLevel Level)
{
	const std::string Name = LarchBotRules::LevelToText(Level);
	auto C = ReadCsv(DataDir + "/LarchBotLevels.csv").at(Name);
	Override(Name, C);
	FLarchBotSkill R;
	COPY(ReactionTime) COPY(AimErrorDegrees) COPY(TurnRateDegrees) COPY(ShotPause) COPY(DashInterval) COPY(ThrowChance) COPY(GuardChance) COPY(TrickChance) COPY(PreferredDistance) COPY(DistanceSlack)
	return R;
}

// ------------------------------------------------------------------------------ the yard: a floor and boxes
struct FBlock { double X, Y, HX, HY, Top, Cos, Sin; };
static std::vector<FBlock> Blocks;
static double HalfX = 1800, HalfY = 1300;
static FVector ToBlock(const FBlock& B, const FVector& P)
{
	const double DX = P.X - B.X, DY = P.Y - B.Y;
	return { DX * B.Cos + DY * B.Sin, -DX * B.Sin + DY * B.Cos, P.Z };
}
/** Distance from a point to a block, 0 inside. */
static double Gap(const FBlock& B, const FVector& P, FVector& OutNormal)
{
	const FVector L = ToBlock(B, P);
	const FVector D(L.X - FMath::Clamp(L.X, -B.HX, B.HX), L.Y - FMath::Clamp(L.Y, -B.HY, B.HY), L.Z - FMath::Clamp(L.Z, 0.0, B.Top));
	OutNormal = FVector(D.X * B.Cos - D.Y * B.Sin, D.X * B.Sin + D.Y * B.Cos, D.Z).GetSafeNormal();
	return D.Size();
}
bool UWorld::Sweep(FHitResult& Hit, const FVector& From, const FVector& To, double Radius, double HalfHeight) const
{
	const FVector Way = To - From;
	const double Length = Way.Size(), Half = FMath::Max(HalfHeight - Radius, 0.0), Fat = FMath::Max(Radius, 0.01);
	const FVector Dir = Way.GetSafeNormal();
	double Best = Length + 1;
	auto Take = [&](double T, const FVector& Normal, bool bInside) { Best = T; Hit.Distance = T; Hit.Location = Hit.ImpactPoint = From + Dir * T; Hit.ImpactNormal = Normal; Hit.bStartPenetrating = bInside; };
	for (const FBlock& B : Blocks)
	{
		double T = 0;
		for (int I = 0; I < 200 && T < Best && T <= Length; ++I)
		{
			const FVector P = From + Dir * T;
			// The nearest point of an upright capsule's core to a box that stands on the floor.
			const FVector Core(P.X, P.Y, FMath::Clamp(B.Top * 0.5, P.Z - Half, P.Z + Half));
			FVector N;
			const double G = Gap(B, Core, N) - Fat;
			if (G < 0.05) { if (T > 0 || G < -0.05 || FVector::DotProduct(N, Dir) < 0) { Take(T, N, T == 0 && G < -0.05); } break; }
			T += G;
		}
	}
	const double Low = From.Z - Half - Fat;
	if (Dir.Z < 0 && Low + Dir.Z * Length < 0) { const double T = FMath::Max(Low, 0.0) / -Dir.Z; if (T < Best) { Take(T, FVector::UpVector, Low < -0.05); } }
	if (HalfHeight > Radius) // the invisible wall stops bodies only
	{
		for (int Axis = 0; Axis < 4; ++Axis)
		{
			const FVector N = Axis == 0 ? FVector(-1, 0, 0) : Axis == 1 ? FVector(1, 0, 0) : Axis == 2 ? FVector(0, -1, 0) : FVector(0, 1, 0);
			const double Room = (Axis < 2 ? HalfX : HalfY) - Fat + FVector::DotProduct(From, N), Speed = -FVector::DotProduct(Dir, N);
			if (Speed > 1e-6 && Room / Speed < Best && Room / Speed <= Length) { Take(FMath::Max(Room / Speed, 0.0), N, Room < 0); }
		}
	}
	return Best <= Length;
}
static double GroundAt(double X, double Y, double Reach)
{
	double Ground = 0;
	for (const FBlock& B : Blocks)
	{
		const FVector L = ToBlock(B, { X, Y, 0 });
		if (std::fabs(L.X) < B.HX + 15 && std::fabs(L.Y) < B.HY + 15 && B.Top <= Reach) { Ground = FMath::Max(Ground, B.Top); }
	}
	return Ground;
}

// ------------------------------------------------------------------------------------------ people
static double RayToCharacter(const ALarchCharacter& C, const FVector& From, const FVector& Dir, double Length, double Fat)
{
	for (double T = 0; T <= Length;)
	{
		const FVector P = From + Dir * T;
		const double G = (P - (C.Place + FVector(0, 0, FMath::Clamp(P.Z - C.Place.Z, -54.0, 54.0)))).Size() - 38 - Fat;
		if (G < 0.05) { return T; }
		T += G;
	}
	return -1;
}
FRotator ALarchCharacter::GetBaseAimRotation() const { return Controller ? Controller->GetControlRotation() : GetActorRotation(); }
FVector ALarchCharacter::GetMuzzleLocation(const FVector& Offset) const
{
	const FVector Muzzle = Place + GetActorRotation().RotateVector(Offset);
	FHitResult Hit;
	return ::World.Sweep(Hit, Place, Muzzle, 0, 0) ? Place : Muzzle;
}
static double Look(const ALarchCharacter& Who, double MaxRange, bool& bOutPerson, FVector& OutPoint)
{
	const FVector Eye = Who.GetPawnViewLocation(), Dir = Who.GetBaseAimRotation().Vector();
	double T = MaxRange;
	FHitResult Hit;
	bOutPerson = false;
	const bool bWall = ::World.Sweep(Hit, Eye, Eye + Dir * MaxRange, 0, 0);
	if (bWall) { T = Hit.Distance; }
	for (const ALarchCharacter* C : TBenchList<ALarchCharacter>::All)
	{
		const double D = C == &Who ? -1 : RayToCharacter(*C, Eye, Dir, T, 0);
		if (D >= 0) { T = D; bOutPerson = true; }
	}
	OutPoint = Eye + Dir * T;
	return bWall || bOutPerson ? T : -1;
}
void ALarchCharacter::ComputeAim(float MaxRange, const FVector& Offset, FVector& OutMuzzle, FVector& OutDirection) const
{
	bool bPerson; FVector Point;
	Look(*this, MaxRange, bPerson, Point);
	OutMuzzle = GetMuzzleLocation(Offset);
	const FVector FromMuzzle = (Point - OutMuzzle).GetSafeNormal(), Dir = GetBaseAimRotation().Vector();
	OutDirection = FVector::DotProduct(FromMuzzle, Dir) > 0.5 ? FromMuzzle : Dir;
}
FVector ALarchCharacter::ComputeGroundAim(float MinRange, float MaxRange) const
{
	const FVector Feet = Place - FVector(0, 0, 92);
	bool bPerson; FVector Point;
	if (Look(*this, MaxRange * 1.5, bPerson, Point) < 0) { Point = GetPawnViewLocation() + GetBaseAimRotation().Vector() * MaxRange; Point.Z = Feet.Z; }
	else if (bPerson) { for (ALarchCharacter* C : TBenchList<ALarchCharacter>::All) { if (C != this) { Point = C->Place - FVector(0, 0, 92); } } }
	return ClampGroundAim(Feet, Point, MinRange, MaxRange);
}
void ALarchCharacter::ShowImpact(ELarchImpact Impact, const FVector&, const FVector&, uint8)
{
	static const char* Names[] = { "hit light", "hit heavy", "guarded", "guarded heavy", "guard broken", "dodged", "burnt", "", "piece broken" };
	++Did[Names[int(Impact)]];
	if (bVerbose && Impact != ELarchImpact::Burn) { printf("%7.2f    %s: %s by %s, health %.0f\n", ::World.Time, *Name, Names[int(Impact)], Source, Abilities.Health); }
}
float UCharacterMovementComponent::GetMaxSpeed() const
{
	if (Abilities->HasMatchingGameplayTag(LarchTags::State_Stunned) || Abilities->IsRooted()) { return 0.f; }
	return 620.f * (Abilities->bGuarding ? 0.48f : Abilities->IsSlowed() ? 0.55f : 1.f);
}

/** A simple walking model: slides along walls, steps up to 45 cm, plain jump arcs. The numbers are those of LarchCharacterMovementComponent. */
static void MoveCharacter(ALarchCharacter& C, double Dt)
{
	UAbilitySystemComponent& A = C.Abilities;
	FVector Wish = C.ConsumeMovementInputVector();
	Wish.Z = 0;
	if (Wish.Size() > 1) { Wish = Wish.GetSafeNormal(); }
	const bool bForced = World.Time < A.ForceEnd;
	if (C.bJumpPressed && !bForced)
	{
		C.bJumpPressed = false;
		if (C.CanJump()) { if (C.JumpCount == 0 && C.Movement.bFalling) { ++C.JumpCount; } C.Velocity.Z = 760; ++C.JumpCount; C.Movement.bFalling = true; }
	}
	const double Top = C.Movement.GetMaxSpeed();
	FVector Flat(C.Velocity.X, C.Velocity.Y, 0);
	if (bForced) { Flat = A.Force; }
	else
	{
		const FVector Change = Wish * Top - Flat;
		Flat += Change.GetClampedToMaxSize((Wish.Size() > 0 ? 4200 : 3400) * (C.Movement.bFalling ? 0.55 : 1.0) * Dt);
	}
	double Feet = C.Place.Z - 92;
	const FVector Before = C.Place;
	const double Climb = C.Movement.bFalling ? 8 : 45;
	const bool bTrip = bForced && A.Doing == ELarchAbilityInputID::Go;
	auto Blocked = [&](double X, double Y)
	{
		if (std::fabs(X) > HalfX - 38 || std::fabs(Y) > HalfY - 38) { return true; }
		FVector N;
		return !bTrip && std::any_of(Blocks.begin(), Blocks.end(), [&](const FBlock& B) { return B.Top > Feet + Climb && Gap(B, { X, Y, 1 }, N) < 38; });
	};
	if (!Blocked(C.Place.X + Flat.X * Dt, C.Place.Y) || Blocked(C.Place.X, C.Place.Y)) { C.Place.X += Flat.X * Dt; }
	if (!Blocked(C.Place.X, C.Place.Y + Flat.Y * Dt) || Blocked(C.Place.X, C.Place.Y)) { C.Place.Y += Flat.Y * Dt; }
	C.Place.X = FMath::Clamp(C.Place.X, -HalfX + 38, HalfX - 38);
	C.Place.Y = FMath::Clamp(C.Place.Y, -HalfY + 38, HalfY - 38);
	const double Ground = GroundAt(C.Place.X, C.Place.Y, Feet + Climb + 1);
	double Up = C.Velocity.Z;
	if (bForced && (C.IsDashing() || bTrip)) { Up = 0; }
	else if (C.Movement.bFalling)
	{
		Up -= 1960 * Dt;
		Feet += Up * Dt;
		if (Up <= 0 && Feet <= Ground) { Feet = Ground; Up = 0; C.Movement.bFalling = false; C.JumpCount = 0; }
	}
	else if (Feet - Ground > 45) { C.Movement.bFalling = true; Up = 0; }
	else { Feet = Ground; Up = 0; }
	C.Place.Z = Feet + 92;
	C.Velocity = FVector((C.Place.X - Before.X) / Dt, (C.Place.Y - Before.Y) / Dt, Up);
}

// ---------------------------------------------------- abilities, written after Abilities/LarchAbilities.cpp
double UAbilitySystemComponent::Now() const { return World.Time; }
bool UAbilitySystemComponent::HasMatchingGameplayTag(FGameplayTag Tag) const
{
	switch (Tag)
	{
	case FGameplayTag::State_Attacking: return Doing != ELarchAbilityInputID::None && Doing != ELarchAbilityInputID::Call;
	case FGameplayTag::State_Rooted: return Doing == ELarchAbilityInputID::Call;
	case FGameplayTag::State_Dashing: return Now() < DashEnd;
	case FGameplayTag::State_Stunned: return Now() < StunEnd;
	case FGameplayTag::State_Guarding: return bGuarding;
	case FGameplayTag::State_KnockedOut: return Health <= 0.f;
	default: return false;
	}
}
bool UAbilitySystemComponent::IsRooted() const { return (Doing == ELarchAbilityInputID::Call && !(PulledSince >= 0 && EndAt >= 0)) || (Doing == ELarchAbilityInputID::Shape && ShapeKind == ELarchZoneKind::Triangle); }
bool UAbilitySystemComponent::IsSlowed() const { return Doing == ELarchAbilityInputID::Throw || Doing == ELarchAbilityInputID::Call || Doing == ELarchAbilityInputID::Shape; }
void UAbilitySystemComponent::CancelAll()
{
	if (Triangle && ReleaseAt >= 0) // still winding up
	{
		Triangle->Destroy();
		for (ALarchPiece* P : Used) { P->PinFor(0.f); }
		++Avatar->Did["triangle stopped"];
	}
	Triangle = nullptr;
	Doing = ELarchAbilityInputID::None;
	ReleaseAt = EndAt = PulledSince = DashEnd = -1;
	bGuarding = false;
}
struct FShot { ALarchCharacter* Shooter; const FLarchMoveRow* Row; FVector P, V; double Dies; };
static std::vector<FShot> Shots;

void ULarchAbilitySystemComponent::AbilityInputPressed(ELarchAbilityInputID ID)
{
	if (TryActivate(ID)) { Buffered = ELarchAbilityInputID::None; }
	else if (ID != ELarchAbilityInputID::Guard) { Buffered = ID; BufferedAt = Now(); bBufferedDown = true; }
}
void ULarchAbilitySystemComponent::AbilityInputReleased(ELarchAbilityInputID ID)
{
	if (ID == ELarchAbilityInputID::Guard) { bGuarding = false; }
	if (ID == ELarchAbilityInputID::Call) { bHoldsCall = false; }
	if (ID == Buffered) { bBufferedDown = false; }
}
bool ULarchAbilitySystemComponent::TryActivate(ELarchAbilityInputID ID)
{
	using E = ELarchAbilityInputID;
	const bool bBusy = Doing != E::None, bRooted = Doing == E::Call, bDashing = Now() < DashEnd;
	ULarchPieceSet* Set = Avatar->GetPieces();
	if (Now() < StunEnd || Health <= 0.f || bRooted) { return false; }
	auto Start = [&](E What, const char* Name)
	{
		Doing = What; Row = Name; EndAt = PulledSince = -1;
		ReleaseAt = Now() + ULarchMoveLibrary::Get(nullptr, Row).StartupTime;
		++Avatar->Did[Name];
		if (bVerbose) { printf("%7.2f    %s: %s (%d in hand)\n", Now(), *Avatar->Name, Name, Set->NumHeld()); }
		return true;
	};
	switch (ID)
	{
	case E::Flick:
		if (bBusy || bGuarding) { return false; }
		return Start(ID, Set->NumHeld() == 0 ? "Shove" : "Flick");
	case E::Throw:
		if (bBusy || Set->NumHeld() == 0) { return false; }
		bGuarding = false;
		return Start(ID, "Throw");
	case E::Call:
		if (bBusy || Set->NumLodged() == 0) { return false; }
		bGuarding = false; bHoldsCall = true;
		return Start(ID, "Call");
	case E::Go:
		if (bBusy || DashCharges < 0.98f || !Set->FindLodgedByView(Avatar->GetPawnViewLocation(), Avatar->GetBaseAimRotation().Vector(), ULarchMoveLibrary::Get(nullptr, "Go").MaxRange)) { return false; }
		DashCharges -= 1; bGuarding = false;
		return Start(ID, "Go");
	case E::Guard:
		if (bBusy || bDashing || bGuarding || Set->NumHeld() == 0) { return false; }
		bGuarding = true; ++Avatar->Did["Guard"];
		return true;
	case E::Dash:
	{
		if (DashCharges < 0.98f || bDashing) { return false; }
		const FLarchMoveRow& R = ULarchMoveLibrary::Get(nullptr, "Dash");
		if (Doing != E::Go) { CancelAll(); }
		bGuarding = false; DashCharges -= 1; ++Avatar->Did["Dash"];
		FVector D = Avatar->LastInput; D.Z = 0;
		if (!D.Normalize()) { D = Avatar->GetActorForwardVector(); }
		Force = D * (R.MaxRange / R.ActiveTime);
		ForceEnd = DashEnd = Now() + R.ActiveTime;
		return true;
	}
	case E::Shape:
	{
		TArray<ALarchPiece*> Pieces;
		if (bBusy || !ULarchAbility_Shape::Choose(Avatar, Avatar->GetBaseAimRotation().Vector(), ShapeKind, Pieces)) { return false; }
		bGuarding = false;
		Start(ID, ShapeKind == ELarchZoneKind::Triangle ? "Triangle" : ShapeKind == ELarchZoneKind::Strip ? "Line" : "Point");
		Used.assign(Pieces.begin(), Pieces.end());
		if (ShapeKind == ELarchZoneKind::Triangle)
		{
			TArray<FVector> Corners;
			for (ALarchPiece* P : Used) { Corners.Add(P->GetRestPlace()); P->PinFor(ULarchMoveLibrary::Get(nullptr, Row).WarnTime + 0.4f); }
			Triangle = ALarchZone::Place(Avatar, ShapeKind, Corners, 0.f, Row);
		}
		return true;
	}
	default: return false;
	}
}
void ULarchAbilitySystemComponent::Step()
{
	using E = ELarchAbilityInputID;
	ULarchPieceSet* Set = Avatar->GetPieces();
	if (Buffered != E::None)
	{
		if (Now() - BufferedAt > 0.18) { Buffered = E::None; }
		else if (TryActivate(Buffered)) { bHoldsCall &= bBufferedDown; Buffered = E::None; }
	}
	if (bGuarding && Set->NumHeld() == 0) { bGuarding = false; }
	if (Doing == E::None) { return; }
	const FLarchMoveRow& R = ULarchMoveLibrary::Get(nullptr, Row);
	if (ReleaseAt >= 0 && Now() >= ReleaseAt)
	{
		ReleaseAt = -1;
		EndAt = Now() + R.RecoveryTime;
		const FVector Dir = Avatar->GetBaseAimRotation().Vector();
		if (Row.S == "Flick")
		{
			FVector Muzzle, Way;
			Avatar->ComputeAim(R.MaxRange, R.GetMuzzleOffset(), Muzzle, Way);
			Shots.push_back({ Avatar, &R, Muzzle, Way * R.Speed, Now() + R.MaxRange / R.Speed });
		}
		else if (Row.S == "Shove")
		{
			for (ALarchCharacter* C : TBenchList<ALarchCharacter>::All)
			{
				const FVector Way = C->Place - Avatar->Place;
				if (LarchCombat::CanBeHitBy(C, Avatar) && Way.Size() < R.MaxRange && FVector::DotProduct(Way.GetSafeNormal2D(), Avatar->GetActorForwardVector()) > 0.4)
				{
					FLarchHit Hit; Hit.Attacker = Avatar; Hit.Victim = C; Hit.Direction = Way; Hit.Damage = R.Damage; Hit.TakePushFrom(R);
					Source = "Shove"; LarchCombat::Apply(Hit);
				}
			}
		}
		else if (Row.S == "Throw") { Set->ThrowOne(Avatar->GetMuzzleLocation(R.GetMuzzleOffset()), Avatar->ComputeGroundAim(R.MinRange, R.MaxRange)); }
		else if (Row.S == "Call")
		{
			ALarchPiece* LookedAt = Set->FindLodgedByView(Avatar->GetPawnViewLocation(), Dir, R.MaxRange * 2.f);
			for (ALarchPiece* P : Set->GetLodged()) { if (bHoldsCall || P == LookedAt) { P->CallHome(); } }
			PulledSince = Now(); EndAt = -1;
		}
		else if (Row.S == "Go")
		{
			Goal = Set->FindLodgedByView(Avatar->GetPawnViewLocation(), Dir, R.MaxRange);
			if (Goal)
			{
				Force = (Goal->GetRestPlace() - Avatar->Place) * (1.0 / R.ActiveTime); Force.Z = 0;
				ForceEnd = Now() + R.ActiveTime; EndAt = ForceEnd + R.RecoveryTime;
			}
		}
		else if (Row.S == "Triangle")
		{
			Charge = 0.f; Triangle = nullptr;
			for (ALarchPiece* P : Used) { P->Break(false); }
		}
		else
		{
			ELarchZoneKind Kind; TArray<ALarchPiece*> Pieces;
			if (ULarchAbility_Shape::Choose(Avatar, Dir, Kind, Pieces) && Kind == ShapeKind)
			{
				if (Kind == ELarchZoneKind::Circle)
				{
					ALarchPiece* P = Pieces[0];
					ALarchZone::Place(Avatar, Kind, { P->GetRestPlace() }, FMath::Max(P->GetRestRadius(), 120.f), Row);
					P->PinFor(R.WarnTime + 0.1f);
					UsedUp.push_back({ Now() + R.WarnTime, P });
				}
				else
				{
					ALarchZone::Place(Avatar, Kind, { Pieces[0]->GetRestPlace(), Pieces[1]->GetRestPlace() }, R.Radius, Row);
					for (ALarchPiece* P : Pieces) { P->PinFor(R.WarnTime + R.ActiveTime); }
				}
			}
		}
	}
	if (Doing == E::Go && Goal && ReleaseAt < 0 && Now() >= ForceEnd)
	{
		if (Goal->IsLodged() && FVector::Dist2D(Goal->GetActorLocation(), Avatar->Place) < 220.0) { Goal->PutInHand(); }
		Goal = nullptr;
	}
	if (Doing == E::Call && PulledSince >= 0 && EndAt < 0)
	{
		bool bUnderWay = false;
		for (const ALarchPiece* P : Set->GetAll()) { bUnderWay |= P->GetState() == ELarchPieceState::Returning; }
		if (Now() - PulledSince >= 1.6 || (!bUnderWay && Now() - PulledSince >= 0.15)) { EndAt = Now() + R.RecoveryTime; }
	}
	if (EndAt >= 0 && Now() >= EndAt) { Doing = E::None; EndAt = PulledSince = -1; }
}

// ------------------------------------ the parts of combat that go through the ability system in the game
void FLarchHit::TakePushFrom(const FLarchMoveRow& Row) { PushDistance = Row.PushbackDistance; PushTime = Row.PushbackDuration; StunTime = Row.HitStunTime; }
static void AddCharge(ALarchCharacter* C, float Amount) { C->Abilities.Charge = FMath::Min(C->Abilities.Charge + Amount, 100.f); }
void DealDamage(ALarchCharacter* Attacker, ALarchCharacter* Victim, float Damage)
{
	UAbilitySystemComponent& A = Victim->Abilities;
	if (Damage <= 0.f || A.Health <= 0.f) { return; }
	const float Old = A.Health;
	A.Health = FMath::Max(Old - Damage, 0.f);
	Attacker->DealtBy[Source] += Old - A.Health;
	LongestQuiet = FMath::Max(LongestQuiet, World.Time - LastDamage);
	LastDamage = World.Time;
	A.HealthChanged.Broadcast({ A.Health, Old });
	AddCharge(Attacker, Damage * 0.8f);
	AddCharge(Victim, Damage * 0.5f);
	if (A.Health <= 0.f) { Victim->State.Attributes.OnOutOfHealth.Broadcast(Attacker); A.CancelAll(); }
}
void SendPush(ALarchCharacter*, ALarchCharacter* Victim, const FVector& Direction, float Distance, float Time, float Stun)
{
	UAbilitySystemComponent& A = Victim->Abilities;
	A.CancelAll();
	FVector D(Direction.X, Direction.Y, 0);
	if (!D.Normalize()) { D = -Victim->GetActorForwardVector(); }
	A.Force = D * (Distance / FMath::Max(Time, 0.01f));
	A.ForceEnd = World.Time + Time;
	A.StunEnd = World.Time + FMath::Max3(Time, Stun, 0.05f);
}
float LarchCombat::ServerTime(const UObject*) { return float(World.Time); }
bool LarchCombat::IsRoundRunning(const UObject*) { return true; } // the bench only knows running rounds

ALarchPiece::ALarchPiece() {}
void ALarchPiece::OnMoveChanged() {}
void ALarchPiece::UpdateLook(float) {}
void ALarchPiece::BeginPlay() {}
void ALarchPiece::OnRep_Move() {}
void ALarchPiece::OnRep_Holder() {}
void ALarchPiece::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>&) const {}
ALarchZone::ALarchZone() {}
void ALarchZone::Draw() {}
void ALarchZone::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>&) const {}
ULarchPieceSet::ULarchPieceSet() {}
void ULarchPieceSet::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>&) const {}

// ------------------------------------------------------------------------------------------ one tick
static void StepWorld(double Dt)
{
	auto& People = TBenchList<ALarchCharacter>::All;
	for (ALarchCharacter* C : People) { if (C->Controller) { C->Controller->Tick(Dt); C->Yaw = C->Controller->GetControlRotation().Yaw; } }
	for (ALarchCharacter* C : People) { MoveCharacter(*C, Dt); }
	for (size_t I = 0; I < Shots.size();)
	{
		FShot& S = Shots[I];
		const FVector Way = S.V * Dt, Dir = Way.GetSafeNormal();
		FHitResult Wall;
		const bool bWall = World.Sweep(Wall, S.P, S.P + Way, S.Row->Radius, S.Row->Radius);
		const double Reach = bWall ? Wall.Distance : Way.Size();
		bool bGone = bWall || World.Time > S.Dies;
		for (ALarchPiece* P : TBenchList<ALarchPiece>::All)
		{
			const double Along = FMath::Clamp(FVector::DotProduct(P->Place - S.P, Dir), 0.0, Reach);
			if (!bGone && P->GetSide() != S.Shooter->Side && P->IsLodged() && (S.P + Dir * Along - P->Place).Size() < 27 + S.Row->Radius) { P->TakeHit(false); bGone = true; }
		}
		for (ALarchCharacter* C : People)
		{
			if (!bGone && LarchCombat::CanBeHitBy(C, S.Shooter) && RayToCharacter(*C, S.P, Dir, Reach, S.Row->Radius) >= 0)
			{
				FLarchHit Hit; Hit.Attacker = S.Shooter; Hit.Victim = C; Hit.Direction = S.V; Hit.Damage = S.Row->Damage; Hit.TakePushFrom(*S.Row);
				Source = "Flick"; LarchCombat::Apply(Hit); bGone = true;
			}
		}
		if (bGone) { Shots.erase(Shots.begin() + I); continue; }
		S.P += Way;
		++I;
	}
	World.Time += Dt;
	for (ALarchCharacter* C : People)
	{
		UAbilitySystemComponent& A = C->Abilities;
		A.DashCharges = FMath::Min(A.DashCharges + 0.25 * Dt, 2.0);
		AddCharge(C, 1.4f * Dt);
		C->Abilities.Step();
		for (size_t I = 0; I < A.UsedUp.size();)
		{
			if (World.Time < A.UsedUp[I].first) { ++I; continue; }
			if (A.UsedUp[I].second->IsLodged()) { A.UsedUp[I].second->Break(false); }
			A.UsedUp.erase(A.UsedUp.begin() + I);
		}
	}
	for (ALarchPiece* P : TBenchList<ALarchPiece>::All)
	{
		Source = P->GetState() == ELarchPieceState::Flying ? "Throw" : P->GetState() == ELarchPieceState::Returning ? "Call" : "Rest";
		P->Tick(Dt);
		if (P->Place.ContainsNaN()) { fprintf(stderr, "a piece is nowhere at %.2f\n", World.Time); exit(3); }
	}
	auto& Zones = TBenchList<ALarchZone>::All;
	for (size_t I = 0; I < Zones.size(); ++I)
	{
		Source = Zones[I]->GetKind() == ELarchZoneKind::Triangle ? "Triangle" : Zones[I]->GetKind() == ELarchZoneKind::Strip ? "Line" : "Point";
		if (!Zones[I]->bDestroyed) { Zones[I]->Tick(Dt); }
	}
	std::erase_if(Zones, [](ALarchZone* Z) { const bool bGone = Z->bDestroyed; if (bGone) { delete Z; } return bGone; });
}

int main(int Argc, char** Argv)
{
	std::map<std::string, std::string> Opt{ { "a", "Normal" }, { "b", "Normal" }, { "ea", "Burr" }, { "eb", "Coal" }, { "rounds", "20" }, { "seed", "1" }, { "hz", "60" }, { "verbose", "0" }, { "blocks", "" }, { "data", "" }, { "limit", "99" } };
	for (int I = 1; I + 1 < Argc; I += 2)
	{
		if (std::string(Argv[I]) == "--set") { Changes.push_back(Argv[I + 1]); }
		else { Opt[std::string(Argv[I]).substr(2)] = Argv[I + 1]; }
	}
	DataDir = Opt["data"];
	bVerbose = Opt["verbose"] == "1";
	BenchRandom.seed(std::stoi(Opt["seed"]));
	const double Dt = 1.0 / std::stod(Opt["hz"]);
	std::ifstream In(Opt["blocks"]); // from duel.py: half sizes of the yard, then x y yaw length width height
	In >> HalfX >> HalfY;
	for (double X, Y, Yaw, L, W, H; In >> X >> Y >> Yaw >> L >> W >> H;) { Blocks.push_back({ X, Y, L * 0.5, W * 0.5, H, std::cos(Yaw * M_PI / 180), std::sin(Yaw * M_PI / 180) }); }

	ALarchCharacter Fighters[2];
	ALarchBotController Brains[2];
	ULarchPieceSet Sets[2];
	for (int I = 0; I < 2; ++I)
	{
		ALarchCharacter& C = Fighters[I];
		C.Name = I ? "B" : "A"; C.World = &World; C.Side = I;
		LarchBotRules::ParseElement(Opt[I ? "eb" : "ea"].c_str(), C.Element);
		C.StartLocation = FVector(I ? 1300 : -1300, 0, 92); C.StartYaw = I ? 180 : 0;
		C.Place = C.StartLocation; C.Yaw = C.StartYaw;
		C.Abilities.Avatar = &C; C.Movement.Abilities = &C.Abilities; C.Pieces = &Sets[I];
		Sets[I].Owner = &C;
		TBenchList<ALarchCharacter>::All.push_back(&C);
		for (int Slot = 0; Slot < 3; ++Slot) { ALarchPiece* P = World.SpawnActorDeferred<ALarchPiece>(); P->Init(&C, Slot); Sets[I].Pieces.Add(P); }
	}
	for (int I = 0; I < 2; ++I)
	{
		const std::string Who = Opt[I ? "b" : "a"];
		ELarchBotLevel Level = ELarchBotLevel::Normal;
		if (Who == "Dummy") { continue; }
		if (!LarchBotRules::ParseLevel(Who.c_str(), Level)) { fprintf(stderr, "unknown level %s\n", Who.c_str()); return 2; }
		Brains[I].World = &World;
		Brains[I].SetControlRotation({ 0, Fighters[I].Yaw, 0 });
		Brains[I].Possess(&Fighters[I]);
		Brains[I].SetLevel(Level);
	}

	const int Rounds = std::stoi(Opt["rounds"]);
	const double Limit = std::stod(Opt["limit"]);
	int Won[2] = {}, Draws = 0, Timeouts = 0;
	double Fought = 0, Empty[2] = {}, Guarding[2] = {}, Shortest = 1e9, Longest = 0;
	for (int Round = 0; Round < Rounds; ++Round)
	{
		// As ALarchGameMode starts a round, without the countdown.
		for (int I = 0; I < 2; ++I)
		{
			ALarchCharacter& C = Fighters[I];
			C.Abilities.CancelAll();
			C.Abilities.Health = 100; C.Abilities.DashCharges = 2; C.Abilities.StunEnd = C.Abilities.ForceEnd = -1; C.Abilities.UsedUp.clear();
			if (Round % 5 == 0) { C.Abilities.Charge = 0; }
			C.Place = C.StartLocation; C.Yaw = C.StartYaw; C.Velocity = FVector(); C.JumpCount = 0; C.Movement.bFalling = false;
			if (C.Controller) { C.Controller->SetControlRotation({ 0, C.Yaw, 0 }); }
			Sets[I].TakeAllInHand();
		}
		Shots.clear();
		for (ALarchZone* Z : TBenchList<ALarchZone>::All) { delete Z; }
		TBenchList<ALarchZone>::All.clear();
		const double Began = LastDamage = World.Time;
		while (World.Time - Began < Limit && Fighters[0].Abilities.Health > 0 && Fighters[1].Abilities.Health > 0)
		{
			StepWorld(Dt);
			for (int I = 0; I < 2; ++I) { Empty[I] += Sets[I].NumHeld() == 0 ? Dt : 0; Guarding[I] += Fighters[I].Abilities.bGuarding ? Dt : 0; }
		}
		const double Took = World.Time - Began;
		Fought += Took; Shortest = FMath::Min(Shortest, Took); Longest = FMath::Max(Longest, Took);
		const float A = Fighters[0].Abilities.Health, B = Fighters[1].Abilities.Health;
		Timeouts += A > 0 && B > 0;
		if (A == B) { ++Draws; } else { ++Won[A > B ? 0 : 1]; }
		if (bVerbose) { printf("%7.2f  === round %d: %.0f to %.0f after %.1f s\n", World.Time, Round + 1, A, B, Took); }
	}
	printf("rounds %d wins %d %d draws %d timeouts %d mean %.2f shortest %.1f longest %.1f quiet %.1f stuck %d minutes %.3f empty %.3f %.3f guarding %.3f %.3f\n",
		Rounds, Won[0], Won[1], Draws, Timeouts, Fought / Rounds, Shortest, Longest, LongestQuiet, NoProgress, Fought / 60, Empty[0] / Fought, Empty[1] / Fought, Guarding[0] / Fought, Guarding[1] / Fought);
	for (int I = 0; I < 2; ++I)
	{
		for (const auto& [What, Amount] : Fighters[I].DealtBy) { printf("dealt %d %s %.1f\n", I, What.c_str(), Amount); }
		for (const auto& [What, Times] : Fighters[I].Did) { printf("did %d %d %s\n", I, Times, What.c_str()); }
	}
	return 0;
}
