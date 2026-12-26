#include "UI/SLarchMenu.h"
#include "Character/LarchFeel.h"
#include "Framework/Application/SlateApplication.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Match/LarchPlayerController.h"
#include "Settings/LarchUserSettings.h"
#include "Styling/CoreStyle.h"
#include "Styling/SlateTypes.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SDPIScaler.h"
#include "Widgets/Layout/SSpacer.h"
#include "Widgets/Layout/SWidgetSwitcher.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"
#include "World/LarchAssets.h"

#define LOCTEXT_NAMESPACE "LarchMenu"

namespace
{
	const FLinearColor Paper(0.93f, 0.88f, 0.78f, 1.f);
	const FLinearColor Quiet(0.93f, 0.88f, 0.78f, 0.62f);

	FSlateFontInfo Font(const ANSICHAR* Weight, int32 Size, int32 Spacing = 30)
	{
		FSlateFontInfo Info = FCoreStyle::GetDefaultFontStyle(Weight, Size);
		Info.LetterSpacing = Spacing;
		return Info;
	}

	const FButtonStyle& ButtonStyle(bool bMain)
	{
		auto Make = [](const FLinearColor& Normal, const FLinearColor& Over)
		{
			FButtonStyle Style;
			auto Brush = [](const FLinearColor& Colour)
			{
				FSlateBrush New = *FCoreStyle::Get().GetBrush("WhiteBrush");
				New.TintColor = Colour;
				return New;
			};
			Style.SetNormal(Brush(Normal)).SetHovered(Brush(Over)).SetPressed(Brush(Over * 0.8f)).SetNormalPadding(FMargin(0.f)).SetPressedPadding(FMargin(0.f, 1.f, 0.f, 0.f));
			return Style;
		};
		static const FButtonStyle Main = Make(LarchSides::Colour(0), LarchSides::Colour(0) * 1.5f);
		static const FButtonStyle Plain = Make(FLinearColor(0.02f, 0.018f, 0.02f, 0.55f), FLinearColor(0.14f, 0.12f, 0.10f, 0.9f));
		return bMain ? Main : Plain;
	}

	FText ElementName(ELarchElement Element)
	{
		return Element == ELarchElement::Burr ? LOCTEXT("Burr", "Burr: grows while it lies") : LOCTEXT("Coal", "Coal: hottest when it lands");
	}

	ELarchElement Other(ELarchElement Element)
	{
		return Element == ELarchElement::Burr ? ELarchElement::Coal : ELarchElement::Burr;
	}

	FText OnOff(bool bOn) { return bOn ? LOCTEXT("On", "On") : LOCTEXT("Off", "Off"); }
}

void SLarchMenu::Construct(const FArguments& InArgs)
{
	Owner = InArgs._Owner;

	ChildSlot
	[
		// The menu is laid out for 1080 lines and drawn larger on larger screens.
		SNew(SDPIScaler)
		.DPIScale_Lambda([this]() { return FMath::Max(static_cast<float>(GetCachedGeometry().GetLocalSize().Y) / 1080.f, 0.4f); })
		[
			SAssignNew(Pages, SWidgetSwitcher)
			+ SWidgetSwitcher::Slot() [ MakeMain() ]
			+ SWidgetSwitcher::Slot() [ MakeDuel() ]
			+ SWidgetSwitcher::Slot() [ MakeJoin() ]
			+ SWidgetSwitcher::Slot() [ MakeSettings() ]
			+ SWidgetSwitcher::Slot() [ MakeHowTo() ]
			+ SWidgetSwitcher::Slot() [ MakePause() ]
			+ SWidgetSwitcher::Slot() [ MakeResult() ]
			+ SWidgetSwitcher::Slot() [ MakeFeel() ]
		]
	];
}

// ------------------------------------------------------------------------------------------------
// Building blocks
// ------------------------------------------------------------------------------------------------

