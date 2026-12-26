#pragma once

#include "CoreMinimal.h"
#include "AIController.h"
#include "Bot/LarchBotRules.h"
#include "Bot/LarchBotSkill.h"
#include "GameplayTagContainer.h"
#include "LarchTypes.h"
#include "LarchBotController.generated.h"

class ALarchCharacter;
class ULarchAbilitySystemComponent;
struct FOnAttributeChangeData;
struct FLarchMoveRow;

/**
 * The practice opponent: it walks, aims, throws, guards, dodges and uses its lying pieces. A first
 * version, until the team builds
 * the real bot with StateTree and the Environment Query System, which need assets made in the editor.
 *
 * Where it runs: on the server only. An AI controller is never sent to clients; they see the bot's
 * character move and shoot exactly as they see another player's.
 *
 * It plays by the players' rules. It walks with movement input, turns its view at a limited speed,
 * and presses and releases the same ability inputs a player's buttons do. The abilities then aim
 * through this controller's view point (ALarchCharacter::ComputeAim), wind up and
 * recover as for a player. The bot never deals damage or makes a shot itself.
 *
 * What it knows: its own character, and of its target what a player would see on the screen. One
 * exception, on purpose: it always knows where the target is, so it can come looking for it. It does
 * not shoot at what it cannot see.
 *
 * It has no map of the arena. It feels its way with short traces ("feelers"): along walls, over low
 * obstacles, and somewhere else when it makes no progress.
 */
UCLASS()
class LARCH_API ALarchBotController : public AAIController
{
	GENERATED_BODY()

public:
	ALarchBotController();

	/** Call once after the controller is made. Reads the level's numbers from Content/Data/LarchBotLevels.csv. */
	void SetLevel(ELarchBotLevel NewLevel);

	virtual void Tick(float DeltaSeconds) override;

	/** Turns the view towards the wanted direction. The engine's version drops the pitch unless a focus actor is set. */
	virtual void UpdateControlRotation(float DeltaTime, bool bUpdatePawn = true) override;

protected:
	virtual void OnPossess(APawn* InPawn) override;
	virtual void OnUnPossess() override;

	/** How often a summary line goes to the log. 0 switches it off. */
	UPROPERTY(EditDefaultsOnly, Category = "Bot")
	float SummarySeconds = 5.f;

	/** A target hidden for less than this still counts as seen, so a thin pillar does not cost the bot its reaction time again. */
	UPROPERTY(EditDefaultsOnly, Category = "Bot|Aim")
	float SightMemorySeconds = 0.35f;

	/** It presses the button only when its view is this close to where it wants to look. */
	UPROPERTY(EditDefaultsOnly, Category = "Bot|Aim")
	float AimedWithinDegrees = 5.f;

	/** How long it holds a button down. */
	UPROPERTY(EditDefaultsOnly, Category = "Bot|Attack")
	float ButtonHoldSeconds = 0.08f;

	/** How far ahead it feels for walls. */
	UPROPERTY(EditDefaultsOnly, Category = "Bot|Walking")
	float FeelerLength = 220.f;

	/** An obstacle whose top is lower than this above the feet is jumped over. One jump lifts the feet 147 cm. */
	UPROPERTY(EditDefaultsOnly, Category = "Bot|Walking")
	float JumpableHeight = 130.f;

	/** It jumps when the low obstacle is this close. */
	UPROPERTY(EditDefaultsOnly, Category = "Bot|Walking")
	float JumpDistance = 130.f;

	/** Strafing and backing off, it looks this far ahead whether it would still have a shot from there. */
	UPROPERTY(EditDefaultsOnly, Category = "Bot|Walking")
	float LookAheadDistance = 150.f;

	/** Coming out from behind cover it walks on for this long after the shot opens, so it does not stop on the very edge. */
	UPROPERTY(EditDefaultsOnly, Category = "Bot|Walking")
	float ClearOfCoverSeconds = 0.3f;

	/**
	 * Near its target but without a shot for this long, it stops coming closer and tries another way
	 * (ChangePlan). Long enough to walk up to the arena's largest block and round it, about 4 seconds.
	 */
	UPROPERTY(EditDefaultsOnly, Category = "Bot|Walking")
	float PatienceSeconds = 4.f;

	/** The same for a target high above, where coming closer only makes the view worse. */
	UPROPERTY(EditDefaultsOnly, Category = "Bot|Walking")
	float PatienceBelowSeconds = 0.8f;

	/** While coming closer, it checks its progress this often ... */
	UPROPERTY(EditDefaultsOnly, Category = "Bot|Walking")
	float ProgressCheckSeconds = 1.25f;

	/** ... and tries something else if it is less than this far from where it was. */
	UPROPERTY(EditDefaultsOnly, Category = "Bot|Walking")
	float ProgressMinDistance = 120.f;

private:
	/** What one feeler found. */
	enum class EPath : uint8
	{
		Free,
		/** Something low enough to jump over or onto. */
		Low,
		Blocked
	};

	// The steps of one thought, in the order they run every tick.
	void Think(float DeltaSeconds);
	void ChooseTarget();
	void UpdateSight();
	void Aim(float DeltaSeconds);
	void Walk();
	void DashSometimes();
	/** Answers what flies at it or is about to hit where it stands. True while it is busy with that. */
	bool Defend();
	void Fight();
	void CallPieces(bool bAll);
	/** Where the next throw should come down, from the target's feet: on them, behind them, or at a corner of a triangle. */
	FVector PlanThrow() const;
	/** The way out of whatever hurts here, or zero when nothing does. */
	FVector FindWayOut(float& OutSecondsLeft) const;

