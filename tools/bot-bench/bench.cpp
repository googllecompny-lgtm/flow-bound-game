// Plays short matches with the practice bot's real source files and a stand-in engine. See README.md.
#include "FakeUnreal.h"
#include <fstream>
#include <sstream>
#define private public
#define protected public
#include "Bot/SpikeBotController.h"
#undef private
#undef protected

std::mt19937 BenchRandom;
std::vector<ASpikeCharacter*> BenchCharacters;
static UWorld World;
static bool bVerbose = false;
static int LostSight = 0, SawTarget = 0, NoProgress = 0;

void BenchLog(const FString& Line)
{
	LostSight += Line.S.find("lost sight") != std::string::npos;
	SawTarget += Line.S.find(": sees ") != std::string::npos;
	NoProgress += Line.S.find("no progress") != std::string::npos;
	if (bVerbose) { printf("%7.2f  %s\n", World.Time, *Line); }
}

// ------------------------------------------------------------------------------- tables and arena
static std::map<std::string, std::map<std::string, float>> ReadCsv(const std::string& Path)
{
	std::ifstream In(Path);
	if (!In) { fprintf(stderr, "cannot read %s\n", Path.c_str()); exit(2); }
	std::map<std::string, std::map<std::string, float>> Table;
	std::vector<std::string> Head;
	for (std::string Line; std::getline(In, Line);)
	{
		std::stringstream Cells(Line);
		std::vector<std::string> Row;
		for (std::string Cell; std::getline(Cells, Cell, ',');) { Row.push_back(Cell); }
		if (Head.empty()) { Head = Row; continue; }
		for (size_t I = 1; I < Row.size(); ++I) { Table[Row[0]][Head[I]] = std::stof(Row[I]); }
	}
	return Table;
}
static std::string DataDir;
const FSpikeMoveRow* USpikeMoveLibrary::FindMove(const UObject*, FName Name)
{
	static std::map<std::string, FSpikeMoveRow> Rows;
	if (Rows.empty())
	{
		for (auto& [Key, C] : ReadCsv(DataDir + "/SpikeMoves.csv"))
		{
			FSpikeMoveRow& R = Rows[Key];
#define COPY(F) R.F = C[#F];
			COPY(StartupTime) COPY(RecoveryTime) COPY(EnergyCost) COPY(Damage) COPY(ProjectileSpeed) COPY(ProjectileRadius) COPY(ProjectileGravityScale)
			COPY(MaxRange) COPY(MuzzleForward) COPY(MuzzleRight) COPY(MuzzleUp) COPY(PushbackDistance) COPY(PushbackDuration) COPY(HitStunTime) COPY(DashDistance) COPY(DashDuration)
		}
	}
	return &Rows.at(Name.S);
}
FSpikeBotSkill FSpikeBotSkill::Load(ESpikeBotLevel Level)
{
	auto C = ReadCsv(DataDir + "/SpikeBotLevels.csv").at(SpikeBotRules::LevelToText(Level));
	FSpikeBotSkill R;
	COPY(ReactionTime) COPY(AimErrorDegrees) COPY(TurnRateDegrees) COPY(ShotPause) COPY(DashInterval) COPY(HeavyChance) COPY(PreferredDistance) COPY(DistanceSlack)
	return R;
}