TSharedRef<SWidget> SLarchMenu::MakePage(const FText& Title, const FText& Line, TFunctionRef<void(SVerticalBox&)> Fill)
{
	const TSharedRef<SVerticalBox> Rows = SNew(SVerticalBox);
	Fill(*Rows);
	return SNew(SOverlay)
		+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Fill)
		[
			SNew(SBox).WidthOverride(760.f)
			[
				SNew(SBorder)
				.BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
				.BorderBackgroundColor(FLinearColor(0.012f, 0.011f, 0.014f, 0.72f))
				.Padding(FMargin(90.f, 110.f, 60.f, 60.f))
				[
					SNew(SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight()
					[
						SNew(STextBlock).Text(Title).Font(Font("Bold", 54, 140)).ColorAndOpacity(Paper)
					]
					+ SVerticalBox::Slot().AutoHeight().Padding(4.f, 2.f, 0.f, 46.f)
					[
						SNew(STextBlock).Text(Line).Font(Font("Regular", 16)).ColorAndOpacity(Quiet).AutoWrapText(true)
					]
					+ SVerticalBox::Slot().FillHeight(1.f) [ Rows ]
				]
			]
		];
}

void SLarchMenu::AddButton(SVerticalBox& Box, const FText& Words, FAction Action, bool bMain) const
{
	Box.AddSlot().AutoHeight().Padding(0.f, 5.f)
	[
		SNew(SBox).WidthOverride(520.f).HeightOverride(bMain ? 66.f : 54.f).HAlign(HAlign_Left)
		[
			SNew(SBox).WidthOverride(520.f)
			[
				SNew(SButton).ButtonStyle(&ButtonStyle(bMain)).HAlign(HAlign_Left).VAlign(VAlign_Center).ContentPadding(FMargin(24.f, 0.f))
				.OnClicked_Lambda([Action]() { Action(); return FReply::Handled(); })
				[
					SNew(STextBlock).Text(Words).Font(Font("Bold", bMain ? 22 : 17, 60)).ColorAndOpacity(Paper)
				]
			]
		]
	];
}

void SLarchMenu::AddChoice(SVerticalBox& Box, const FText& Name, TFunction<FText()> Value, TFunction<void(int32)> Step) const
{
	auto Arrow = [&](const FText& Sign, int32 Direction)
	{
		return SNew(SBox).WidthOverride(42.f).HeightOverride(42.f)
			[
				SNew(SButton).ButtonStyle(&ButtonStyle(false)).HAlign(HAlign_Center).VAlign(VAlign_Center)
				.OnClicked_Lambda([Step, Direction]() { Step(Direction); return FReply::Handled(); })
				[
					SNew(STextBlock).Text(Sign).Font(Font("Bold", 16, 0)).ColorAndOpacity(Paper)
				]
			];
	};
	Box.AddSlot().AutoHeight().Padding(0.f, 4.f)
	[
		SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
		[
			SNew(SBox).WidthOverride(215.f) [ SNew(STextBlock).Text(Name).Font(Font("Regular", 16)).ColorAndOpacity(Quiet) ]
		]
		+ SHorizontalBox::Slot().AutoWidth() [ Arrow(FText::FromString(TEXT("<")), -1) ]
		+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
		[
			SNew(SBox).WidthOverride(300.f).HAlign(HAlign_Center) [ SNew(STextBlock).Text_Lambda([Value]() { return Value(); }).Font(Font("Bold", 15)).ColorAndOpacity(Paper) ]
		]
		+ SHorizontalBox::Slot().AutoWidth() [ Arrow(FText::FromString(TEXT(">")), 1) ]
	];
}

// ------------------------------------------------------------------------------------------------
// Pages
// ------------------------------------------------------------------------------------------------

