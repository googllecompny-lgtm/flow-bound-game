#include "Game/SpikeHUD.h"
#include "Abilities/SpikeAttributeSet.h"
#include "AbilitySystemComponent.h"
#include "Character/SpikeCharacter.h"
#include "Engine/Canvas.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerState.h"

void ASpikeHUD::DrawHUD()
{
	Super::DrawHUD();

	if (!Canvas)
	{
		return;
	}

	const float CentreX = Canvas->ClipX * 0.5f;
	const float CentreY = Canvas->ClipY * 0.5f;

	// Crosshair: four short lines around the screen centre.
	const float Gap = 5.f;
	const float Length = 9.f;
	const FLinearColor CrosshairColour = FLinearColor::White;
	DrawLine(CentreX - Gap - Length, CentreY, CentreX - Gap, CentreY, CrosshairColour, 2.f);
	DrawLine(CentreX + Gap, CentreY, CentreX + Gap + Length, CentreY, CrosshairColour, 2.f);
	DrawLine(CentreX, CentreY - Gap - Length, CentreX, CentreY - Gap, CrosshairColour, 2.f);
	DrawLine(CentreX, CentreY + Gap, CentreX, CentreY + Gap + Length, CrosshairColour, 2.f);

	const ASpikeCharacter* MyCharacter = Cast<ASpikeCharacter>(GetOwningPawn());

	// Own health, energy and ping, bottom left.
	if (MyCharacter)
	{
		if (const UAbilitySystemComponent* ASC = MyCharacter->GetAbilitySystemComponent())
		{
			const float Health = ASC->GetNumericAttribute(USpikeAttributeSet::GetHealthAttribute());
			const float MaxHealth = ASC->GetNumericAttribute(USpikeAttributeSet::GetMaxHealthAttribute());
			const float Energy = ASC->GetNumericAttribute(USpikeAttributeSet::GetEnergyAttribute());
			const float MaxEnergy = ASC->GetNumericAttribute(USpikeAttributeSet::GetMaxEnergyAttribute());

			const float Left = 40.f;
			const float Bottom = Canvas->ClipY - 40.f;
			DrawText(FString::Printf(TEXT("Health  %.0f / %.0f"), Health, MaxHealth), FLinearColor::White, Left, Bottom - 78.f, nullptr, 1.5f);
			DrawText(FString::Printf(TEXT("Energy  %.0f / %.0f"), Energy, MaxEnergy), FLinearColor::White, Left, Bottom - 52.f, nullptr, 1.5f);
		}
	}

	if (const APlayerController* Player = GetOwningPlayerController())
	{
		if (const APlayerState* State = Player->PlayerState)
		{
			DrawText(FString::Printf(TEXT("Ping  %.0f ms"), State->GetPingInMilliseconds()), FLinearColor::White, 40.f, Canvas->ClipY - 66.f, nullptr, 1.5f);
		}
	}

	// Health number above every other character.
	for (TActorIterator<ASpikeCharacter> It(GetWorld()); It; ++It)
	{
		const ASpikeCharacter* Other = *It;
		if (Other == MyCharacter)
		{
			continue;
		}

		const UAbilitySystemComponent* ASC = Other->GetAbilitySystemComponent();
		if (!ASC)
		{
			continue;
		}

		const FVector ScreenPosition = Project(Other->GetActorLocation() + FVector(0.f, 0.f, 125.f));
		if (ScreenPosition.Z > 0.f)
		{
			const float Health = ASC->GetNumericAttribute(USpikeAttributeSet::GetHealthAttribute());
			DrawText(FString::Printf(TEXT("%.0f"), Health), FLinearColor::White, ScreenPosition.X - 12.f, ScreenPosition.Y, nullptr, 1.5f);
		}
	}
}
