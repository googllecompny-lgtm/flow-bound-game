#include "Bot/SpikeBotRules.h"
#include "Kismet/GameplayStatics.h"

namespace SpikeBotRules
{
	FString GetOption(const FString& Options, const TCHAR* Key)
	{
		// The engine's reader wants every option to start with "?" (UGameplayStatics::GrabOption).
		return UGameplayStatics::ParseOption(Options.Replace(TEXT("&"), TEXT("?")), Key).TrimStartAndEnd();
	}

	bool ParseOpponent(const FString& Text, ESpikeOpponent& OutOpponent)
	{
		for (const ESpikeOpponent Choice : { ESpikeOpponent::None, ESpikeOpponent::Dummy, ESpikeOpponent::Bot })
		{
			if (Text.Equals(OpponentToText(Choice), ESearchCase::IgnoreCase))
			{
				OutOpponent = Choice;
				return true;
			}
		}
		return false;
	}

	bool ParseLevel(const FString& Text, ESpikeBotLevel& OutLevel)
	{
		for (const ESpikeBotLevel Choice : { ESpikeBotLevel::Easy, ESpikeBotLevel::Normal, ESpikeBotLevel::Hard })
		{
			if (Text.Equals(LevelToText(Choice), ESearchCase::IgnoreCase))
			{
				OutLevel = Choice;
				return true;
			}
		}
		return false;
	}

	const TCHAR* OpponentToText(ESpikeOpponent Opponent)
	{
		switch (Opponent)
		{
		case ESpikeOpponent::None: return TEXT("None");
		case ESpikeOpponent::Bot: return TEXT("Bot");
		default: return TEXT("Dummy");
		}
	}

	const TCHAR* LevelToText(ESpikeBotLevel Level)
	{
		switch (Level)
		{
		case ESpikeBotLevel::Easy: return TEXT("Easy");
		case ESpikeBotLevel::Hard: return TEXT("Hard");
		default: return TEXT("Normal");
		}
	}

	ESpikeBotMove ChooseMove(float Distance, float PreferredDistance, float Slack, ESpikeBotMove Previous)
	{
		// A bot that is correcting its distance goes on until it is half way into the good band. A bot
		// that is not, starts only when it is right outside the band.
		const float FarEdge = PreferredDistance + (Previous == ESpikeBotMove::Approach ? Slack * 0.5f : Slack);
		const float NearEdge = PreferredDistance - (Previous == ESpikeBotMove::BackOff ? Slack * 0.5f : Slack);
		if (Distance > FarEdge)
		{
			return ESpikeBotMove::Approach;
		}
		if (Distance < NearEdge)
		{
			return ESpikeBotMove::BackOff;
		}
		return ESpikeBotMove::Strafe;
	}

	FVector SolveAimPoint(const FVector& Muzzle, const FVector& Target, const FVector& TargetVelocity, float Speed, float Gravity, float& OutSeconds)
	{
		OutSeconds = 0.f;
		if (Speed <= 1.f)
		{
			return Target;
		}

		// How far ahead to aim depends on the flight time, and the flight time depends on how far
		// ahead the aim is. Guess, correct, repeat. Each round shrinks the mistake by about the
		// target's speed divided by the shot's speed (here about 0.2), so a few rounds are plenty.
		FVector AimPoint = Target;
		for (int32 Round = 0; Round < 8; ++Round)
		{
			OutSeconds = FMath::Min(static_cast<float>(FVector::Dist(Muzzle, AimPoint)) / Speed, 10.f);
			AimPoint = Target + TargetVelocity * OutSeconds + FVector(0.0, 0.0, 0.5 * Gravity * OutSeconds * OutSeconds);
		}
		return AimPoint;
	}

	FRotator TurnTowards(const FRotator& Current, const FRotator& Wanted, float DegreesPerSecond, float DeltaSeconds)
	{
		// Goes the short way round, and never past the goal.
		return FMath::RInterpConstantTo(Current, Wanted, DeltaSeconds, DegreesPerSecond).GetNormalized();
	}
}