TSharedRef<SWidget> SLarchMenu::MakeMain()
{
	return MakePage(LOCTEXT("Title", "LARCH"), LOCTEXT("TitleLine", "Three pieces each. What you throw, you cannot hide behind.  (Working title)"), [this](SVerticalBox& Box)
	{
		AddButton(Box, LOCTEXT("Duel", "Duel"), [this]() { Go(PageDuel); }, true);
		AddButton(Box, LOCTEXT("Learn", "Learn the moves"), [this]() { StartDuel(true, false, true); });
		AddButton(Box, LOCTEXT("Train", "Free training"), [this]() { StartDuel(true, false); });
		AddButton(Box, LOCTEXT("Join", "Join over the network"), [this]() { Go(PageJoin); });
		AddButton(Box, LOCTEXT("HowTo", "How to play"), [this]() { Go(PageHowTo); });
		AddButton(Box, LOCTEXT("Settings", "Settings"), [this]() { Go(PageSettings); });
		AddButton(Box, LOCTEXT("Quit", "Quit"), [this]() { if (Owner.IsValid()) { Owner->QuitGame(); } });
	});
}

TSharedRef<SWidget> SLarchMenu::MakeDuel()
{
	return MakePage(LOCTEXT("DuelTitle", "DUEL"), LOCTEXT("DuelLine", "Best of five rounds."), [this](SVerticalBox& Box)
	{
		AddChoice(Box, LOCTEXT("Mine", "Your pieces"), [this]() { return ElementName(MyElement); }, [this](int32)
		{
			MyElement = Other(MyElement);
			if (Owner.IsValid()) { Owner->ShowElement(0, MyElement); }
		});
		AddChoice(Box, LOCTEXT("Theirs", "Their pieces"), [this]() { return ElementName(OtherElement); }, [this](int32)
		{
			OtherElement = Other(OtherElement);
			if (Owner.IsValid()) { Owner->ShowElement(1, OtherElement); }
		});
		AddChoice(Box, LOCTEXT("Skill", "Opponent"), [this]()
		{
			static const FText Names[] = { LOCTEXT("Easy", "Bot, easy"), LOCTEXT("Normal", "Bot, normal"), LOCTEXT("Hard", "Bot, hard") };
			return Names[Level];
		}, [this](int32 Step) { Level = (Level + Step + 3) % 3; });
		Box.AddSlot().AutoHeight() [ SNew(SSpacer).Size(FVector2D(1.0, 34.0)) ];
		AddButton(Box, LOCTEXT("Start", "Start"), [this]() { StartDuel(false, false); }, true);
		AddButton(Box, LOCTEXT("Host", "Wait for a player on the network"), [this]() { StartDuel(false, true); });
		AddButton(Box, LOCTEXT("Back", "Back"), [this]() { Back(); });
	});
}

TSharedRef<SWidget> SLarchMenu::MakeJoin()
{
	return MakePage(LOCTEXT("JoinTitle", "JOIN"), LOCTEXT("JoinLine", "The address of the PC that is waiting for a player."), [this](SVerticalBox& Box)
	{
		Box.AddSlot().AutoHeight().Padding(0.f, 0.f, 0.f, 24.f)
		[
			SNew(SBox).WidthOverride(520.f).HeightOverride(56.f).HAlign(HAlign_Left)
			[
				SNew(SBox).WidthOverride(520.f)
				[
					SNew(SEditableTextBox).Text_Lambda([this]() { return FText::FromString(Address); }).Font(Font("Bold", 20)).Padding(FMargin(16.f, 12.f))
					.OnTextChanged_Lambda([this](const FText& Words) { Address = Words.ToString(); })
				]
			]
		];
		AddButton(Box, LOCTEXT("JoinNow", "Join"), [this]() { if (Owner.IsValid()) { Owner->JoinMatch(Address); } }, true);
		AddButton(Box, LOCTEXT("Back", "Back"), [this]() { Back(); });
	});
}

