#include "Bot/LarchBotRules.h"
#include "Kismet/GameplayStatics.h"

namespace LarchBotRules
{
	FString GetOption(const FString& Options, const TCHAR* Key)
	{
		// The engine's reader wants every option to start with "?" (UGameplayStatics::GrabOption).
		return UGameplayStatics::ParseOption(Options.Replace(TEXT("&"), TEXT("?")), Key).TrimStartAndEnd();
	}

	bool ParseOpponent(const FString& Text, ELarchOpponent& OutOpponent)
	{
		for (const ELarchOpponent Choice : { ELarchOpponent::None, ELarchOpponent::Dummy, ELarchOpponent::Bot })
		{
			if (Text.Equals(OpponentToText(Choice), ESearchCase::IgnoreCase))
			{
				OutOpponent = Choice;
				return true;
			}
		}
		return false;
	}

	bool ParseLevel(const FString& Text, ELarchBotLevel& OutLevel)
	{
		for (const ELarchBotLevel Choice : { ELarchBotLevel::Easy, ELarchBotLevel::Normal, ELarchBotLevel::Hard })
		{
			if (Text.Equals(LevelToText(Choice), ESearchCase::IgnoreCase))
			{
				OutLevel = Choice;
				return true;
			}
		}
		return false;
	}

	bool ParseElement(const FString& Text, ELarchElement& OutElement)
	{
		if (Text.Equals(TEXT("Burr"), ESearchCase::IgnoreCase))
		{
			OutElement = ELarchElement::Burr;
			return true;
		}
		if (Text.Equals(TEXT("Coal"), ESearchCase::IgnoreCase))
		{
			OutElement = ELarchElement::Coal;
			return true;
		}
		return false;
	}

	const TCHAR* OpponentToText(ELarchOpponent Opponent)
	{
		switch (Opponent)
		{
		case ELarchOpponent::None: return TEXT("None");
		case ELarchOpponent::Bot: return TEXT("Bot");
		default: return TEXT("Dummy");
		}
	}

	const TCHAR* LevelToText(ELarchBotLevel Level)
	{
		switch (Level)
		{
		case ELarchBotLevel::Easy: return TEXT("Easy");
		case ELarchBotLevel::Hard: return TEXT("Hard");
		default: return TEXT("Normal");
		}
	}

	ELarchBotMove ChooseMove(float Distance, float PreferredDistance, float Slack, ELarchBotMove Previous)
	{
		// A bot that is correcting its distance goes on until it is half way into the good band. A bot
		// that is not, starts only when it is right outside the band.
		const float FarEdge = PreferredDistance + (Previous == ELarchBotMove::Approach ? Slack * 0.5f : Slack);
		const float NearEdge = PreferredDistance - (Previous == ELarchBotMove::BackOff ? Slack * 0.5f : Slack);
		if (Distance > FarEdge)
		{
			return ELarchBotMove::Approach;
		}
		if (Distance < NearEdge)
		{
			return ELarchBotMove::BackOff;
		}
		return ELarchBotMove::Strafe;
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
