#pragma once

#include "CoreMinimal.h"
#include "Widgets/SLeafWidget.h"

class ALarchPlayerController;

/**
 * What is on the screen during a duel. Drawn in one go from the state of the game: no pictures, no
 * assets, sharp at any resolution. The layout is made for 1080 lines and scales from there.
 */
class SLarchHud : public SLeafWidget
{
public:
	SLATE_BEGIN_ARGS(SLarchHud) {}
		SLATE_ARGUMENT(TWeakObjectPtr<ALarchPlayerController>, Owner)
	SLATE_END_ARGS()

	void Construct(const FArguments& InArgs);
	virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& Geometry, const FSlateRect& CullingRect, FSlateWindowElementList& Elements, int32 Layer, const FWidgetStyle& Style, bool bParentEnabled) const override;
	virtual FVector2D ComputeDesiredSize(float LayoutScale) const override { return FVector2D(1920.0, 1080.0); }
	virtual void Tick(const FGeometry& Geometry, const double CurrentTime, const float DeltaTime) override;

private:
	TWeakObjectPtr<ALarchPlayerController> Owner;
	/** The health bar's pale part, which follows the real one a little later. */
	float TrailingHealth[2] = { 1.f, 1.f };
	float LastHealth[2] = { 1.f, 1.f };
	float HurtFlash = 0.f;
	/** What the clock shows. It stands still when the round is over. */
	int32 Clock = 99;
};