TSharedRef<SWidget> SLarchMenu::MakeSettings()
{
	return MakePage(LOCTEXT("SettingsTitle", "SETTINGS"), LOCTEXT("SettingsLine", "Changes are applied and saved at once."), [this](SVerticalBox& Box)
	{
		auto Settings = []() { return ULarchUserSettings::Get(); };
		auto Save = []()
		{
			if (ULarchUserSettings* Mine = ULarchUserSettings::Get())
			{
				Mine->ApplySettings(false);
			}
		};

		AddChoice(Box, LOCTEXT("Preset", "Graphics"), [Settings]()
		{
			static const FText Names[] = { LOCTEXT("Low", "Low"), LOCTEXT("Medium", "Medium"), LOCTEXT("High", "High"), LOCTEXT("Ultra", "Ultra (4K)"), LOCTEXT("Cinematic", "Cinematic") };
			return Settings() ? Names[FMath::Clamp(static_cast<int32>(Settings()->GetPreset()), 0, 4)] : FText::GetEmpty();
		}, [Settings, Save](int32 Step)
		{
			if (Settings())
			{
				Settings()->ApplyPreset(static_cast<ELarchPreset>(FMath::Clamp(static_cast<int32>(Settings()->GetPreset()) + Step, 0, 4)));
				Save();
			}
		});
		AddChoice(Box, LOCTEXT("Resolution", "Resolution"), [Settings]()
		{
			const FIntPoint Now = Settings() ? Settings()->GetScreenResolution() : FIntPoint::ZeroValue;
			return FText::FromString(FString::Printf(TEXT("%d x %d"), Now.X, Now.Y));
		}, [Settings, Save](int32 Step)
		{
			TArray<FIntPoint> Sizes;
			UKismetSystemLibrary::GetSupportedFullscreenResolutions(Sizes);
			if (Settings() && Sizes.Num() > 0)
			{
				const int32 Now = Sizes.IndexOfByKey(Settings()->GetScreenResolution());
				Settings()->SetScreenResolution(Sizes[FMath::Clamp((Now == INDEX_NONE ? Sizes.Num() - 1 : Now) + Step, 0, Sizes.Num() - 1)]);
				Save();
			}
		});
		AddChoice(Box, LOCTEXT("Window", "Window"), [Settings]()
		{
			const EWindowMode::Type Mode = Settings() ? Settings()->GetFullscreenMode() : EWindowMode::Windowed;
			return Mode == EWindowMode::Fullscreen ? LOCTEXT("Full", "Full screen") : Mode == EWindowMode::WindowedFullscreen ? LOCTEXT("Borderless", "Borderless") : LOCTEXT("Windowed", "In a window");
		}, [Settings, Save](int32 Step)
		{
			if (Settings())
			{
				Settings()->SetFullscreenMode(EWindowMode::ConvertIntToWindowMode((static_cast<int32>(Settings()->GetFullscreenMode()) + Step + 3) % 3));
				Save();
			}
		});
		AddChoice(Box, LOCTEXT("VSync", "Wait for the screen"), [Settings]() { return OnOff(Settings() && Settings()->IsVSyncEnabled()); }, [Settings, Save](int32)
		{
			if (Settings()) { Settings()->SetVSyncEnabled(!Settings()->IsVSyncEnabled()); Save(); }
		});

		struct FSlide { FText Name; float ULarchUserSettings::* Value; float Least; float Most; float Step; bool bPercent; };
		const FSlide Slides[] = {
			{ LOCTEXT("Look", "Look speed"), &ULarchUserSettings::LookSpeed, 0.2f, 3.f, 0.1f, true },
			{ LOCTEXT("Fov", "Field of view"), &ULarchUserSettings::FieldOfView, 70.f, 100.f, 2.f, false },
			{ LOCTEXT("Shake", "Camera shake"), &ULarchUserSettings::CameraShake, 0.f, 1.f, 0.25f, true },
			{ LOCTEXT("Flash", "Hit flashes"), &ULarchUserSettings::HitFlash, 0.f, 1.f, 0.25f, true },
			{ LOCTEXT("Volume", "Volume"), &ULarchUserSettings::MasterVolume, 0.f, 1.f, 0.1f, true },
			{ LOCTEXT("Music", "Music"), &ULarchUserSettings::MusicVolume, 0.f, 1.f, 0.1f, true } };
		for (const FSlide& Slide : Slides)
		{
			AddChoice(Box, Slide.Name, [Settings, Slide]()
			{
				const float Now = Settings() ? Settings()->*(Slide.Value) : 0.f;
				return Slide.bPercent ? FText::AsPercent(Now) : FText::AsNumber(FMath::RoundToInt32(Now));
			}, [Settings, Save, Slide](int32 Step)
			{
				if (Settings())
				{
					float& Now = Settings()->*(Slide.Value);
					Now = FMath::Clamp(Now + Step * Slide.Step, Slide.Least, Slide.Most);
					Save();
				}
			});
		}
		AddChoice(Box, LOCTEXT("Invert", "Invert up and down"), [Settings]() { return OnOff(Settings() && Settings()->bInvertLook); }, [Settings, Save](int32)
		{
			if (Settings()) { Settings()->bInvertLook = !Settings()->bInvertLook; Save(); }
		});
		Box.AddSlot().AutoHeight() [ SNew(SSpacer).Size(FVector2D(1.0, 22.0)) ];
		AddButton(Box, LOCTEXT("Back", "Back"), [this]() { Back(); });
	});
}