/** A solid piece, as in FSpikeArenaLayout::MakeStandInBox. Axes are the box's own, in the world. */
struct FBox3
{
	FVector Centre, Extent, AxisX, AxisY, AxisZ;
	double Bound;
	// For walking: the footprint, the top, and for a slope the direction it rises in.
	double MinX, MinY, MaxX, MaxY, Top;
	bool bRamp;
	FVector Pivot, Up; double Run;
};
static std::vector<FBox3> Boxes;
static double FloorHalf = 1e9; // half the side of the floor, for the bare level that ends in thin air
static bool OnFloor(double X, double Y) { return std::fabs(X) < FloorHalf && std::fabs(Y) < FloorHalf; }
static void ReadArena(const std::string& Path)
{
	std::ifstream In(Path); // lines written by bench.py: x y z yaw sizex sizey sizez ramp
	double X, Y, Z, Yaw, SX, SY, SZ; int Ramp;
	while (In >> X >> Y >> Z >> Yaw >> SX >> SY >> SZ >> Ramp)
	{
		FBox3 B;
		const FRotator Turn(0, Yaw, 0);
		B.Pivot = FVector(X, Y, Z); B.bRamp = Ramp; B.Top = Z + SZ; B.Run = SX;
		B.Up = Turn.Vector();
		FVector Centre(0, 0, SZ * 0.5), Extent(SX * 0.5, SY * 0.5, SZ * 0.5);
		double Pitch = 0;
		if (Ramp)
		{
			Pitch = std::atan2(SZ, SX);
			const double Thick = SZ / std::cos(Pitch);
			Centre = FVector(std::sin(Pitch) * Thick * 0.5, 0, SZ * 0.5 - std::cos(Pitch) * Thick * 0.5);
			Extent = FVector(std::hypot(SX, SZ) * 0.5, SY * 0.5, Thick * 0.5);
		}
		const FRotator Full(Pitch * 180.0 / M_PI, Yaw, 0);
		B.Centre = B.Pivot + Turn.RotateVector(Centre);
		B.Extent = Extent;
		B.AxisX = Full.RotateVector({ 1, 0, 0 }); B.AxisY = Full.RotateVector({ 0, 1, 0 }); B.AxisZ = Full.RotateVector({ 0, 0, 1 });
		B.Bound = Extent.Size();
		const bool bSwap = std::fmod(std::fabs(Yaw), 180.0) > 45.0;
		const double HX = (bSwap ? SY : SX) * 0.5, HY = (bSwap ? SX : SY) * 0.5;
		B.MinX = X - HX; B.MaxX = X + HX; B.MinY = Y - HY; B.MaxY = Y + HY;
		Boxes.push_back(B);
	}
	if (Boxes.empty()) { fprintf(stderr, "no arena in %s\n", Path.c_str()); exit(2); }
}

static FVector ToLocal(const FBox3& B, const FVector& P)
{
	const FVector D = P - B.Centre;
	return { FVector::DotProduct(D, B.AxisX), FVector::DotProduct(D, B.AxisY), FVector::DotProduct(D, B.AxisZ) };
}
static double PointToBox(const FBox3& B, const FVector& P, FVector& OutNormal)
{
	const FVector L = ToLocal(B, P);
	const FVector D(L.X - FMath::Clamp(L.X, -B.Extent.X, B.Extent.X), L.Y - FMath::Clamp(L.Y, -B.Extent.Y, B.Extent.Y), L.Z - FMath::Clamp(L.Z, -B.Extent.Z, B.Extent.Z));
	OutNormal = (B.AxisX * D.X + B.AxisY * D.Y + B.AxisZ * D.Z).GetSafeNormal();
	return D.Size();
}
static double CoreToBox(const FBox3& B, const FVector& C, double Half, FVector& OutNormal)
{
	if (Half <= 0.0) { return PointToBox(B, C, OutNormal); }
	double Lo = -Half, Hi = Half; // the distance is a convex function of the height, so close in on its lowest point
	for (int I = 0; I < 24; ++I)
	{
		const double M1 = Lo + (Hi - Lo) / 3, M2 = Hi - (Hi - Lo) / 3;
		FVector N;
		if (PointToBox(B, C + FVector(0, 0, M1), N) < PointToBox(B, C + FVector(0, 0, M2), N)) { Hi = M2; } else { Lo = M1; }
	}
	return PointToBox(B, C + FVector(0, 0, (Lo + Hi) * 0.5), OutNormal);
}
bool UWorld::Sweep(FHitResult& Hit, const FVector& From, const FVector& To, double Radius, double HalfHeight) const
{
	const FVector Way = To - From;
	const double Length = Way.Size();
	const FVector Dir = Way.GetSafeNormal();
	const double Half = FMath::Max(HalfHeight - Radius, 0.0), Fat = FMath::Max(Radius, 0.01);
	double Best = Length + 1;
	for (const FBox3& B : Boxes)
	{
		const double Along = FMath::Clamp(FVector::DotProduct(B.Centre - From, Dir), 0.0, Length);
		if ((From + Dir * Along - B.Centre).Size() > B.Bound + HalfHeight + 1) { continue; }
		double T = 0;
		for (int I = 0; I < 400 && T < Best && T <= Length; ++I)
		{
			FVector N;
			const double Gap = CoreToBox(B, From + Dir * T, Half, N) - Fat;
			if (Gap < 0.02)
			{
				// Moving away from something that is touched is not a hit.
				if (T == 0 && Gap > -0.02 && FVector::DotProduct(N, Dir) >= 0) { break; }
				Best = T; Hit.Distance = T; Hit.ImpactPoint = From + Dir * T; Hit.ImpactNormal = N; Hit.bStartPenetrating = (T == 0 && Gap < -0.02);
				break;
			}
			T += Gap;
		}
	}
	// The floor, z = 0.
	const double Low = From.Z - Half - Fat;
	if (Dir.Z < 0 && Low + Dir.Z * Length < 0)
	{
		const double T = FMath::Max(Low, 0.0) / -Dir.Z;
		if (T < Best && OnFloor(From.X + Dir.X * T, From.Y + Dir.Y * T)) { Best = T; Hit.Distance = T; Hit.ImpactPoint = From + Dir * T; Hit.ImpactNormal = FVector::UpVector; Hit.bStartPenetrating = Low < -0.02; }
	}
	return Best <= Length;
}

