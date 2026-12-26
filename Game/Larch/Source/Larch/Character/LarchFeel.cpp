#include "Character/LarchFeel.h"
#include "Abilities/LarchAbilitySystemComponent.h"
#include "Abilities/LarchAttributeSet.h"
#include "Character/LarchCharacter.h"
#include "Combat/LarchMoveData.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Larch.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

#define LOCTEXT_NAMESPACE "LarchFeel"

const TArray<FLarchFeel::FKnob>& FLarchFeel::Knobs()
{
	static const TArray<FKnob> All = {
		{ TEXT("RunSpeed"), LOCTEXT("Run", "Running speed"), &FLarchFeel::RunSpeed, 400.f, 1000.f, 20.f, 0.01f, 1, TEXT(" m/s") },
		{ TEXT("StartTime"), LOCTEXT("Start", "Time to full speed"), &FLarchFeel::StartTime, 0.05f, 0.6f, 0.01f, 1.f, 2, TEXT(" s") },
		{ TEXT("StopTime"), LOCTEXT("Stop", "Time to stop"), &FLarchFeel::StopTime, 0.05f, 0.6f, 0.01f, 1.f, 2, TEXT(" s") },
		{ TEXT("JumpHeight"), LOCTEXT("Height", "Jump height"), &FLarchFeel::JumpHeight, 80.f, 320.f, 5.f, 0.01f, 2, TEXT(" m") },
		{ TEXT("JumpRise"), LOCTEXT("Rise", "Time to the top"), &FLarchFeel::JumpRise, 0.2f, 0.9f, 0.02f, 1.f, 2, TEXT(" s") },
		{ TEXT("AirControl"), LOCTEXT("Air", "Steering in the air"), &FLarchFeel::AirControl, 0.f, 1.f, 0.05f, 100.f, 0, TEXT(" %") },
		{ TEXT("DashDistance"), LOCTEXT("Dash", "Dash length"), &FLarchFeel::DashDistance, 250.f, 900.f, 20.f, 0.01f, 1, TEXT(" m") },
		{ TEXT("DashTime"), LOCTEXT("DashFor", "Dash time"), &FLarchFeel::DashTime, 0.1f, 0.5f, 0.01f, 1.f, 2, TEXT(" s") },
		{ TEXT("HitPause"), LOCTEXT("Pause", "Weight of a hit"), &FLarchFeel::HitPause, 0.f, 3.f, 0.1f, 100.f, 0, TEXT(" %") },
		{ TEXT("CameraDistance"), LOCTEXT("Camera", "Camera distance"), &FLarchFeel::CameraDistance, 200.f, 520.f, 10.f, 0.01f, 1, TEXT(" m") } };
	return All;
}

FString FLarchFeel::FilePath()
{
	return FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Data"), TEXT("LarchFeel.csv"));
}

FLarchFeel& FLarchFeel::Get()
{
	static FLarchFeel Feel = []() { FLarchFeel New; New.Load(); return New; }();
	return Feel;
}

void FLarchFeel::Load()
{
	*this = FLarchFeel();
	TArray<FString> Lines;
	if (!FFileHelper::LoadFileToStringArray(Lines, *FilePath()))
	{
		UE_LOG(LogLarch, Log, TEXT("Feel: no %s, using the built-in numbers."), *FilePath());
		return;
	}
	for (const FString& Line : Lines)
	{
		FString Key, Value;
		if (!Line.Split(TEXT(","), &Key, &Value))
		{
			continue;
		}
		for (const FKnob& Knob : Knobs())
		{
			if (Key.TrimStartAndEnd() == Knob.Key && Value.TrimStartAndEnd().IsNumeric())
			{
				this->*(Knob.Value) = FMath::Clamp(FCString::Atof(*Value.TrimStartAndEnd()), Knob.Least, Knob.Most);
			}
		}
	}
}

bool FLarchFeel::Save() const
{
	FString Text = TEXT("Name,Value\n");
	for (const FKnob& Knob : Knobs())
	{
		Text += FString::Printf(TEXT("%s,%s\n"), Knob.Key, *FString::SanitizeFloat(FMath::RoundToDouble(this->*(Knob.Value) * 1000.0) / 1000.0, 0));
	}
	const bool bDone = FFileHelper::SaveStringToFile(Text, *FilePath(), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
	UE_LOG(LogLarch, Log, TEXT("Feel: %s %s."), bDone ? TEXT("saved to") : TEXT("could not write"), *FilePath());
	return bDone;
}

void FLarchFeel::ApplyTo(ALarchCharacter& Fighter) const
{
	UCharacterMovementComponent* Move = Fighter.GetCharacterMovement();
	Move->MaxWalkSpeed = RunSpeed;
	Move->MaxAcceleration = RunSpeed / FMath::Max(StartTime, 0.02f);
	Move->BrakingDecelerationWalking = RunSpeed / FMath::Max(StopTime, 0.02f);
	Move->bUseSeparateBrakingFriction = true;
	Move->BrakingFriction = 0.f; // stopping is the deceleration alone, so that the time above is true
	Move->GravityScale = GetGravityScale();
	Move->JumpZVelocity = GetJumpSpeed();
	Move->AirControl = AirControl;
	if (ULarchAbilitySystemComponent* ASC = Fighter.HasAuthority() ? Fighter.GetLarchAbilitySystemComponent() : nullptr)
	{
		ASC->SetNumericAttributeBase(ULarchAttributeSet::GetMoveSpeedAttribute(), RunSpeed);
	}
	ULarchMoveLibrary::SetDash(&Fighter, DashDistance, DashTime);
}

void FLarchFeel::ApplyToAll(const UWorld* World) const
{
	for (TActorIterator<ALarchCharacter> It(World); It; ++It)
	{
		ApplyTo(**It);
	}
}

#undef LOCTEXT_NAMESPACE
