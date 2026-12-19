using System;
using System.Collections.Generic;
using Godot;
using NetStorm.Core;

namespace NetStorm.Godot;

/// <summary>
/// Gothic-bronze Main Menu, Mission Briefing Scroll, Pause Menu, Options &amp; Controls,
/// and Nimbian War College Interactive Tutorial overlay controller.
/// </summary>
public partial class GameMenuController : CanvasLayer
{
    // Gothic-bronze palette matching CampaignUiController
    private static readonly Color SlateBg = new(0.055f, 0.082f, 0.133f, 0.90f);
    private static readonly Color ModalSlateBg = new(0.055f, 0.082f, 0.133f, 0.95f);
    private static readonly Color InnerCardBg = new(0.082f, 0.122f, 0.192f, 0.92f);
    private static readonly Color InnerCardActiveBg = new(0.118f, 0.173f, 0.271f, 0.96f);
    private static readonly Color ButtonNormalBg = new(0.094f, 0.137f, 0.216f, 0.95f);
    private static readonly Color ButtonHoverBg = new(0.145f, 0.208f, 0.314f, 0.98f);
    private static readonly Color ButtonPressedBg = new(0.055f, 0.086f, 0.145f, 1.0f);
    private static readonly Color ButtonDisabledBg = new(0.063f, 0.086f, 0.129f, 0.60f);

    private static readonly Color AntiqueBronze = Color.FromHtml("#B88D4A");
    private static readonly Color BrightBronze = Color.FromHtml("#E5B45B");
    private static readonly Color MutedBronze = new(0.722f, 0.553f, 0.290f, 0.45f);
    private static readonly Color WarmIvory = Color.FromHtml("#F5EFE0");
    private static readonly Color SoftSilver = Color.FromHtml("#B6C4D8");
    private static readonly Color DimSlateText = Color.FromHtml("#6E7D95");
    private static readonly Color StormCyan = Color.FromHtml("#5CE1E6");
    private static readonly Color GoldAccent = Color.FromHtml("#F5C451");
    private static readonly Color EmeraldGlow = Color.FromHtml("#5BE39C");

    private static readonly (string Key, string Action)[] ControlsReference =
    [
        ("F4", "Center on Temple"),
        ("WASD / Arrows", "Pan Camera"),
        ("RMB / MMB Drag", "Pan Camera"),
        ("Wheel", "Zoom Camera"),
        ("B", "Bridge Mode"),
        ("1–3", "Select Bridge Hand"),
        ("R / RMB", "Rotate Bridge"),
        ("E", "Repair Bridge (10 SP)"),
        ("T", "Build Turret Mode"),
        ("P", "High Priest Mode"),
        ("G", "Spawn Golem"),
        ("M", "Campaign Archives"),
        ("K", "Skirmish Showcase"),
        ("Esc", "Pause Menu"),
    ];

    public event Action? StartEarlyMissionsRequested;
    public event Action? ContinueCampaignRequested;
    public event Action? OpenCampaignArchivesRequested;
    public event Action? StartSkirmishRequested;
    public event Action<SkirmishConfig>? CustomSkirmishLaunchRequested;
    public event Action? ResumeGameRequested;
    public event Action? RestartMissionRequested;
    public event Action? ReturnToMainMenuRequested;
    public event Action? QuitGameRequested;
    public event Action? BriefingDismissed;
    public event Action? SkipTutorialRequested;
    public event Action<GameAudioSettings>? SettingsChanged;
    public event Action<string>? UiSoundRequested;

    public bool IsMainMenuOpen => _mainMenuBackdrop?.Visible ?? false;
    public bool IsPauseMenuOpen => _pauseBackdrop?.Visible ?? false;
    public bool IsOptionsOpen => _optionsBackdrop?.Visible ?? false;
    public bool IsBriefingOpen => _briefingBackdrop?.Visible ?? false;
    public bool IsSkirmishSetupOpen => _skirmishBackdrop?.Visible ?? false;
    public bool IsBlockingGameplayInput => IsMainMenuOpen || IsPauseMenuOpen || IsOptionsOpen || IsBriefingOpen || IsSkirmishSetupOpen;

    private bool _initialized;
    private GameAudioSettings _currentSettings = new();
    private CampaignMission? _lastMission;
    private bool _lastMissionHasTutorial;
    private bool _suppressOptionsEvents;

    private Control? _rootControl;

    // Shared styles
    private StyleBoxFlat? _modalPanelStyle;
    private StyleBoxFlat? _btnNormalStyle;
    private StyleBoxFlat? _btnHoverStyle;
    private StyleBoxFlat? _btnPressedStyle;
    private StyleBoxFlat? _btnDisabledStyle;
    private StyleBoxFlat? _btnPrimaryStyle;
    private StyleBoxFlat? _btnPrimaryHoverStyle;

    // 1. Main Menu controls
    private ColorRect? _mainMenuBackdrop;
    private Label? _earlyMissionsSubtitleLabel;
    private Label? _continueCampaignSubtitleLabel;

    // 2. Mission Briefing controls
    private ColorRect? _briefingBackdrop;
    private Label? _briefingActLabel;
    private PanelContainer? _briefingTutorialBadge;
    private Label? _briefingTitleLabel;
    private Label? _briefingLoreLabel;
    private PanelContainer? _briefingRivalBox;
    private Label? _briefingRivalHeaderLabel;
    private Label? _briefingRivalTauntLabel;
    private Label? _briefingObjectiveLabel;
    private HFlowContainer? _briefingArsenalFlow;

    // 2b. Custom Skirmish Setup controls
    private ColorRect? _skirmishBackdrop;
    private OptionButton? _skirmishFuryOption;
    private OptionButton? _skirmishDifficultyOption;
    private OptionButton? _skirmishIslandsOption;
    private SpinBox? _skirmishSeedSpinBox;

    // 3. Pause Menu controls
    private ColorRect? _pauseBackdrop;
    private Label? _pauseSubtitleLabel;

    // 4. Options & Controls controls
    private ColorRect? _optionsBackdrop;
    private HSlider? _masterSlider;
    private Label? _masterValueLabel;
    private HSlider? _musicSlider;
    private Label? _musicValueLabel;
    private HSlider? _sfxSlider;
    private Label? _sfxValueLabel;
    private CheckBox? _muteCheckBox;
    private CheckBox? _fullscreenCheckBox;
    private CheckBox? _highVfxCheckBox;

    // 5. Tutorial Panel controls
    private PanelContainer? _tutorialPanel;
    private Label? _tutorialHeaderLabel;
    private HBoxContainer? _tutorialPipsContainer;
    private readonly List<PanelContainer> _tutorialPips = [];
    private Label? _tutorialTitleLabel;
    private Label? _tutorialInstructionLabel;
    private PanelContainer? _tutorialHotkeyBadge;
    private Label? _tutorialHotkeyLabel;

    public GameMenuController()
    {
        Layer = 20;
    }

    public void Initialize(GameAudioSettings initialSettings)
    {
        ArgumentNullException.ThrowIfNull(initialSettings);
        if (_initialized)
        {
            return;
        }

        _initialized = true;
        _currentSettings = initialSettings;
        Layer = 20;
        Name = "GameMenuLayer";

        CreateSharedStyles();
        BuildUiTree();
        ApplySettingsToOptionsUi(_currentSettings);
    }

    public void ShowMainMenu(CampaignMission nextMission, int completedCount, int totalMissions, bool trainingDone)
    {
        ArgumentNullException.ThrowIfNull(nextMission);
        EnsureInitialized();

        _lastMission = nextMission;

        if (_earlyMissionsSubtitleLabel is not null)
        {
            _earlyMissionsSubtitleLabel.Text = trainingDone
                ? "Nimbian War College · [COMPLETED]"
                : "Nimbian War College · Interactive Training";
            _earlyMissionsSubtitleLabel.AddThemeColorOverride("font_color", trainingDone ? EmeraldGlow : StormCyan);
        }

        if (_continueCampaignSubtitleLabel is not null)
        {
            _continueCampaignSubtitleLabel.Text =
                $"{nextMission.Code}: {nextMission.Title} ({completedCount}/{totalMissions} complete)";
        }

        if (_mainMenuBackdrop is not null)
        {
            _mainMenuBackdrop.Visible = true;
        }
    }