// ------------------------------------------------------------------------------------- characters
/** Distance along a ray to a character's capsule, or -1. */
static double RayToCharacter(const ASpikeCharacter& C, const FVector& From, const FVector& Dir, double Length, double Fat)
{
	for (double T = 0; T <= Length;)
	{
		const FVector P = From + Dir * T;
		const FVector Core = C.Location + FVector(0, 0, FMath::Clamp(P.Z - C.Location.Z, -54.0, 54.0));
		const double Gap = (P - Core).Size() - 38 - Fat;
		if (Gap < 0.05) { return T; }
		T += Gap;
	}
	return -1;
}
// The next two follow the functions of the same name in Character/SpikeCharacter.cpp.
FVector ASpikeCharacter::GetMuzzleLocation(const FVector& Offset) const
{
	const FVector Muzzle = Location + GetActorRotation().RotateVector(Offset);
	FHitResult Hit;
	return ::World.Sweep(Hit, Location, Muzzle, 0, 0) ? Location : Muzzle;
}
void ASpikeCharacter::ComputeAim(float MaxRange, const FVector& Offset, FVector& OutMuzzle, FVector& OutDirection) const
{
	OutMuzzle = GetMuzzleLocation(Offset);
	const FVector Eye = GetPawnViewLocation(), Look = (Controller ? Controller->GetControlRotation() : View).Vector();
	double T = MaxRange;
	FHitResult Hit;
	if (::World.Sweep(Hit, Eye, Eye + Look * MaxRange, 0, 0)) { T = Hit.Distance; }
	for (const ASpikeCharacter* C : BenchCharacters)
	{
		const double D = C == this ? -1 : RayToCharacter(*C, Eye, Look, T, 0);
		if (D >= 0) { T = D; }
	}
	const FVector FromMuzzle = (Eye + Look * T - OutMuzzle).GetSafeNormal();
	OutDirection = FVector::DotProduct(FromMuzzle, Look) > 0.5 ? FromMuzzle : Look;
}