TSharedRef<SWidget> SLarchMenu::MakeHowTo()
{
	return MakePage(LOCTEXT("HowTitle", "HOW TO PLAY"), LOCTEXT("HowLine", "You own three pieces for the whole match. In your hand they are your guard. On the ground they are your attack."), [this](SVerticalBox& Box)
	{
		const TPair<FText, FText> Rows[] = {
			{ LOCTEXT("K1", "Left mouse"), LOCTEXT("V1", "Flick: a fast shot from a piece in hand. With empty hands, a push") },
			{ LOCTEXT("K2", "Right mouse"), LOCTEXT("V2", "Throw a piece. It stays where it lands") },
			{ LOCTEXT("K3", "Q"), LOCTEXT("V3", "Call it back through whoever stands on the line. Hold: all of them") },
			{ LOCTEXT("K4", "E"), LOCTEXT("V4", "Go to a piece and pick it up") },
			{ LOCTEXT("K5", "Ctrl or F"), LOCTEXT("V5", "Guard, as long as a piece is in your hand") },
			{ LOCTEXT("K6", "R"), LOCTEXT("V6", "Use what lies there: one piece strikes a point, two a line, three a triangle") },
			{ LOCTEXT("K7", "Shift"), LOCTEXT("V7", "Dash. Nothing hits you meanwhile") },
			{ LOCTEXT("K8", "Space"), LOCTEXT("V8", "Jump, and again in the air") },
			{ LOCTEXT("K9", "V"), LOCTEXT("V9", "Look over the other shoulder") },
			{ LOCTEXT("K10", "H"), LOCTEXT("V10", "Show or hide the list of keys during a duel") } };
		for (const TPair<FText, FText>& Row : Rows)
		{
			Box.AddSlot().AutoHeight().Padding(0.f, 7.f)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().AutoWidth() [ SNew(SBox).WidthOverride(150.f) [ SNew(STextBlock).Text(Row.Key).Font(Font("Bold", 15)).ColorAndOpacity(LarchSides::Glow(0)) ] ]
				+ SHorizontalBox::Slot().FillWidth(1.f) [ SNew(STextBlock).Text(Row.Value).Font(Font("Regular", 15)).ColorAndOpacity(Paper).AutoWrapText(true) ]
			];
		}
		Box.AddSlot().AutoHeight().Padding(0.f, 16.f, 0.f, 18.f)
		[
			SNew(STextBlock).Text(LOCTEXT("Signs", "Dashed marks are coming. Solid marks hit now. Single marks are orange's, double marks are blue's.")).Font(Font("Regular", 15)).ColorAndOpacity(Quiet).AutoWrapText(true)
		];
		AddButton(Box, LOCTEXT("Back", "Back"), [this]() { Back(); });
	});
}

