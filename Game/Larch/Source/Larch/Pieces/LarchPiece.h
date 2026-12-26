#pragma once

#include "CoreMinimal.h"
#include "Engine/NetSerialization.h"
#include "GameFramework/Actor.h"
#include "LarchTypes.h"
#include "LarchPiece.generated.h"

class ALarchCharacter;
class ULarchMarks;
class UMaterialInstanceDynamic;
class USphereComponent;
class UStaticMeshComponent;

/** What a piece is doing, since when, and from where to where. Every machine works out the rest by itself. */
USTRUCT()
struct FLarchPieceMove
{
	GENERATED_BODY()

	UPROPERTY()
	ELarchPieceState State = ELarchPieceState::Held;

	/** Server time in seconds at which this began. */
	UPROPERTY()
	float StartTime = 0.f;

	/** Of the flight, the way home or the re-forming. 0 for states without an end. */
	UPROPERTY()
	float Duration = 0.f;

	UPROPERTY()
	FVector_NetQuantize10 From = FVector::ZeroVector;

	UPROPERTY()
	FVector_NetQuantize10 To = FVector::ZeroVector;

	/** False for a piece that was knocked out of a guard: it only falls, it does not hit. */
	UPROPERTY()
	bool bHurts = true;
};

/**
 * One of a fighter's three pieces.
 *
 * Its movement is not replicated. The server sends only what the piece began to do and when
 * (FLarchPieceMove); every machine works out the same position from that. The server alone decides
 * what is hit, with the same sums (Combat/LarchRules).
 */
UCLASS()
class LARCH_API ALarchPiece : public AActor
{
	GENERATED_BODY()

public:
	ALarchPiece();

	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	// Server only. -------------------------------------------------------------------------------

	void Init(ALarchCharacter* InHolder, int32 InSlot);
	/** Lets go of it. To is where it will lie; a wall in the way has been dealt with already. */
	void Throw(const FVector& From, const FVector& To);
	void CallHome();
	/** Knocked out of its owner's guard: falls a few metres away and lies there. */
	void KnockOut(const FVector& To);
	/** Back in the hand at once: the owner travelled to it, or a round begins. */
	void PutInHand();
	/** Broken by the other side, or used up by a move. Comes back after a while. */
	void Break(bool bByEnemy);
	void TakeHit(bool bHeavy);
	/** While a line stands on it, it can be neither called nor broken. */
	void PinFor(float Seconds);

	// Everywhere. --------------------------------------------------------------------------------

	ELarchPieceState GetState() const { return Move.State; }
	bool IsHeld() const { return Move.State == ELarchPieceState::Held; }
	bool IsLodged() const { return Move.State == ELarchPieceState::Lodged; }
	bool IsPinned() const;
	/** Seconds since the present state began, by the server's clock. */
	float GetStateSeconds() const;
	float GetStateDuration() const { return Move.Duration; }
	/** Where a thrown piece will lie, or where it lies. */
	FVector GetRestPlace() const { return Move.To; }
	/** The circle in which the other side is hurt right now. 0 when it does not lie. */
	float GetRestRadius() const;
	ALarchCharacter* GetHolder() const { return Holder; }
	int32 GetSlot() const { return Slot; }
	uint8 GetSide() const;
	ELarchElement GetElement() const;

	static constexpr float BodyRadius = 17.f;
	static constexpr float ReformSeconds = 5.f;

protected:
	virtual void BeginPlay() override;

	UFUNCTION()
	void OnRep_Move();
	UFUNCTION()
	void OnRep_Holder();

private:
	void SetMove(ELarchPieceState State, const FVector& From, const FVector& To, float Duration, bool bHurts = true);
	/** Runs on every machine when a new state begins. */
	void OnMoveChanged();

	FVector FindPlace(float DeltaSeconds) const;
	FVector FindHeldPlace() const;
	void ServerTick(const FVector& Before, const FVector& Now);
	void HurtWhoStandsNear();
	void UpdateLook(float DeltaSeconds);
	void RefreshMeshes();
	float ServerNow() const;

	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<USphereComponent> Body;

	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<UStaticMeshComponent> Visual;

	/** The circle of danger, the coming circle, and the mark where a throw will land. */
	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<ULarchMarks> Marks;

	/** The line of short marks between the piece and its owner. */
	UPROPERTY(VisibleAnywhere, Category = "Components")
	TObjectPtr<ULarchMarks> Tether;

	UPROPERTY(ReplicatedUsing = OnRep_Holder)
	TObjectPtr<ALarchCharacter> Holder;

	UPROPERTY(Replicated)
	uint8 Slot = 0;

	UPROPERTY(ReplicatedUsing = OnRep_Move)
	FLarchPieceMove Move;

	UPROPERTY(Replicated)
	float PinnedUntil = 0.f;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> Looks;

	/** Server: hits it can still take. A heavy one takes them all. */
	int32 HitsLeft = 4;
	bool bHasHit = false;
	float NextHurtTime = 0.f;

	bool bShowsOpen = false;
	uint8 LookSide = 255;
	ELarchElement LookElement = ELarchElement::Burr;
	float Spin = 0.f;
};