void USpikeAbilitySystemComponent::AbilityInputPressed(ESpikeAbilityInputID InputID)
{
	const bool bDash = InputID == ESpikeAbilityInputID::Dash;
	const FSpikeMoveRow* Row = USpikeMoveLibrary::FindMove(nullptr, bDash ? "Dash" : InputID == ESpikeAbilityInputID::HeavyAttack ? "HeavyShot" : "LightShot");
	if (HasMatchingGameplayTag(SpikeTags::State_Stunned) || HasMatchingGameplayTag(bDash ? SpikeTags::State_Dashing : SpikeTags::State_Attacking) || Energy < Row->EnergyCost) { return; }
	Energy -= Row->EnergyCost;
	if (bDash)
	{
		FVector D = Avatar->LastInput;
		D.Z = 0;
		if (!D.Normalize()) { D = Avatar->GetActorForwardVector(); }
		Force = D * (Row->DashDistance / Row->DashDuration);
		ForceEnd = DashEnd = World->Time + Row->DashDuration;
		return;
	}
	bHeavy = InputID == ESpikeAbilityInputID::HeavyAttack;
	FireAt = World->Time + Row->StartupTime;
	AttackEnd = FireAt + Row->RecoveryTime;
}

struct FShot { ASpikeCharacter* Shooter; const FSpikeMoveRow* Row; FVector P, V; double Dies; };
static std::vector<FShot> Shots;

static double TopAt(const FBox3& B, double X, double Y)
{
	if (!B.bRamp) { return B.Top; }
	const double Along = FVector::DotProduct(FVector(X, Y, 0) - FVector(B.Pivot.X, B.Pivot.Y, 0), B.Up) / B.Run + 0.5;
	return B.Pivot.Z + (B.Top - B.Pivot.Z) * FMath::Clamp(Along, 0.0, 1.0);
}
static bool Inside(const FBox3& B, double X, double Y, double Grow) { return X > B.MinX - Grow && X < B.MaxX + Grow && Y > B.MinY - Grow && Y < B.MaxY + Grow; }

/** A simple walking model: 2.5 dimensions, sliding along walls, steps up to 45 cm, plain jump arcs. */
static void MoveCharacter(ASpikeCharacter& C, double Dt)
{
	USpikeAbilitySystemComponent& A = C.State.Abilities;
	FVector Wish = C.ConsumeMovementInputVector();
	Wish.Z = 0;
	if (Wish.Size() > 1) { Wish = Wish.GetSafeNormal(); }
	const bool bStunned = A.HasMatchingGameplayTag(SpikeTags::State_Stunned);
	const bool bForced = World.Time < A.ForceEnd;
	const bool bDash = A.HasMatchingGameplayTag(SpikeTags::State_Dashing);

	if (C.bJumpPressed && !bForced)
	{
		C.bJumpPressed = false;
		if (C.CanJump())
		{
			if (C.JumpCount == 0 && C.Movement.bFalling) { ++C.JumpCount; }
			C.Velocity.Z = 760; ++C.JumpCount; C.Movement.bFalling = true;
		}
	}
	FVector Flat(C.Velocity.X, C.Velocity.Y, 0);
	if (bForced) { Flat = A.Force; }
	else
	{
		if (Flat.Size() > 620) { Flat = Flat.GetSafeNormal() * 620; }
		FVector Change = Wish * (bStunned ? 0 : 620) - Flat;
		Flat += Change.GetClampedToMaxSize((Wish.Size() > 0 ? 4200 : 3400) * (C.Movement.bFalling ? 0.55 : 1.0) * Dt);
	}
	double Feet = C.Location.Z - 92;
	const FVector Before = C.Location;
	const double Climb = C.Movement.bFalling ? 8 : 45;
	auto InTheWay = [&](const FBox3& B, double X, double Y) { return Inside(B, X, Y, 38) && TopAt(B, X, Y) > Feet + Climb && B.Pivot.Z < Feet + 184; };
	auto Blocked = [&](double X, double Y) { return std::any_of(Boxes.begin(), Boxes.end(), [&](const FBox3& B) { return InTheWay(B, X, Y); }); };
	if (!Blocked(C.Location.X + Flat.X * Dt, C.Location.Y)) { C.Location.X += Flat.X * Dt; }
	if (!Blocked(C.Location.X, C.Location.Y + Flat.Y * Dt)) { C.Location.Y += Flat.Y * Dt; }
	for (const FBox3& B : Boxes)
	{
		// Slipped off an edge and now beside the block it stood on: out by the nearest side.
		if (!InTheWay(B, C.Location.X, C.Location.Y)) { continue; }
		const double Out[4] = { C.Location.X - (B.MinX - 38), B.MaxX + 38 - C.Location.X, C.Location.Y - (B.MinY - 38), B.MaxY + 38 - C.Location.Y };
		const int Side = int(std::min_element(Out, Out + 4) - Out);
		const double Step = FMath::Min(Out[Side], 600 * Dt) * (Side % 2 ? 1 : -1);
		(Side < 2 ? C.Location.X : C.Location.Y) += Step;
	}
	double Ground = OnFloor(C.Location.X, C.Location.Y) ? 0 : -1e9;
	for (const FBox3& B : Boxes)
	{
		const double Top = TopAt(B, C.Location.X, C.Location.Y);
		if (Inside(B, C.Location.X, C.Location.Y, 15) && Top <= Feet + Climb + 1) { Ground = FMath::Max(Ground, Top); }
	}
	double Up = C.Velocity.Z;
	if (bForced && bDash) { Up = 0; }
	else if (C.Movement.bFalling)
	{
		Up -= 1960 * Dt;
		Feet += Up * Dt;
		if (Up <= 0 && Feet <= Ground) { Feet = Ground; Up = 0; C.Movement.bFalling = false; C.JumpCount = 0; }
	}
	else if (Feet - Ground > 45) { C.Movement.bFalling = true; Up = 0; }
	else { Feet = Ground; Up = 0; }
	C.Location.Z = Feet + 92;
	C.Velocity = FVector((C.Location.X - Before.X) / Dt, (C.Location.Y - Before.Y) / Dt, Up);
}