TSharedRef<SWidget> SLarchMenu::MakePause()
{
	return MakePage(LOCTEXT("PauseTitle", "PAUSE"), LOCTEXT("PauseLine", "Against the bot the duel waits for you. Against a player it goes on."), [this](SVerticalBox& Box)
	{
		AddButton(Box, LOCTEXT("Resume", "Go on"), [this]() { if (Owner.IsValid()) { Owner->CloseMenu(); } }, true);
		AddButton(Box, LOCTEXT("HowTo", "How to play"), [this]() { Go(PageHowTo); });
		AddButton(Box, LOCTEXT("Settings", "Settings"), [this]() { Go(PageSettings); });
		AddButton(Box, LOCTEXT("Feel", "Tune the feel"), [this]() { if (Owner.IsValid() && Owner->GetNetMode() == NM_Standalone) { Go(PageFeel); } });
		AddButton(Box, LOCTEXT("Leave", "Leave the duel"), [this]() { if (Owner.IsValid()) { Owner->LeaveToMenu(); } });
	});
}

TSharedRef<SWidget> SLarchMenu::MakeResult()
{
	return MakePage(LOCTEXT("ResultTitle", "AGAIN?"), LOCTEXT("ResultLine", "Against a player, both have to want it."), [this](SVerticalBox& Box)
	{
		AddButton(Box, LOCTEXT("Rematch", "Rematch"), [this]() { if (Owner.IsValid()) { Owner->AskForRematch(); } }, true);
		AddButton(Box, LOCTEXT("Settings", "Settings"), [this]() { Go(PageSettings); });
		AddButton(Box, LOCTEXT("ToMenu", "Main menu"), [this]() { if (Owner.IsValid()) { Owner->LeaveToMenu(); } });
	});
}

TSharedRef<SWidget> SLarchMenu::MakeFeel()
{
	return MakePage(LOCTEXT("FeelTitle", "THE FEEL"), LOCTEXT("FeelLine", "Change a number, press T, try it, press T again. Nothing is kept until you save."), [this](SVerticalBox& Box)
	{
		for (const FLarchFeel::FKnob& Knob : FLarchFeel::Knobs())
		{
			AddChoice(Box, Knob.Name, [Knob]()
			{
				FNumberFormattingOptions Digits;
				Digits.SetMinimumFractionalDigits(Knob.Digits).SetMaximumFractionalDigits(Knob.Digits);
				return FText::FromString(FText::AsNumber(FLarchFeel::Get().*(Knob.Value) * Knob.Scale, &Digits).ToString() + Knob.Unit);
			}, [this, Knob](int32 Step)
			{
				float& Value = FLarchFeel::Get().*(Knob.Value);
				Value = FMath::Clamp(FMath::GridSnap(Value + Step * Knob.Step, Knob.Step), Knob.Least, Knob.Most);
				FeelNote = FText::GetEmpty();
				if (Owner.IsValid()) { FLarchFeel::Get().ApplyToAll(Owner->GetWorld()); }
			});
		}
		Box.AddSlot().AutoHeight().Padding(0.f, 8.f, 0.f, 8.f) [ SNew(STextBlock).Text_Lambda([this]() { return FeelNote; }).Font(Font("Regular", 15)).ColorAndOpacity(LarchSides::Glow(0)) ];
		AddButton(Box, LOCTEXT("FeelTry", "Try it  (T)"), [this]() { if (Owner.IsValid()) { Owner->CloseMenu(); } }, true);
		AddButton(Box, LOCTEXT("FeelSave", "Save for the whole game"), [this]()
		{
			FeelNote = FLarchFeel::Get().Save() ? LOCTEXT("FeelSaved", "Saved. Every duel uses these numbers now.") : LOCTEXT("FeelNotSaved", "The file could not be written.");
		});
		AddButton(Box, LOCTEXT("FeelBack", "Back to what was saved"), [this]()
		{
			FLarchFeel::Get().Load();
			FeelNote = LOCTEXT("FeelLoaded", "These are the saved numbers.");
			if (Owner.IsValid()) { FLarchFeel::Get().ApplyToAll(Owner->GetWorld()); }
		});
	});
}