	/** The direction to walk to get where Wanted points: Wanted itself, or a way along what is in front. */
	FVector Steer(const FVector& Wanted);
	EPath Feel(const FVector& Direction, float Length, float& OutDistance) const;
	void TrySomethingElse();
	void ChangePlan(const FVector& ToTarget);
	/** The target stands on something too high to jump onto in one go. */
	bool IsTargetAbove() const;
	/** True when the shot at the target would still be open after some steps in this direction. */
	bool KeepsShot(const FVector& Direction) const;
	/** False when there is no floor within reach below this point: the edge of the level. */
	bool HasFloorBelow(const FVector& Point) const;
	void JumpNow();

	/** Presses a button and remembers to release it. Returns true if a new ability started. */
	bool Press(ELarchAbilityInputID InputID, const FGameplayTag& StateWhileActive);
	void ReleaseButtons(bool bAll);

	/** True when nothing solid is between two points. Radius 0 is a line, more is a ball that must fit through. */
	bool IsClear(const FVector& From, const FVector& To, float Radius) const;

	void SetTarget(ALarchCharacter* NewTarget);
	void ForgetFight();
	void OnTargetHealthChanged(const FOnAttributeChangeData& Data);
	void OnKnockedOut(AActor* InstigatorActor);
	void LogSummary();

	double Now() const;
	FString Describe() const;

	ELarchBotLevel Level = ELarchBotLevel::Normal;
	FLarchBotSkill Skill;

	TWeakObjectPtr<ALarchCharacter> Self;
	TWeakObjectPtr<ULarchAbilitySystemComponent> Abilities;
	TWeakObjectPtr<ALarchCharacter> Target;
	FDelegateHandle TargetHealthHandle;
	double NextTargetTime = 0.0;

	// Sight.
	bool bSeesTarget = false;
	/** The path a shot would take to the target is open. */
	bool bShotIsClear = false;
	double SeenSince = 0.0;
	double LastSeenTime = 0.0;

	// Aim.
	FRotator WantedView = FRotator::ZeroRotator;
	/** Part of the target to aim at, above its middle: the chest, or the head over a low wall. */
	float AimHeight = 0.f;
	FVector2D AimError = FVector2D::ZeroVector;
	FVector2D AimErrorGoal = FVector2D::ZeroVector;
	double NextAimErrorTime = 0.0;
	/** Until then a throw is winding up, so the view points at the ground where the target will be. */
	double ThrowAimUntil = 0.0;
	FVector ThrowOffset = FVector::ZeroVector;

	// Attack.
	double NextShotTime = 0.0;
	/** It thinks about its lying pieces now and then, not every tick. */
	double NextTrickTime = 0.0;
	/** Defence: the piece it has made up its mind about, and until when it holds the guard. */
	TWeakObjectPtr<const class ALarchPiece> AnsweredPiece;
	double AnsweredAt = 0.0;
	bool bAnswers = false;
	double GuardUntil = 0.0;
	/** It has seen the target begin a throw, and since when. */
	double SawThrowSince = 0.0;
	bool bGuardsThrow = false;
	/** The next three throws go round the target, for a triangle. */
	bool bMakesTriangle = false;
	double NextTriangleTime = 0.0;
	double TriangleSince = 0.0;
	/** Seconds since it first noticed that it stands badly. */
	double InDangerSince = 0.0;

	struct FHeldButton
	{
		ELarchAbilityInputID InputID = ELarchAbilityInputID::None;
		double ReleaseTime = 0.0;
	};
	TArray<FHeldButton> HeldButtons;

	// Walking.
	ELarchBotMove Move = ELarchBotMove::Approach;
	float StrafeSide = 1.f;
	double NextStrafeChange = 0.0;
	/** The way round the obstacle in front: 1 right, -1 left, 0 not decided. Kept until the way is free again. */
	float DetourSide = 0.f;
	FVector EscapeDirection = FVector::ZeroVector;
	double EscapeUntil = 0.0;
	FVector ProgressFrom = FVector::ZeroVector;
	double ProgressSince = 0.0;
	/** The last moment it had no shot, and since when it has been near its target without one. */
	double LastNoShotTime = 0.0;
	double NearWithoutShotSince = 0.0;
	double JumpReleaseTime = 0.0;
	double NextDashTime = 0.0;
	/** A dash goes where the character was last told to walk, so the bot walks that way for one tick, then presses. */
	bool bDashNextTick = false;
	FVector DashDirection = FVector::ZeroVector;

	bool bStunned = false;
	/** After a knockout: wait for the reset to put the character back at its start. */
	double ActAgainTime = 0.0;

	// For the log only. Nothing here steers the bot.
	struct FTally
	{
		int32 Flicks = 0;
		int32 Throws = 0;
		int32 Calls = 0;
		int32 Shapes = 0;
		int32 Guards = 0;
		int32 Trips = 0;
		int32 Dashes = 0;
		int32 Jumps = 0;
		int32 TargetHurt = 0;
		int32 Stuns = 0;
		int32 Stuck = 0;
		int32 NewPlans = 0;
		int32 KnockedOut = 0;
		double Walked = 0.0;
	};
	FTally Tally;
	FVector LastLocation = FVector::ZeroVector;
	double NextSummaryTime = 0.0;
	bool bEverSawTarget = false;
};