static void Hit(FShot& S, ASpikeCharacter& T)
{
	USpikeAbilitySystemComponent& A = T.State.Abilities;
	++S.Shooter->ShotsHit;
	const float Old = A.Health;
	A.Health = FMath::Max(Old - S.Row->Damage, 0.f);
	A.HealthChanged.Broadcast({ A.Health, Old });
	if (A.Health <= 0) { T.State.Attributes.OnOutOfHealth.Broadcast(S.Shooter); T.bResetPending = true; }
	A.AttackEnd = A.FireAt = A.DashEnd = -1; // a hit interrupts attack and dash
	FVector D = S.V; D.Z = 0;
	A.Force = D.GetSafeNormal() * (S.Row->PushbackDistance / S.Row->PushbackDuration);
	A.ForceEnd = World.Time + S.Row->PushbackDuration;
	A.StunEnd = World.Time + FMath::Max(S.Row->PushbackDuration, S.Row->HitStunTime);
}

static void StepWorld(double Dt)
{
	for (ASpikeCharacter* C : BenchCharacters)
	{
		if (C->Controller) { C->Controller->Tick(Dt); C->Yaw = C->Controller->GetControlRotation().Yaw; }
	}
	for (ASpikeCharacter* C : BenchCharacters) { MoveCharacter(*C, Dt); }
	for (size_t I = 0; I < Shots.size();)
	{
		FShot& S = Shots[I];
		S.V.Z -= 980 * S.Row->ProjectileGravityScale * Dt;
		const FVector Way = S.V * Dt;
		FHitResult Wall;
		const bool bWall = World.Sweep(Wall, S.P, S.P + Way, S.Row->ProjectileRadius, S.Row->ProjectileRadius);
		const double Reach = bWall ? Wall.Distance : Way.Size();
		ASpikeCharacter* Struck = nullptr;
		for (ASpikeCharacter* C : BenchCharacters)
		{
			if (C != S.Shooter && RayToCharacter(*C, S.P, Way.GetSafeNormal(), Reach, S.Row->ProjectileRadius) >= 0) { Struck = C; }
		}
		if (Struck) { Hit(S, *Struck); }
		if (Struck || bWall || World.Time > S.Dies) { Shots.erase(Shots.begin() + I); continue; }
		S.P += Way;
		++I;
	}
	World.Time += Dt;
	for (ASpikeCharacter* C : BenchCharacters)
	{
		USpikeAbilitySystemComponent& A = C->State.Abilities;
		A.Energy = FMath::Min(A.Energy + 12.0 * Dt, 100.0);
		if (C->bResetPending)
		{
			C->bResetPending = false;
			++C->KnockedOut;
			A.Health = A.Energy = 100;
			A.AttackEnd = A.FireAt = A.DashEnd = A.StunEnd = A.ForceEnd = -1;
			C->Location = C->StartLocation; C->Velocity = FVector(); C->JumpCount = 0; C->Movement.bFalling = false;
		}
		if (A.FireAt >= 0 && World.Time >= A.FireAt)
		{
			A.FireAt = -1;
			const FSpikeMoveRow* Row = USpikeMoveLibrary::FindMove(nullptr, A.bHeavy ? "HeavyShot" : "LightShot");
			FVector Muzzle, Dir;
			C->ComputeAim(Row->MaxRange, Row->GetMuzzleOffset(), Muzzle, Dir);
			Shots.push_back({ C, Row, Muzzle, Dir * Row->ProjectileSpeed, World.Time + Row->MaxRange / Row->ProjectileSpeed });
			++C->ShotsFired;
		}
	}
}