// ------------------------------------------------------------------------------------------------
// Moving about
// ------------------------------------------------------------------------------------------------

void SLarchMenu::Open(int32 Page)
{
	Trail.Reset();
	PressedKey = FKey();
	Pages->SetActiveWidgetIndex(Page);
}

void SLarchMenu::Go(int32 Page)
{
	Trail.Add(Pages->GetActiveWidgetIndex());
	Pages->SetActiveWidgetIndex(Page);
}

void SLarchMenu::Back()
{
	if (Trail.Num() > 0)
	{
		Pages->SetActiveWidgetIndex(Trail.Pop());
	}
	else if ((Pages->GetActiveWidgetIndex() == PagePause || Pages->GetActiveWidgetIndex() == PageFeel) && Owner.IsValid())
	{
		Owner->CloseMenu();
	}
}

// These keys act when they are let go, and only if they went down here. Acting on the press would let the same,
// still held key open the menu again in the game, and a key held a moment too long would leaf through the pages.
FReply SLarchMenu::OnKeyDown(const FGeometry& Geometry, const FKeyEvent& Key)
{
	const FKey Which = Key.GetKey();
	const bool bFeel = Which == EKeys::T && Pages->GetActiveWidgetIndex() == PageFeel;
	if (bFeel || Which == EKeys::Escape || Which == EKeys::Gamepad_FaceButton_Right || Which == EKeys::Gamepad_Special_Right)
	{
		if (!Key.IsRepeat())
		{
			PressedKey = Which;
		}
		return FReply::Handled();
	}
	return SCompoundWidget::OnKeyDown(Geometry, Key);
}

FReply SLarchMenu::OnKeyUp(const FGeometry& Geometry, const FKeyEvent& Key)
{
	if (!PressedKey.IsValid() || Key.GetKey() != PressedKey)
	{
		return SCompoundWidget::OnKeyUp(Geometry, Key);
	}
	const FKey Which = PressedKey;
	PressedKey = FKey();
	if ((Which == EKeys::T || Which == EKeys::Gamepad_Special_Right) && Owner.IsValid())
	{
		Owner->CloseMenu(); // does nothing in the main menu
	}
	else
	{
		Back();
	}
	return FReply::Handled();
}

void SLarchMenu::StartDuel(bool bTraining, bool bOpenToNetwork, bool bLesson)
{
	if (!Owner.IsValid())
	{
		return;
	}
	static const TCHAR* Levels[] = { TEXT("Easy"), TEXT("Normal"), TEXT("Hard") };
	auto Name = [](ELarchElement Element) { return Element == ELarchElement::Burr ? TEXT("Burr") : TEXT("Coal"); };
	FString Options = FString::Printf(TEXT("?Element=%s?OpponentElement=%s?BotLevel=%s"), Name(MyElement), Name(OtherElement), Levels[Level]);
	Options += bTraining ? TEXT("?Training=1?Opponent=Dummy") : bOpenToNetwork ? TEXT("?listen?Opponent=None") : TEXT("?Opponent=Bot");
	Options += bLesson ? TEXT("?Lesson=1") : TEXT("");
	Owner->StartMatch(Options);
}

#undef LOCTEXT_NAMESPACE