    public void HideMainMenu()
    {
        if (_mainMenuBackdrop is not null)
        {
            _mainMenuBackdrop.Visible = false;
        }
    }

    public void ShowMissionBriefing(CampaignMission mission, bool hasTutorial)
    {
        ArgumentNullException.ThrowIfNull(mission);
        EnsureInitialized();

        _lastMission = mission;
        _lastMissionHasTutorial = hasTutorial;

        if (_briefingActLabel is not null)
        {
            _briefingActLabel.Text = FormatBriefingActHeader(mission.Act).ToUpperInvariant();
        }

        if (_briefingTutorialBadge is not null)
        {
            _briefingTutorialBadge.Visible = hasTutorial;
        }

        if (_briefingTitleLabel is not null)
        {
            _briefingTitleLabel.Text = $"[{mission.Code}] {mission.Title}";
        }

        if (_briefingLoreLabel is not null)
        {
            _briefingLoreLabel.Text = mission.Briefing;
        }

        if (_briefingRivalBox is not null && _briefingRivalHeaderLabel is not null && _briefingRivalTauntLabel is not null)
        {
            RivalDialogue dialogue = CampaignCatalog.GetRivalDialogue(mission.Id);
            bool hasDialogue = !string.IsNullOrWhiteSpace(dialogue.PriestName) || !string.IsNullOrWhiteSpace(dialogue.Taunt);
            _briefingRivalBox.Visible = hasDialogue;
            if (hasDialogue)
            {
                _briefingRivalHeaderLabel.Text = string.IsNullOrWhiteSpace(dialogue.Title)
                    ? $"RIVAL HIGH PRIEST · {dialogue.PriestName}"
                    : $"RIVAL HIGH PRIEST · {dialogue.PriestName} — {dialogue.Title}";
                _briefingRivalTauntLabel.Text = $"\"{dialogue.Taunt}\"";
            }
        }

        if (_briefingObjectiveLabel is not null)
        {
            _briefingObjectiveLabel.Text = mission.ObjectiveSummary;
        }

        if (_briefingArsenalFlow is not null)
        {
            RebuildArsenalChips(_briefingArsenalFlow, mission.PlayerUnlockedTurrets);
        }

        if (_briefingBackdrop is not null)
        {
            _briefingBackdrop.Visible = true;
        }
    }

    public void HideMissionBriefing()
    {
        if (_briefingBackdrop is not null)
        {
            _briefingBackdrop.Visible = false;
        }
    }

    public void ShowSkirmishSetup()
    {
        EnsureInitialized();
        HideMainMenu();

        if (_skirmishBackdrop is not null)
        {
            _skirmishBackdrop.Visible = true;
        }
    }

    public void HideSkirmishSetup()
    {
        if (_skirmishBackdrop is not null)
        {
            _skirmishBackdrop.Visible = false;
        }
    }

    public void ShowPauseMenu(CampaignMission mission)
    {
        ArgumentNullException.ThrowIfNull(mission);
        EnsureInitialized();

        _lastMission = mission;

        if (_pauseSubtitleLabel is not null)
        {
            _pauseSubtitleLabel.Text = $"{mission.Code}: {mission.Title}";
        }

        if (_pauseBackdrop is not null)
        {
            _pauseBackdrop.Visible = true;
        }
    }

    public void HidePauseMenu()
    {
        if (_pauseBackdrop is not null)
        {
            _pauseBackdrop.Visible = false;
        }
    }

    public void ShowOptions(GameAudioSettings current)
    {
        ArgumentNullException.ThrowIfNull(current);
        _currentSettings = current;

        if (!_initialized)
        {
            Initialize(current);
        }

        ApplySettingsToOptionsUi(current);

        if (_optionsBackdrop is not null)
        {
            _optionsBackdrop.Visible = true;
        }
    }

    public void HideOptions()
    {
        if (_optionsBackdrop is not null)
        {
            _optionsBackdrop.Visible = false;
        }
    }

    public void UpdateTutorial(TutorialTracker? tracker)
    {
        EnsureInitialized();

        if (_tutorialPanel is null)
        {
            return;
        }

        if (tracker is null || !tracker.IsActive)
        {
            _tutorialPanel.Visible = false;
            return;
        }

        var step = tracker.CurrentStep;
        if (step is null)
        {
            _tutorialPanel.Visible = false;
            return;
        }

        _tutorialPanel.Visible = true;

        int totalCount = Math.Max(1, tracker.TotalCount);
        int currentNumber = Math.Clamp(tracker.CompletedCount + 1, 1, totalCount);

        if (_tutorialHeaderLabel is not null)
        {
            _tutorialHeaderLabel.Text = $"NIMBIAN WAR COLLEGE · STEP {currentNumber} / {totalCount}";
        }

        if (_tutorialPipsContainer is not null)
        {
            UpdateTutorialPips(_tutorialPipsContainer, totalCount, tracker.CompletedCount);
        }

        if (_tutorialTitleLabel is not null)
        {
            _tutorialTitleLabel.Text = step.Title;
        }

        if (_tutorialInstructionLabel is not null)
        {
            _tutorialInstructionLabel.Text = step.Instruction;
        }

        if (_tutorialHotkeyBadge is not null && _tutorialHotkeyLabel is not null)
        {
            bool hasHint = !string.IsNullOrWhiteSpace(step.HintKey);
            _tutorialHotkeyBadge.Visible = hasHint;
            if (hasHint)
            {
                _tutorialHotkeyLabel.Text = $"[{step.HintKey}]";
            }
        }
    }

    private void EnsureInitialized()
    {
        if (!_initialized)
        {
            Initialize(_currentSettings);
        }
    }

    private void CreateSharedStyles()
    {
        _modalPanelStyle = CreatePanelStyle(ModalSlateBg, AntiqueBronze, 2, 10, 24, 20);

        _btnNormalStyle = CreatePanelStyle(ButtonNormalBg, AntiqueBronze, 1, 6, 14, 6);
        _btnHoverStyle = CreatePanelStyle(ButtonHoverBg, BrightBronze, 2, 6, 14, 6);
        _btnPressedStyle = CreatePanelStyle(ButtonPressedBg, StormCyan, 2, 6, 14, 6);
        _btnDisabledStyle = CreatePanelStyle(ButtonDisabledBg, MutedBronze, 1, 6, 14, 6);

        _btnPrimaryStyle = CreatePanelStyle(new Color(0.11f, 0.17f, 0.27f, 0.96f), BrightBronze, 2, 6, 16, 8);
        _btnPrimaryHoverStyle = CreatePanelStyle(new Color(0.16f, 0.24f, 0.36f, 0.98f), GoldAccent, 2, 6, 16, 8);
    }

    private void BuildUiTree()
    {
        _rootControl = new Control
        {
            Name = "GameMenuRoot",
            MouseFilter = Control.MouseFilterEnum.Ignore,
        };
        _rootControl.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        AddChild(_rootControl);

        // Order matters: tutorial HUD at bottom, then Main Menu, Skirmish Setup, Pause, Briefing, and Options topmost.
        BuildTutorialPanel(_rootControl);
        BuildMainMenu(_rootControl);
        BuildSkirmishSetupModal(_rootControl);
        BuildPauseMenu(_rootControl);
        BuildMissionBriefingModal(_rootControl);
        BuildOptionsModal(_rootControl);
    }