/** What the person at the other end does, when that is not a second bot. */
static void MovePerson(ASpikeCharacter& P, const std::string& How)
{
	if (How == "hold")
	{
		// Walks back to its place whenever a hit has pushed it away.
		FVector D = P.StartLocation - P.Location; D.Z = 0;
		if (D.Size() > 30) { P.AddMovementInput(D.GetSafeNormal(), 1); }
	}
	if (How == "strafe") { P.AddMovementInput(FVector(0, std::fmod(World.Time, 2.4) < 1.2 ? 1 : -1, 0), 1); }
	if (How == "circle")
	{
		// Round the centre slab, past all the cover, the way a person runs away.
		static const FVector Way[] = { { 1700, 400, 0 }, { 600, 250, 0 }, { 300, 700, 0 }, { -600, 500, 0 }, { -1700, 300, 0 }, { -1000, -350, 0 }, { -300, -700, 0 }, { 600, -500, 0 }, { 1700, -300, 0 } };
		static int Next = 0;
		static double Since = 0;
		FVector D = Way[Next] - P.Location; D.Z = 0;
		if (D.Size() < 80 || World.Time - Since > 5) { Next = (Next + 1) % 9; Since = World.Time; }
		P.AddMovementInput(D.GetSafeNormal(), 1);
	}
}

