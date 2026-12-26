#pragma once

#include "CoreMinimal.h"
#include "LarchTypes.h"

class ALarchCharacter;
class APlayerController;

/**
 * The guided training: ten small goals, one after the other. It only watches. A goal is reached when the
 * player's own fighter has really done it, whatever key it was done with, so it cannot get out of step.
 * Runs in the training match that the menu starts with ?Lesson=1; the interface draws what it says.
 */
class FLarchLesson : public TSharedFromThis<FLarchLesson>
{
public:
	void Tick(APlayerController& Player, float DeltaSeconds);
	/** The next goal without having done this one. */
	void Skip();

	bool IsOver() const { return Step >= NumSteps(); }
	int32 GetStep() const { return Step; }
	static int32 NumSteps();
	/** The key to press, as short as it fits on a sign. Empty when there is none. */
	FText GetKey() const;
	FText GetGoal() const;
	FText GetWhy() const;
	int32 GetDone() const { return Done; }
	int32 GetNeeded() const;
	/** 1 the moment a goal was reached, falling to 0. */
	float GetCheer() const { return Cheer; }

private:
	void Bind(ALarchCharacter* NewMine, ALarchCharacter* NewDummy);
	void OnMyAct(ELarchAct Act);
	void OnDummyHit(ELarchImpact Impact);
	void Count(int32 ForStep);
	void Next();

	int32 Step = 0;
	int32 Done = 0;
	float Cheer = 0.f;
	float Hold = 0.f;
	double Walked = 0.0;
	FVector LastPlace = FVector::ZeroVector;
	TWeakObjectPtr<ALarchCharacter> Mine;
	TWeakObjectPtr<ALarchCharacter> Dummy;
};