    private void BuildMainMenu(Control parent)
    {
        _mainMenuBackdrop = new ColorRect
        {
            Name = "MainMenuBackdrop",
            Visible = false,
            Color = new Color(0.02f, 0.04f, 0.08f, 0.34f),
            MouseFilter = Control.MouseFilterEnum.Stop,
        };
        _mainMenuBackdrop.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        parent.AddChild(_mainMenuBackdrop);

        CenterContainer center = new() { MouseFilter = Control.MouseFilterEnum.Ignore };
        center.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        _mainMenuBackdrop.AddChild(center);

        PanelContainer card = new()
        {
            Name = "MainMenuMonolith",
            CustomMinimumSize = new Vector2(540f, 0f),
            MouseFilter = Control.MouseFilterEnum.Stop,
        };
        card.AddThemeStyleboxOverride("panel", CreatePanelStyle(SlateBg, AntiqueBronze, 2, 12, 30, 24));
        center.AddChild(card);

        VBoxContainer vbox = new() { Alignment = BoxContainer.AlignmentMode.Center };
        vbox.AddThemeConstantOverride("separation", 12);
        card.AddChild(vbox);

        // Gilded crest header
        VBoxContainer headerBox = new() { Alignment = BoxContainer.AlignmentMode.Center };
        headerBox.AddThemeConstantOverride("separation", 2);
        vbox.AddChild(headerBox);

        PanelContainer crestPill = CreateBadgePill("NIMBUS HIGH SANCTUM", BrightBronze);
        crestPill.SizeFlagsHorizontal = Control.SizeFlags.ShrinkCenter;
        headerBox.AddChild(crestPill);

        Label titleLabel = new()
        {
            Text = "NETSTORM",
            HorizontalAlignment = HorizontalAlignment.Center,
        };
        titleLabel.AddThemeFontSizeOverride("font_size", 46);
        titleLabel.AddThemeColorOverride("font_color", BrightBronze);
        headerBox.AddChild(titleLabel);

        Label subBrandLabel = new()
        {
            Text = "I S L A N D S   A T   W A R",
            HorizontalAlignment = HorizontalAlignment.Center,
        };
        subBrandLabel.AddThemeFontSizeOverride("font_size", 18);
        subBrandLabel.AddThemeColorOverride("font_color", StormCyan);
        headerBox.AddChild(subBrandLabel);

        Label editionLabel = new()
        {
            Text = "High Priest of Nimbus — Remastered Edition",
            HorizontalAlignment = HorizontalAlignment.Center,
        };
        editionLabel.AddThemeFontSizeOverride("font_size", 13);
        editionLabel.AddThemeColorOverride("font_color", SoftSilver);
        headerBox.AddChild(editionLabel);

        vbox.AddChild(CreateHorizontalDivider());

        // 6 styled menu buttons
        VBoxContainer buttonsBox = new();
        buttonsBox.AddThemeConstantOverride("separation", 8);
        vbox.AddChild(buttonsBox);

        (Button earlyBtn, Label earlySub) = CreateSubtitleMenuButton(
            "Play Early Missions",
            "Nimbian War College · Interactive Training",
            isPrimary: true);
        _earlyMissionsSubtitleLabel = earlySub;
        earlyBtn.Pressed += () => StartEarlyMissionsRequested?.Invoke();
        buttonsBox.AddChild(earlyBtn);

        (Button continueBtn, Label continueSub) = CreateSubtitleMenuButton(
            "Continue Campaign",
            "T1: Bridges & Storm Power (0/12 complete)",
            isPrimary: false);
        _continueCampaignSubtitleLabel = continueSub;
        continueBtn.Pressed += () => ContinueCampaignRequested?.Invoke();
        buttonsBox.AddChild(continueBtn);

        Button archivesBtn = CreateMenuButton("Campaign Archives", 480f, 40f, 14);
        archivesBtn.Pressed += () => OpenCampaignArchivesRequested?.Invoke();
        buttonsBox.AddChild(archivesBtn);

        Button skirmishBtn = CreateMenuButton("Skirmish & Sandbox", 480f, 40f, 14);
        skirmishBtn.Pressed += ShowSkirmishSetup;
        buttonsBox.AddChild(skirmishBtn);

        Button optionsBtn = CreateMenuButton("Options & Controls", 480f, 40f, 14);
        optionsBtn.Pressed += () => ShowOptions(_currentSettings);
        buttonsBox.AddChild(optionsBtn);

        Button quitBtn = CreateMenuButton("Quit to Desktop", 480f, 40f, 14);
        quitBtn.Pressed += () => QuitGameRequested?.Invoke();
        buttonsBox.AddChild(quitBtn);

        vbox.AddChild(CreateHorizontalDivider());

        Label footerLabel = new()
        {
            Text = "Godot 4.8 .NET · Vulkan Forward+ · Press F4 in battle to center on Temple",
            HorizontalAlignment = HorizontalAlignment.Center,
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
        };
        footerLabel.AddThemeFontSizeOverride("font_size", 11);
        footerLabel.AddThemeColorOverride("font_color", DimSlateText);
        vbox.AddChild(footerLabel);
    }