int main(int Argc, char** Argv)
{
	std::map<std::string, std::string> Opt{ { "level", "Normal" }, { "person", "still" }, { "seconds", "90" }, { "seed", "1" }, { "hz", "60" }, { "at", "" }, { "verbose", "0" }, { "from", "" }, { "floor", "0" } };
	for (int I = 1; I + 1 < Argc; I += 2) { Opt[std::string(Argv[I]).substr(2)] = Argv[I + 1]; }
	DataDir = Opt["data"];
	ReadArena(Opt["arena"]);
	if (Opt["floor"] != "0") { Boxes.clear(); FloorHalf = std::stod(Opt["floor"]); }
	bVerbose = Opt["verbose"] == "1";
	BenchRandom.seed(std::stoi(Opt["seed"]));
	const double Dt = 1.0 / std::stod(Opt["hz"]);
	const int Steps = int(std::stod(Opt["seconds"]) / Dt);

	ASpikeCharacter First, Bot;
	auto Place = [](ASpikeCharacter& C, const char* Name, FVector At, double Yaw, std::string Where) {
		C.Name = Name; C.World = &World; C.Yaw = Yaw;
		if (!Where.empty()) { std::replace(Where.begin(), Where.end(), ',', ' '); std::stringstream(Where) >> At.X >> At.Y >> At.Z; }
		C.StartLocation = C.Location = At + FVector(0, 0, 92);
		C.State.Abilities.World = &World; C.State.Abilities.Avatar = &C; C.Movement.Abilities = &C.State.Abilities;
		BenchCharacters.push_back(&C);
	};
	Place(First, "First", FVector(-2000, 0, 0), 0, Opt["at"]);
	Place(Bot, "Bot", FVector(2000, 0, 0), 180, Opt["from"]);

	ESpikeBotLevel Level = ESpikeBotLevel::Normal;
	if (!SpikeBotRules::ParseLevel(Opt["level"].c_str(), Level)) { fprintf(stderr, "unknown level\n"); return 2; }
	ASpikeBotController Brain, SecondBrain;
	Brain.World = SecondBrain.World = &World;
	const bool bTwoBots = Opt["person"] == "bot";
	auto Start = [&](ASpikeBotController& B, ASpikeCharacter& C) { B.SetControlRotation({ 0, C.Yaw, 0 }); B.Possess(&C); B.SetLevel(Level); };
	Start(Brain, Bot);
	if (bTwoBots) { Start(SecondBrain, First); }

	// What a person watching would notice.
	double ClearTime = 0, FirstSeen = -1, Hidden = 0, LongestHidden = 0;
	int MoveChanges = 0, Reversals = 0;
	ESpikeBotMove LastMove = Brain.Move;
	FVector Mark = Bot.Location, LastWay;
	const int MarkEvery = FMath::Max(int(0.1 / Dt), 1);
	for (int I = 0; I < Steps; ++I)
	{
		if (!bTwoBots) { MovePerson(First, Opt["person"]); }
		StepWorld(Dt);
		ClearTime += Brain.bShotIsClear ? Dt : 0;
		if (Brain.bSeesTarget && FirstSeen < 0) { FirstSeen = World.Time; }
		Hidden = Brain.bSeesTarget ? 0 : Hidden + Dt;
		if (FirstSeen >= 0) { LongestHidden = FMath::Max(LongestHidden, Hidden); }
		MoveChanges += Brain.Move != LastMove; LastMove = Brain.Move;
		if (Opt["trace"] == "1" && I % 12 == 0)
		{
			printf("%7.2f  person %s at %s move %d sees %d open %d escape %.2f near-since %.2f detour %.0f\n", World.Time, *First.Location.ToCompactString(), *Bot.Location.ToCompactString(), int(Brain.Move), Brain.bSeesTarget, Brain.bShotIsClear, Brain.EscapeUntil - World.Time, World.Time - Brain.NearWithoutShotSince, Brain.DetourSide);
		}
		if (I % MarkEvery == MarkEvery - 1)
		{
			FVector Way = Bot.Location - Mark; Way.Z = 0;
			if (Way.Size() > 5 && LastWay.Size() > 5 && FVector::DotProduct(Way.GetSafeNormal(), LastWay.GetSafeNormal()) < -0.5) { ++Reversals; }
			if (Way.Size() < 500) { LastWay = Way; }
			Mark = Bot.Location;
		}
	}
	const double Minutes = World.Time / 60;
	printf("%-6s %-7s seed %-3s | first seen %5.1f s | shot open %3.0f %% | lost sight %5.1f/min | longest hidden %5.1f s | move changes %6.1f/min | about-turns %6.1f/min | no progress %4.1f/min | fired %3d hit %3d | knockouts given %d taken %d | stunned %d | at %s\n",
		Opt["level"].c_str(), Opt["person"].c_str(), Opt["seed"].c_str(), FirstSeen, 100 * ClearTime / World.Time, LostSight / Minutes / (bTwoBots ? 2 : 1), LongestHidden,
		MoveChanges / Minutes, Reversals / Minutes, NoProgress / Minutes / (bTwoBots ? 2 : 1), Bot.ShotsFired, Bot.ShotsHit, First.KnockedOut, Bot.KnockedOut, Brain.Tally.Stuns, *Bot.Location.ToCompactString());
	return 0;
}
