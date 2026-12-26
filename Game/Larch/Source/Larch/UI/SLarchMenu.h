#pragma once

#include "CoreMinimal.h"
#include "LarchTypes.h"
#include "Widgets/SCompoundWidget.h"

class ALarchPlayerController;
class SVerticalBox;
class SWidgetSwitcher;

/** All menus: the main menu, setting up a duel, settings, how to play, pause, and the result. */
class SLarchMenu : public SCompoundWidget
{
public:
	enum EPage : int32
	{
		PageMain,
		PageDuel,
		PageJoin,
		PageSettings,
		PageHowTo,
		PagePause,
		PageResult,
		PageFeel
	};

	SLATE_BEGIN_ARGS(SLarchMenu) {}
		SLATE_ARGUMENT(TWeakObjectPtr<ALarchPlayerController>, Owner)
	SLATE_END_ARGS()

	void Construct(const FArguments& InArgs);
	/** Shows a page. The page it came from is where "Back" leads. */
	void Open(int32 Page);

	virtual bool SupportsKeyboardFocus() const override { return true; }
	virtual FReply OnKeyDown(const FGeometry& Geometry, const FKeyEvent& Key) override;
	virtual FReply OnKeyUp(const FGeometry& Geometry, const FKeyEvent& Key) override;

private:
	using FAction = TFunction<void()>;

	TSharedRef<SWidget> MakeMain();
	TSharedRef<SWidget> MakeDuel();
	TSharedRef<SWidget> MakeJoin();
	TSharedRef<SWidget> MakeSettings();
	TSharedRef<SWidget> MakeHowTo();
	TSharedRef<SWidget> MakePause();
	TSharedRef<SWidget> MakeResult();
	/** The numbers of moving, changed while playing. Only in a match on one's own PC. */
	TSharedRef<SWidget> MakeFeel();

	TSharedRef<SWidget> MakePage(const FText& Title, const FText& Line, TFunctionRef<void(SVerticalBox&)> Fill);
	void AddButton(SVerticalBox& Box, const FText& Words, FAction Action, bool bMain = false) const;
	/** A row with a name and a value that steps through choices with two arrows. */
	void AddChoice(SVerticalBox& Box, const FText& Name, TFunction<FText()> Value, TFunction<void(int32)> Step) const;

	void Go(int32 Page);
	void Back();
	void StartDuel(bool bTraining, bool bOpenToNetwork, bool bLesson = false);

	TWeakObjectPtr<ALarchPlayerController> Owner;
	TSharedPtr<SWidgetSwitcher> Pages;
	TArray<int32> Trail;

	ELarchElement MyElement = ELarchElement::Burr;
	ELarchElement OtherElement = ELarchElement::Coal;
	int32 Level = 1;
	FText FeelNote;
	/** The key that went down while the menu was open. It acts when it comes up. */
	FKey PressedKey;
	FString Address = TEXT("127.0.0.1");
};