    private void BuildMissionBriefingModal(Control parent)
    {
        _briefingBackdrop = CreateModalBackdrop("BriefingBackdrop", 0.62f);
        parent.AddChild(_briefingBackdrop);

        CenterContainer center = new() { MouseFilter = Control.MouseFilterEnum.Ignore };
        center.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        _briefingBackdrop.AddChild(center);

        PanelContainer card = new()
        {
            Name = "BriefingScrollCard",
            CustomMinimumSize = new Vector2(620f, 0f),
            MouseFilter = Control.MouseFilterEnum.Stop,
        };
        card.AddThemeStyleboxOverride("panel", _modalPanelStyle);
        center.AddChild(card);

        VBoxContainer vbox = new();
        vbox.AddThemeConstantOverride("separation", 12);
        card.AddChild(vbox);

        // Act header + optional Interactive Guide Active cyan badge
        HBoxContainer topRow = new() { Alignment = BoxContainer.AlignmentMode.Center };
        topRow.AddThemeConstantOverride("separation", 10);
        vbox.AddChild(topRow);

        _briefingActLabel = new Label
        {
            Text = "TRAINING — NIMBIAN WAR COLLEGE",
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
        };
        _briefingActLabel.AddThemeFontSizeOverride("font_size", 12);
        _briefingActLabel.AddThemeColorOverride("font_color", BrightBronze);
        topRow.AddChild(_briefingActLabel);

        _briefingTutorialBadge = CreateBadgePill("Interactive Guide Active", StormCyan);
        _briefingTutorialBadge.Visible = false;
        topRow.AddChild(_briefingTutorialBadge);

        _briefingTitleLabel = new Label
        {
            Text = "[T1] Bridges & Storm Power",
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
        };
        _briefingTitleLabel.AddThemeFontSizeOverride("font_size", 22);
        _briefingTitleLabel.AddThemeColorOverride("font_color", WarmIvory);
        vbox.AddChild(_briefingTitleLabel);

        vbox.AddChild(CreateHorizontalDivider());

        _briefingLoreLabel = new Label
        {
            Text = string.Empty,
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
            CustomMinimumSize = new Vector2(570f, 0f),
        };
        _briefingLoreLabel.AddThemeFontSizeOverride("font_size", 13);
        _briefingLoreLabel.AddThemeColorOverride("font_color", SoftSilver);
        vbox.AddChild(_briefingLoreLabel);

        // Rival High Priest quote box
        _briefingRivalBox = new PanelContainer
        {
            Visible = false,
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
        };
        _briefingRivalBox.AddThemeStyleboxOverride(
            "panel",
            CreatePanelStyle(new Color(0.095f, 0.088f, 0.075f, 0.90f), AntiqueBronze, 1, 8, 14, 10));
        vbox.AddChild(_briefingRivalBox);

        VBoxContainer rivalVBox = new();
        rivalVBox.AddThemeConstantOverride("separation", 4);
        _briefingRivalBox.AddChild(rivalVBox);

        _briefingRivalHeaderLabel = new Label
        {
            Text = "RIVAL HIGH PRIEST",
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
        };
        _briefingRivalHeaderLabel.AddThemeFontSizeOverride("font_size", 11);
        _briefingRivalHeaderLabel.AddThemeColorOverride("font_color", BrightBronze);
        rivalVBox.AddChild(_briefingRivalHeaderLabel);

        _briefingRivalTauntLabel = new Label
        {
            Text = string.Empty,
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
            CustomMinimumSize = new Vector2(540f, 0f),
        };
        _briefingRivalTauntLabel.AddThemeFontSizeOverride("font_size", 13);
        _briefingRivalTauntLabel.AddThemeColorOverride("font_color", Color.FromHtml("#F5E2B8"));
        if (CreateItalicFont(_briefingRivalTauntLabel) is FontVariation rivalItalicFont)
        {
            _briefingRivalTauntLabel.AddThemeFontOverride("font", rivalItalicFont);
        }
        rivalVBox.AddChild(_briefingRivalTauntLabel);

        // Highlighted Primary Objective box
        PanelContainer objectiveBox = new() { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        objectiveBox.AddThemeStyleboxOverride(
            "panel",
            CreatePanelStyle(InnerCardActiveBg, BrightBronze, 1, 8, 14, 10));
        vbox.AddChild(objectiveBox);

        VBoxContainer objVBox = new();
        objVBox.AddThemeConstantOverride("separation", 4);
        objectiveBox.AddChild(objVBox);

        Label objHeader = new() { Text = "PRIMARY OBJECTIVE" };
        objHeader.AddThemeFontSizeOverride("font_size", 11);
        objHeader.AddThemeColorOverride("font_color", GoldAccent);
        objVBox.AddChild(objHeader);

        _briefingObjectiveLabel = new Label
        {
            Text = string.Empty,
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
        };
        _briefingObjectiveLabel.AddThemeFontSizeOverride("font_size", 14);
        _briefingObjectiveLabel.AddThemeColorOverride("font_color", WarmIvory);
        objVBox.AddChild(_briefingObjectiveLabel);

        // Unlocked Arsenal chips
        Label arsenalHeader = new() { Text = "UNLOCKED ARSENAL" };
        arsenalHeader.AddThemeFontSizeOverride("font_size", 11);
        arsenalHeader.AddThemeColorOverride("font_color", SoftSilver);
        vbox.AddChild(arsenalHeader);

        _briefingArsenalFlow = new HFlowContainer
        {
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
        };
        _briefingArsenalFlow.AddThemeConstantOverride("h_separation", 6);
        _briefingArsenalFlow.AddThemeConstantOverride("v_separation", 6);
        vbox.AddChild(_briefingArsenalFlow);

        vbox.AddChild(CreateHorizontalDivider());

        Button beginBtn = CreateMenuButton("Begin Battle [Space]", 240f, 42f, 15, isPrimary: true);
        beginBtn.SizeFlagsHorizontal = Control.SizeFlags.ShrinkCenter;
        beginBtn.Pressed += () =>
        {
            HideMissionBriefing();
            BriefingDismissed?.Invoke();
        };
        vbox.AddChild(beginBtn);
    }

    private void BuildSkirmishSetupModal(Control parent)
    {
        _skirmishBackdrop = CreateModalBackdrop("SkirmishSetupBackdrop", 0.56f);
        parent.AddChild(_skirmishBackdrop);

        CenterContainer center = new() { MouseFilter = Control.MouseFilterEnum.Ignore };
        center.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        _skirmishBackdrop.AddChild(center);

        PanelContainer card = new()
        {
            Name = "SkirmishSetupCard",
            CustomMinimumSize = new Vector2(520f, 0f),
            MouseFilter = Control.MouseFilterEnum.Stop,
        };
        card.AddThemeStyleboxOverride("panel", _modalPanelStyle);
        center.AddChild(card);

        VBoxContainer vbox = new();
        vbox.AddThemeConstantOverride("separation", 12);
        card.AddChild(vbox);

        Label title = new()
        {
            Text = "CUSTOM SKIRMISH & SANDBOX",
            HorizontalAlignment = HorizontalAlignment.Center,
        };
        title.AddThemeFontSizeOverride("font_size", 22);
        title.AddThemeColorOverride("font_color", BrightBronze);
        vbox.AddChild(title);

        Label subtitle = new()
        {
            Text = "Configure your Fury allegiance, rival priest cunning, and archipelago seed.",
            HorizontalAlignment = HorizontalAlignment.Center,
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
        };
        subtitle.AddThemeFontSizeOverride("font_size", 12);
        subtitle.AddThemeColorOverride("font_color", SoftSilver);
        vbox.AddChild(subtitle);

        vbox.AddChild(CreateHorizontalDivider());

        PanelContainer formBox = new() { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        formBox.AddThemeStyleboxOverride("panel", CreatePanelStyle(InnerCardBg, MutedBronze, 1, 8, 16, 12));
        vbox.AddChild(formBox);

        VBoxContainer formRows = new();
        formRows.AddThemeConstantOverride("separation", 10);
        formBox.AddChild(formRows);

        _skirmishFuryOption = BuildSkirmishOptionRow(formRows, "Fury Alignment",
        [
            ("Sun", (int)FuryAlignment.Sun),
            ("Wind", (int)FuryAlignment.Wind),
            ("Rain", (int)FuryAlignment.Rain),
            ("Thunder", (int)FuryAlignment.Thunder),
        ], defaultIndex: 0);

        _skirmishDifficultyOption = BuildSkirmishOptionRow(formRows, "AI Difficulty",
        [
            ("Novice", (int)AiDifficulty.Novice),
            ("High Priest", (int)AiDifficulty.HighPriest),
            ("Storm Lord", (int)AiDifficulty.StormLord),
        ], defaultIndex: 1);

        _skirmishIslandsOption = BuildSkirmishOptionRow(formRows, "Archipelago Islands",
        [
            ("3 Islands", 3),
            ("4 Islands", 4),
            ("5 Islands", 5),
            ("6 Islands", 6),
        ], defaultIndex: 1);

        HBoxContainer seedRow = new() { Alignment = BoxContainer.AlignmentMode.Center };
        seedRow.AddThemeConstantOverride("separation", 10);
        formRows.AddChild(seedRow);

        Label seedLabel = new()
        {
            Text = "Map Seed",
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
        };
        seedLabel.AddThemeFontSizeOverride("font_size", 13);
        seedLabel.AddThemeColorOverride("font_color", WarmIvory);
        seedRow.AddChild(seedLabel);

        _skirmishSeedSpinBox = new SpinBox
        {
            MinValue = 1,
            MaxValue = 999999,
            Step = 1,
            Rounded = true,
            Value = Random.Shared.Next(1, 1000000),
            CustomMinimumSize = new Vector2(126f, 34f),
        };
        if (_skirmishSeedSpinBox.GetLineEdit() is LineEdit seedEdit)
        {
            seedEdit.AddThemeFontSizeOverride("font_size", 13);
            seedEdit.AddThemeColorOverride("font_color", WarmIvory);
            seedEdit.AddThemeStyleboxOverride("normal", _btnNormalStyle);
            seedEdit.AddThemeStyleboxOverride("focus", _btnHoverStyle);
        }
        seedRow.AddChild(_skirmishSeedSpinBox);

        Button randomizeBtn = CreateMenuButton("Randomize", 96f, 34f, 12);
        randomizeBtn.Pressed += () =>
        {
            if (_skirmishSeedSpinBox is not null)
            {
                _skirmishSeedSpinBox.Value = Random.Shared.Next(1, 1000000);
            }
        };
        seedRow.AddChild(randomizeBtn);

        vbox.AddChild(CreateHorizontalDivider());

        Button launchBtn = CreateMenuButton("Launch Skirmish", 460f, 44f, 15, isPrimary: true);
        launchBtn.SizeFlagsHorizontal = Control.SizeFlags.ShrinkCenter;
        launchBtn.Pressed += () =>
        {
            FuryAlignment fury = (FuryAlignment)(_skirmishFuryOption?.GetSelectedId() ?? (int)FuryAlignment.Sun);
            AiDifficulty difficulty = (AiDifficulty)(_skirmishDifficultyOption?.GetSelectedId() ?? (int)AiDifficulty.HighPriest);
            int islandCount = _skirmishIslandsOption?.GetSelectedId() ?? 4;
            int seed = Mathf.Clamp(Mathf.RoundToInt((float)(_skirmishSeedSpinBox?.Value ?? 42719)), 1, 999999);

            HideSkirmishSetup();
            HideMainMenu();
            CustomSkirmishLaunchRequested?.Invoke(new SkirmishConfig(fury, difficulty, islandCount, seed));
        };
        vbox.AddChild(launchBtn);

        Button showcaseBtn = CreateMenuButton("Instant Battle Showcase", 460f, 38f, 13);
        showcaseBtn.SizeFlagsHorizontal = Control.SizeFlags.ShrinkCenter;
        showcaseBtn.Pressed += () =>
        {
            HideSkirmishSetup();
            HideMainMenu();
            StartSkirmishRequested?.Invoke();
        };
        vbox.AddChild(showcaseBtn);

        Button backBtn = CreateMenuButton("Back", 180f, 36f, 13);
        backBtn.SizeFlagsHorizontal = Control.SizeFlags.ShrinkCenter;
        backBtn.Pressed += () =>
        {
            HideSkirmishSetup();
            if (_mainMenuBackdrop is not null)
            {
                _mainMenuBackdrop.Visible = true;
            }
        };
        vbox.AddChild(backBtn);
    }

    private OptionButton BuildSkirmishOptionRow(
        VBoxContainer parent,
        string labelText,
        IReadOnlyList<(string Label, int Id)> options,
        int defaultIndex)
    {
        HBoxContainer row = new() { Alignment = BoxContainer.AlignmentMode.Center };
        row.AddThemeConstantOverride("separation", 10);
        parent.AddChild(row);

        Label label = new()
        {
            Text = labelText,
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
        };
        label.AddThemeFontSizeOverride("font_size", 13);
        label.AddThemeColorOverride("font_color", WarmIvory);
        row.AddChild(label);

        OptionButton optionBtn = new()
        {
            CustomMinimumSize = new Vector2(232f, 34f),
            FocusMode = Control.FocusModeEnum.None,
            MouseDefaultCursorShape = Control.CursorShape.PointingHand,
        };
        optionBtn.AddThemeFontSizeOverride("font_size", 13);
        ApplyButtonTheme(optionBtn, isPrimary: false);
        optionBtn.MouseEntered += () => UiSoundRequested?.Invoke("sfx_ui_hover");
        optionBtn.ItemSelected += _ => UiSoundRequested?.Invoke("sfx_ui_click");

        foreach ((string itemLabel, int itemId) in options)
        {
            optionBtn.AddItem(itemLabel, itemId);
        }

        if (options.Count > 0)
        {
            optionBtn.Selected = Math.Clamp(defaultIndex, 0, options.Count - 1);
        }

        row.AddChild(optionBtn);
        return optionBtn;
    }

    private static FontVariation? CreateItalicFont(Control control, float slant = -0.18f)
    {
        if (control.GetThemeDefaultFont() is not Font baseFont)
        {
            return null;
        }

        return new FontVariation
        {
            BaseFont = baseFont,
            VariationTransform = new Transform2D(new Vector2(1f, 0f), new Vector2(slant, 1f), Vector2.Zero),
        };
    }

    private void BuildPauseMenu(Control parent)
    {
        _pauseBackdrop = CreateModalBackdrop("PauseBackdrop", 0.62f);
        parent.AddChild(_pauseBackdrop);

        CenterContainer center = new() { MouseFilter = Control.MouseFilterEnum.Ignore };
        center.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        _pauseBackdrop.AddChild(center);

        PanelContainer card = new()
        {
            Name = "PauseCard",
            CustomMinimumSize = new Vector2(420f, 0f),
            MouseFilter = Control.MouseFilterEnum.Stop,
        };
        card.AddThemeStyleboxOverride("panel", _modalPanelStyle);
        center.AddChild(card);

        VBoxContainer vbox = new() { Alignment = BoxContainer.AlignmentMode.Center };
        vbox.AddThemeConstantOverride("separation", 10);
        card.AddChild(vbox);

        Label title = new()
        {
            Text = "GAME PAUSED",
            HorizontalAlignment = HorizontalAlignment.Center,
        };
        title.AddThemeFontSizeOverride("font_size", 24);
        title.AddThemeColorOverride("font_color", BrightBronze);
        vbox.AddChild(title);

        _pauseSubtitleLabel = new Label
        {
            Text = "T1: Bridges & Storm Power",
            HorizontalAlignment = HorizontalAlignment.Center,
            TextOverrunBehavior = TextServer.OverrunBehavior.TrimEllipsis,
            ClipText = true,
        };
        _pauseSubtitleLabel.AddThemeFontSizeOverride("font_size", 13);
        _pauseSubtitleLabel.AddThemeColorOverride("font_color", SoftSilver);
        vbox.AddChild(_pauseSubtitleLabel);

        vbox.AddChild(CreateHorizontalDivider());

        Button resumeBtn = CreateMenuButton("Resume Battle", 360f, 40f, 14, isPrimary: true);
        resumeBtn.Pressed += () =>
        {
            HidePauseMenu();
            ResumeGameRequested?.Invoke();
        };
        vbox.AddChild(resumeBtn);

        Button briefingBtn = CreateMenuButton("Mission Briefing", 360f, 38f, 13);
        briefingBtn.Pressed += () =>
        {
            if (_lastMission is not null)
            {
                HidePauseMenu();
                ShowMissionBriefing(_lastMission, _lastMissionHasTutorial);
            }
        };
        vbox.AddChild(briefingBtn);

        Button restartBtn = CreateMenuButton("Restart Mission", 360f, 38f, 13);
        restartBtn.Pressed += () =>
        {
            HidePauseMenu();
            RestartMissionRequested?.Invoke();
        };
        vbox.AddChild(restartBtn);

        Button archivesBtn = CreateMenuButton("Campaign Archives", 360f, 38f, 13);
        archivesBtn.Pressed += () => OpenCampaignArchivesRequested?.Invoke();
        vbox.AddChild(archivesBtn);

        Button optionsBtn = CreateMenuButton("Options & Controls", 360f, 38f, 13);
        optionsBtn.Pressed += () => ShowOptions(_currentSettings);
        vbox.AddChild(optionsBtn);

        Button mainMenuBtn = CreateMenuButton("Return to Main Menu", 360f, 38f, 13);
        mainMenuBtn.Pressed += () =>
        {
            HidePauseMenu();
            ReturnToMainMenuRequested?.Invoke();
        };
        vbox.AddChild(mainMenuBtn);

        Button quitBtn = CreateMenuButton("Quit Game", 360f, 38f, 13);
        quitBtn.Pressed += () => QuitGameRequested?.Invoke();
        vbox.AddChild(quitBtn);
    }

    private void BuildOptionsModal(Control parent)
    {
        _optionsBackdrop = CreateModalBackdrop("OptionsBackdrop", 0.68f);
        parent.AddChild(_optionsBackdrop);

        CenterContainer center = new() { MouseFilter = Control.MouseFilterEnum.Ignore };
        center.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        _optionsBackdrop.AddChild(center);

        PanelContainer card = new()
        {
            Name = "OptionsCard",
            CustomMinimumSize = new Vector2(660f, 0f),
            MouseFilter = Control.MouseFilterEnum.Stop,
        };
        card.AddThemeStyleboxOverride("panel", _modalPanelStyle);
        center.AddChild(card);

        VBoxContainer vbox = new();
        vbox.AddThemeConstantOverride("separation", 12);
        card.AddChild(vbox);

        Label title = new()
        {
            Text = "OPTIONS & CONTROLS",
            HorizontalAlignment = HorizontalAlignment.Center,
        };
        title.AddThemeFontSizeOverride("font_size", 22);
        title.AddThemeColorOverride("font_color", BrightBronze);
        vbox.AddChild(title);

        Label subtitle = new()
        {
            Text = "Audio mix, display mode, RTX atmosphere, and command hotkeys.",
            HorizontalAlignment = HorizontalAlignment.Center,
        };
        subtitle.AddThemeFontSizeOverride("font_size", 12);
        subtitle.AddThemeColorOverride("font_color", SoftSilver);
        vbox.AddChild(subtitle);

        vbox.AddChild(CreateHorizontalDivider());

        HBoxContainer columns = new();
        columns.AddThemeConstantOverride("separation", 20);
        vbox.AddChild(columns);

        // Left column: Sliders & Checkboxes
        VBoxContainer leftCol = new()
        {
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            SizeFlagsStretchRatio = 1.05f,
        };
        leftCol.AddThemeConstantOverride("separation", 10);
        columns.AddChild(leftCol);

        Label audioHeader = new() { Text = "AUDIO & DISPLAY" };
        audioHeader.AddThemeFontSizeOverride("font_size", 12);
        audioHeader.AddThemeColorOverride("font_color", GoldAccent);
        leftCol.AddChild(audioHeader);

        (_masterSlider, _masterValueLabel) = BuildSliderRow(leftCol, "Master Volume", OnOptionsSliderChanged);
        (_musicSlider, _musicValueLabel) = BuildSliderRow(leftCol, "Music Volume", OnOptionsSliderChanged);
        (_sfxSlider, _sfxValueLabel) = BuildSliderRow(leftCol, "SFX Volume", OnOptionsSliderChanged);

        leftCol.AddChild(CreateHorizontalDivider());

        _muteCheckBox = BuildStyledCheckBox("Mute All Audio");
        _muteCheckBox.Toggled += _ => EmitOptionsChange(playClick: true);
        leftCol.AddChild(_muteCheckBox);

        _fullscreenCheckBox = BuildStyledCheckBox("Fullscreen Display");
        _fullscreenCheckBox.Toggled += _ => EmitOptionsChange(playClick: true);
        leftCol.AddChild(_fullscreenCheckBox);

        _highVfxCheckBox = BuildStyledCheckBox("Ultra RTX Lighting (SDFGI / Volumetric Fog / SSAO)");
        _highVfxCheckBox.Toggled += _ => EmitOptionsChange(playClick: true);
        leftCol.AddChild(_highVfxCheckBox);

        // Vertical divider between columns
        ColorRect vDiv = new()
        {
            CustomMinimumSize = new Vector2(1.5f, 240f),
            SizeFlagsVertical = Control.SizeFlags.ExpandFill,
            Color = MutedBronze,
            MouseFilter = Control.MouseFilterEnum.Ignore,
        };
        columns.AddChild(vDiv);

        // Right column: Controls Reference
        VBoxContainer rightCol = new()
        {
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            SizeFlagsStretchRatio = 0.95f,
        };
        rightCol.AddThemeConstantOverride("separation", 8);
        columns.AddChild(rightCol);

        Label controlsHeader = new() { Text = "CONTROLS REFERENCE" };
        controlsHeader.AddThemeFontSizeOverride("font_size", 12);
        controlsHeader.AddThemeColorOverride("font_color", GoldAccent);
        rightCol.AddChild(controlsHeader);

        PanelContainer controlsBox = new()
        {
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            SizeFlagsVertical = Control.SizeFlags.ExpandFill,
        };
        controlsBox.AddThemeStyleboxOverride(
            "panel",
            CreatePanelStyle(InnerCardBg, MutedBronze, 1, 8, 12, 10));
        rightCol.AddChild(controlsBox);

        VBoxContainer controlsList = new();
        controlsList.AddThemeConstantOverride("separation", 4);
        controlsBox.AddChild(controlsList);

        foreach ((string key, string action) in ControlsReference)
        {
            HBoxContainer row = new();
            row.AddThemeConstantOverride("separation", 10);
            controlsList.AddChild(row);

            PanelContainer keyPill = new()
            {
                CustomMinimumSize = new Vector2(124f, 0f),
            };
            keyPill.AddThemeStyleboxOverride(
                "panel",
                CreatePanelStyle(new Color(0.05f, 0.08f, 0.14f, 0.92f), AntiqueBronze, 1, 4, 6, 2));
            row.AddChild(keyPill);

            Label keyLbl = new()
            {
                Text = key,
                HorizontalAlignment = HorizontalAlignment.Center,
            };
            keyLbl.AddThemeFontSizeOverride("font_size", 11);
            keyLbl.AddThemeColorOverride("font_color", GoldAccent);
            keyPill.AddChild(keyLbl);

            Label actionLbl = new()
            {
                Text = action,
                SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            };
            actionLbl.AddThemeFontSizeOverride("font_size", 12);
            actionLbl.AddThemeColorOverride("font_color", WarmIvory);
            row.AddChild(actionLbl);
        }

        vbox.AddChild(CreateHorizontalDivider());

        Button closeBtn = CreateMenuButton("Close", 180f, 38f, 14);
        closeBtn.SizeFlagsHorizontal = Control.SizeFlags.ShrinkCenter;
        closeBtn.Pressed += HideOptions;
        vbox.AddChild(closeBtn);
    }

    private void BuildTutorialPanel(Control parent)
    {
        _tutorialPanel = new PanelContainer
        {
            Name = "TutorialInstructorPanel",
            Visible = false,
            MouseFilter = Control.MouseFilterEnum.Stop,
            AnchorLeft = 0f,
            AnchorTop = 0f,
            AnchorRight = 0f,
            AnchorBottom = 0f,
            OffsetLeft = 14f,
            OffsetTop = 84f,
            OffsetRight = 404f,
            CustomMinimumSize = new Vector2(390f, 0f),
        };
        _tutorialPanel.AddThemeStyleboxOverride(
            "panel",
            CreatePanelStyle(SlateBg, AntiqueBronze, 2, 8, 14, 12));
        parent.AddChild(_tutorialPanel);

        VBoxContainer vbox = new();
        vbox.AddThemeConstantOverride("separation", 8);
        _tutorialPanel.AddChild(vbox);

        // Header + Skip Guide button
        HBoxContainer headerRow = new() { Alignment = BoxContainer.AlignmentMode.Center };
        headerRow.AddThemeConstantOverride("separation", 8);
        vbox.AddChild(headerRow);

        _tutorialHeaderLabel = new Label
        {
            Text = "NIMBIAN WAR COLLEGE · STEP 1 / 5",
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            TextOverrunBehavior = TextServer.OverrunBehavior.TrimEllipsis,
            ClipText = true,
        };
        _tutorialHeaderLabel.AddThemeFontSizeOverride("font_size", 11);
        _tutorialHeaderLabel.AddThemeColorOverride("font_color", GoldAccent);
        headerRow.AddChild(_tutorialHeaderLabel);

        Button skipBtn = CreateMenuButton("Skip Guide", 86f, 24f, 11);
        skipBtn.Pressed += () => SkipTutorialRequested?.Invoke();
        headerRow.AddChild(skipBtn);

        // Progress pip pills
        _tutorialPipsContainer = new HBoxContainer();
        _tutorialPipsContainer.AddThemeConstantOverride("separation", 4);
        vbox.AddChild(_tutorialPipsContainer);

        _tutorialTitleLabel = new Label
        {
            Text = string.Empty,
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
        };
        _tutorialTitleLabel.AddThemeFontSizeOverride("font_size", 15);
        _tutorialTitleLabel.AddThemeColorOverride("font_color", WarmIvory);
        vbox.AddChild(_tutorialTitleLabel);

        _tutorialInstructionLabel = new Label
        {
            Text = string.Empty,
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
            CustomMinimumSize = new Vector2(360f, 0f),
        };
        _tutorialInstructionLabel.AddThemeFontSizeOverride("font_size", 12);
        _tutorialInstructionLabel.AddThemeColorOverride("font_color", SoftSilver);
        vbox.AddChild(_tutorialInstructionLabel);

        // Hotkey badge row
        _tutorialHotkeyBadge = new PanelContainer
        {
            SizeFlagsHorizontal = Control.SizeFlags.ShrinkBegin,
        };
        _tutorialHotkeyBadge.AddThemeStyleboxOverride(
            "panel",
            CreatePanelStyle(new Color(0.11f, 0.14f, 0.21f, 0.94f), BrightBronze, 1, 5, 8, 3));
        vbox.AddChild(_tutorialHotkeyBadge);

        _tutorialHotkeyLabel = new Label { Text = "[B]" };
        _tutorialHotkeyLabel.AddThemeFontSizeOverride("font_size", 11);
        _tutorialHotkeyLabel.AddThemeColorOverride("font_color", GoldAccent);
        _tutorialHotkeyBadge.AddChild(_tutorialHotkeyLabel);
    }

    private (Button Button, Label SubtitleLabel) CreateSubtitleMenuButton(
        string title,
        string subtitle,
        bool isPrimary)
    {
        Button btn = new()
        {
            Text = string.Empty,
            CustomMinimumSize = new Vector2(480f, 56f),
            FocusMode = Control.FocusModeEnum.None,
            MouseDefaultCursorShape = Control.CursorShape.PointingHand,
        };
        ApplyButtonTheme(btn, isPrimary);
        WireButtonAudio(btn);

        MarginContainer margin = new()
        {
            MouseFilter = Control.MouseFilterEnum.Ignore,
        };
        margin.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        margin.AddThemeConstantOverride("margin_left", 16);
        margin.AddThemeConstantOverride("margin_right", 16);
        margin.AddThemeConstantOverride("margin_top", 6);
        margin.AddThemeConstantOverride("margin_bottom", 6);
        btn.AddChild(margin);

        VBoxContainer stack = new()
        {
            Alignment = BoxContainer.AlignmentMode.Center,
            MouseFilter = Control.MouseFilterEnum.Ignore,
        };
        stack.AddThemeConstantOverride("separation", 2);
        margin.AddChild(stack);

        Label titleLbl = new()
        {
            Text = title,
            HorizontalAlignment = HorizontalAlignment.Center,
            MouseFilter = Control.MouseFilterEnum.Ignore,
        };
        titleLbl.AddThemeFontSizeOverride("font_size", 15);
        titleLbl.AddThemeColorOverride("font_color", isPrimary ? GoldAccent : WarmIvory);
        stack.AddChild(titleLbl);

        Label subLbl = new()
        {
            Text = subtitle,
            HorizontalAlignment = HorizontalAlignment.Center,
            TextOverrunBehavior = TextServer.OverrunBehavior.TrimEllipsis,
            ClipText = true,
            MouseFilter = Control.MouseFilterEnum.Ignore,
        };
        subLbl.AddThemeFontSizeOverride("font_size", 11);
        subLbl.AddThemeColorOverride("font_color", SoftSilver);
        stack.AddChild(subLbl);

        return (btn, subLbl);
    }

    private Button CreateMenuButton(
        string text,
        float minWidth,
        float minHeight,
        int fontSize,
        bool isPrimary = false)
    {
        Button btn = new()
        {
            Text = text,
            CustomMinimumSize = new Vector2(minWidth, minHeight),
            FocusMode = Control.FocusModeEnum.None,
            MouseDefaultCursorShape = Control.CursorShape.PointingHand,
        };
        btn.AddThemeFontSizeOverride("font_size", fontSize);
        ApplyButtonTheme(btn, isPrimary);
        WireButtonAudio(btn);
        return btn;
    }

    private void ApplyButtonTheme(Button btn, bool isPrimary)
    {
        btn.AddThemeColorOverride("font_color", isPrimary ? GoldAccent : WarmIvory);
        btn.AddThemeColorOverride("font_hover_color", GoldAccent);
        btn.AddThemeColorOverride("font_pressed_color", StormCyan);
        btn.AddThemeColorOverride("font_disabled_color", DimSlateText);
        btn.AddThemeStyleboxOverride("normal", isPrimary ? _btnPrimaryStyle : _btnNormalStyle);
        btn.AddThemeStyleboxOverride("hover", isPrimary ? _btnPrimaryHoverStyle : _btnHoverStyle);
        btn.AddThemeStyleboxOverride("pressed", _btnPressedStyle);
        btn.AddThemeStyleboxOverride("disabled", _btnDisabledStyle);
    }

    private void WireButtonAudio(Button btn)
    {
        btn.MouseEntered += () => UiSoundRequested?.Invoke("sfx_ui_hover");
        btn.Pressed += () => UiSoundRequested?.Invoke("sfx_ui_click");
    }

    private (HSlider Slider, Label ValueLabel) BuildSliderRow(
        VBoxContainer parent,
        string labelText,
        Action onChanged)
    {
        VBoxContainer group = new();
        group.AddThemeConstantOverride("separation", 4);
        parent.AddChild(group);

        HBoxContainer topRow = new();
        group.AddChild(topRow);

        Label nameLbl = new()
        {
            Text = labelText,
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
        };
        nameLbl.AddThemeFontSizeOverride("font_size", 12);
        nameLbl.AddThemeColorOverride("font_color", WarmIvory);
        topRow.AddChild(nameLbl);

        Label valueLbl = new()
        {
            Text = "85%",
            HorizontalAlignment = HorizontalAlignment.Right,
            CustomMinimumSize = new Vector2(44f, 0f),
        };
        valueLbl.AddThemeFontSizeOverride("font_size", 12);
        valueLbl.AddThemeColorOverride("font_color", StormCyan);
        topRow.AddChild(valueLbl);

        HSlider slider = new()
        {
            MinValue = 0.0,
            MaxValue = 1.0,
            Step = 0.01,
            Value = 0.85,
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            FocusMode = Control.FocusModeEnum.None,
            MouseDefaultCursorShape = Control.CursorShape.PointingHand,
        };
        slider.AddThemeStyleboxOverride(
            "slider",
            CreatePanelStyle(new Color(0.04f, 0.06f, 0.10f, 0.95f), MutedBronze, 1, 4, 4, 4));
        slider.AddThemeStyleboxOverride(
            "grabber_area",
            CreatePanelStyle(AntiqueBronze, BrightBronze, 1, 4, 4, 4));
        slider.AddThemeStyleboxOverride(
            "grabber_area_highlight",
            CreatePanelStyle(BrightBronze, GoldAccent, 1, 4, 4, 4));
        slider.ValueChanged += _ => onChanged();
        group.AddChild(slider);

        return (slider, valueLbl);
    }

    private CheckBox BuildStyledCheckBox(string text)
    {
        CheckBox checkBox = new()
        {
            Text = text,
            FocusMode = Control.FocusModeEnum.None,
            MouseDefaultCursorShape = Control.CursorShape.PointingHand,
        };
        checkBox.AddThemeFontSizeOverride("font_size", 12);
        checkBox.AddThemeColorOverride("font_color", WarmIvory);
        checkBox.AddThemeColorOverride("font_hover_color", GoldAccent);
        checkBox.AddThemeColorOverride("font_pressed_color", StormCyan);
        checkBox.AddThemeColorOverride("font_hover_pressed_color", StormCyan);
        checkBox.MouseEntered += () => UiSoundRequested?.Invoke("sfx_ui_hover");
        return checkBox;
    }

    private void OnOptionsSliderChanged()
    {
        UpdateSliderValueLabels();
        EmitOptionsChange(playClick: false);
    }

    private void EmitOptionsChange(bool playClick)
    {
        if (_suppressOptionsEvents)
        {
            return;
        }

        if (playClick)
        {
            UiSoundRequested?.Invoke("sfx_ui_click");
        }

        GameAudioSettings updated = new(
            MasterVolume: (float)(_masterSlider?.Value ?? _currentSettings.MasterVolume),
            MusicVolume: (float)(_musicSlider?.Value ?? _currentSettings.MusicVolume),
            SfxVolume: (float)(_sfxSlider?.Value ?? _currentSettings.SfxVolume),
            Muted: _muteCheckBox?.ButtonPressed ?? _currentSettings.Muted,
            Fullscreen: _fullscreenCheckBox?.ButtonPressed ?? _currentSettings.Fullscreen,
            HighVfxEnabled: _highVfxCheckBox?.ButtonPressed ?? _currentSettings.HighVfxEnabled);

        _currentSettings = updated;
        SettingsChanged?.Invoke(updated);
    }

    private void ApplySettingsToOptionsUi(GameAudioSettings settings)
    {
        _suppressOptionsEvents = true;
        try
        {
            if (_masterSlider is not null)
            {
                _masterSlider.Value = Mathf.Clamp(settings.MasterVolume, 0f, 1f);
            }

            if (_musicSlider is not null)
            {
                _musicSlider.Value = Mathf.Clamp(settings.MusicVolume, 0f, 1f);
            }

            if (_sfxSlider is not null)
            {
                _sfxSlider.Value = Mathf.Clamp(settings.SfxVolume, 0f, 1f);
            }

            if (_muteCheckBox is not null)
            {
                _muteCheckBox.ButtonPressed = settings.Muted;
            }

            if (_fullscreenCheckBox is not null)
            {
                _fullscreenCheckBox.ButtonPressed = settings.Fullscreen;
            }

            if (_highVfxCheckBox is not null)
            {
                _highVfxCheckBox.ButtonPressed = settings.HighVfxEnabled;
            }

            UpdateSliderValueLabels();
        }
        finally
        {
            _suppressOptionsEvents = false;
        }
    }

    private void UpdateSliderValueLabels()
    {
        if (_masterValueLabel is not null && _masterSlider is not null)
        {
            _masterValueLabel.Text = $"{Mathf.RoundToInt((float)_masterSlider.Value * 100f)}%";
        }

        if (_musicValueLabel is not null && _musicSlider is not null)
        {
            _musicValueLabel.Text = $"{Mathf.RoundToInt((float)_musicSlider.Value * 100f)}%";
        }

        if (_sfxValueLabel is not null && _sfxSlider is not null)
        {
            _sfxValueLabel.Text = $"{Mathf.RoundToInt((float)_sfxSlider.Value * 100f)}%";
        }
    }

    private void UpdateTutorialPips(HBoxContainer container, int totalCount, int completedCount)
    {
        while (_tutorialPips.Count < totalCount)
        {
            PanelContainer pip = new()
            {
                CustomMinimumSize = new Vector2(0f, 7f),
                SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            };
            container.AddChild(pip);
            _tutorialPips.Add(pip);
        }

        for (int i = 0; i < _tutorialPips.Count; i++)
        {
            PanelContainer pip = _tutorialPips[i];
            if (i >= totalCount)
            {
                pip.Visible = false;
                continue;
            }

            pip.Visible = true;
            if (i < completedCount)
            {
                pip.AddThemeStyleboxOverride(
                    "panel",
                    CreatePanelStyle(GoldAccent, BrightBronze, 1, 3, 0, 0));
            }
            else if (i == completedCount)
            {
                pip.AddThemeStyleboxOverride(
                    "panel",
                    CreatePanelStyle(StormCyan, WarmIvory, 1, 3, 0, 0));
            }
            else
            {
                pip.AddThemeStyleboxOverride(
                    "panel",
                    CreatePanelStyle(new Color(0.14f, 0.19f, 0.28f, 0.85f), MutedBronze, 1, 3, 0, 0));
            }
        }
    }

    private static void RebuildArsenalChips(HFlowContainer flow, IReadOnlyList<TurretKind> unlockedTurrets)
    {
        foreach (Node child in flow.GetChildren())
        {
            flow.RemoveChild(child);
            child.QueueFree();
        }

        if (unlockedTurrets.Count == 0)
        {
            flow.AddChild(CreateBadgePill("No turrets authorized", DimSlateText));
            return;
        }

        foreach (TurretKind kind in unlockedTurrets)
        {
            string label;
            Color accent;
            try
            {
                TurretSpec spec = TurretCatalog.GetSpec(kind);
                label = $"{kind} · {spec.StormPowerCost} SP";
                accent = GetFuryColor(spec.Fury);
            }
            catch (ArgumentOutOfRangeException)
            {
                label = kind.ToString();
                accent = BrightBronze;
            }

            flow.AddChild(CreateBadgePill(label, accent));
        }
    }

    private static ColorRect CreateModalBackdrop(string name, float alpha)
    {
        ColorRect backdrop = new()
        {
            Name = name,
            Visible = false,
            Color = new Color(0.012f, 0.020f, 0.045f, alpha),
            MouseFilter = Control.MouseFilterEnum.Stop,
        };
        backdrop.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        return backdrop;
    }

    private static PanelContainer CreateBadgePill(string text, Color accentColor)
    {
        PanelContainer pill = new();
        pill.AddThemeStyleboxOverride(
            "panel",
            CreatePanelStyle(new Color(0.05f, 0.08f, 0.14f, 0.88f), new Color(accentColor, 0.65f), 1, 5, 8, 3));

        Label lbl = new() { Text = text };
        lbl.AddThemeFontSizeOverride("font_size", 11);
        lbl.AddThemeColorOverride("font_color", accentColor);
        pill.AddChild(lbl);
        return pill;
    }

    private static ColorRect CreateHorizontalDivider() => new()
    {
        CustomMinimumSize = new Vector2(0f, 1.5f),
        Color = MutedBronze,
        MouseFilter = Control.MouseFilterEnum.Ignore,
    };

    private static StyleBoxFlat CreatePanelStyle(
        Color bgColor,
        Color borderColor,
        int borderWidth,
        int cornerRadius,
        int marginX,
        int marginY)
    {
        return new StyleBoxFlat
        {
            BgColor = bgColor,
            BorderColor = borderColor,
            BorderWidthLeft = borderWidth,
            BorderWidthTop = borderWidth,
            BorderWidthRight = borderWidth,
            BorderWidthBottom = borderWidth,
            CornerRadiusTopLeft = cornerRadius,
            CornerRadiusTopRight = cornerRadius,
            CornerRadiusBottomLeft = cornerRadius,
            CornerRadiusBottomRight = cornerRadius,
            ContentMarginLeft = marginX,
            ContentMarginRight = marginX,
            ContentMarginTop = marginY,
            ContentMarginBottom = marginY,
        };
    }

    private static string FormatBriefingActHeader(CampaignAct act) => act switch
    {
        CampaignAct.Training => "Training — Nimbian War College",
        CampaignAct.StruggleForFreedom => "Act I — Struggle For Freedom",
        CampaignAct.ANationRises => "Act II — A Nation Rises",
        CampaignAct.CompleteVictory => "Act III — Complete Victory",
        _ => act.ToString(),
    };

    private static Color GetFuryColor(FuryAlignment fury) => fury switch
    {
        FuryAlignment.Sun => Color.FromHtml("#F5C451"),
        FuryAlignment.Wind => Color.FromHtml("#56E39F"),
        FuryAlignment.Rain => Color.FromHtml("#5BA8FF"),
        FuryAlignment.Thunder => Color.FromHtml("#C084FC"),
        _ => GoldAccent,
    };
}
