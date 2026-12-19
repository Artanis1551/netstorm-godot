using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using Godot;
using NetStorm.Core;
using GodotFileAccess = Godot.FileAccess;

namespace NetStorm.Godot;

public sealed record HudSnapshot(
    CampaignMission Mission,
    string ActiveMode,                 // "BRIDGE" | "BUILD" | "PRIEST"
    float StormPower,
    float IncomePerSecond,
    int WalkableTiles,
    int TurretCount,
    string ActiveItemLabel,
    string AnchorStatus,
    string StatusMessage,
    IReadOnlyList<BridgeShapeKind> BridgeHandSlots,
    int SelectedBridgeSlot,
    IReadOnlyList<TurretKind> UnlockedTurrets,
    TurretKind SelectedTurretKind,
    int SacrificeLitRunes,             // 0..5
    string SacrificeRuneName,          // "Sun".."Storm" or ""
    bool SacrificeActive,
    bool RequireSunBlockerAlive,
    bool SunBlockerAlive);

/// <summary>
/// Gothic-bronze HUD, Campaign Map overlay, and Victory/Defeat modal controller
/// for NetStorm: Islands at War.
/// </summary>
public partial class CampaignUiController : CanvasLayer
{
    private const string ProgressPath = "user://campaign_progress.json";

    // Gothic-bronze palette
    private static readonly Color PanelSlateBg = new(0.055f, 0.082f, 0.133f, 0.86f);
    private static readonly Color ModalSlateBg = new(0.055f, 0.082f, 0.133f, 0.94f);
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
    private static readonly Color CrimsonAlert = Color.FromHtml("#FF6B6B");
    private static readonly Color CoralWarn = Color.FromHtml("#E8886F");

    private static readonly (TurretKind Kind, string ShortName)[] TurretButtonOrder =
    [
        (TurretKind.Altar, "Altar"),
        (TurretKind.SunWorkshop, "Workshop"),
        (TurretKind.SunBlocker, "Blocker"),
        (TurretKind.DiscThrower, "Disc"),
        (TurretKind.Cannon, "Cannon"),
        (TurretKind.Crossbow, "Crossbow"),
        (TurretKind.Whirlibase, "Whirlibase"),
        (TurretKind.SunTower, "Sun"),
        (TurretKind.RainTower, "Rain"),
        (TurretKind.WindTower, "Wind"),
        (TurretKind.ThunderCannon, "Thunder"),
    ];

    public event Action<string>? ModeSelected;            // "BRIDGE" | "BUILD" | "PRIEST"
    public event Action? SpawnGolemRequested;
    public event Action<int>? BridgeSlotSelected;         // 0..2
    public event Action<TurretKind>? TurretSelected;
    public event Action<int>? MissionStartRequested;      // mission Id 1..12
    public event Action? SkirmishDemoRequested;
    public event Action? PauseMenuRequested;
    public event Action? CampaignMapClosed;
    public event Action? RetryMissionRequested;
    public event Action? NextMissionRequested;
    public event Action<Vector2>? MinimapCameraJumpRequested;

    public bool IsCampaignMapOpen => _campaignBackdrop?.Visible ?? false;
    public HashSet<int> CompletedMissionIds { get; } = [];

    private sealed record CampaignProgressSave(int[] CompletedMissionIds);

    private sealed class MissionCardUi
    {
        public required CampaignMission Mission { get; init; }
        public required PanelContainer CardPanel { get; init; }
        public required Label CompletedBadge { get; init; }
        public required Label ActiveBadge { get; init; }
    }

    private sealed class TurretButtonUi
    {
        public required TurretKind Kind { get; init; }
        public required string ShortName { get; init; }
        public required int Cost { get; init; }
        public required Button Button { get; init; }
    }

    private sealed class RunePillUi
    {
        public required string Name { get; init; }
        public required Color ElementalColor { get; init; }
        public required PanelContainer Panel { get; init; }
        public required Label Label { get; init; }
    }

    private bool _initialized;
    private int _currentMissionId = -1;

    private Control? _rootControl;
    private PanelContainer? _topMissionBar;
    private PanelContainer? _bottomDock;
    private MinimapControl? _minimap;

    // Top bar controls
    private Label? _missionTitleLabel;
    private Label? _missionActLabel;
    private Label? _sunBlockerBadge;
    private Label? _stormPowerLabel;
    private Label? _statsLabel;
    private Label? _objectiveLabel;
    private readonly List<RunePillUi> _runePills = [];

    // Bottom dock controls
    private Button? _bridgeModeBtn;
    private Button? _buildModeBtn;
    private Button? _priestModeBtn;
    private Button? _golemBtn;
    private HBoxContainer? _bridgeHandContainer;
    private readonly Button[] _bridgeSlotButtons = new Button[3];
    private PanelContainer? _turretTrayHighlight;
    private readonly Dictionary<TurretKind, TurretButtonUi> _turretButtons = [];
    private Label? _activeItemLabel;
    private Label? _statusMessageLabel;

    // Campaign map modal controls
    private ColorRect? _campaignBackdrop;
    private Label? _campaignProgressLabel;
    private readonly List<MissionCardUi> _missionCards = [];

    // Outcome modal controls
    private ColorRect? _outcomeBackdrop;
    private PanelContainer? _outcomePanel;
    private Label? _outcomeTitleLabel;
    private Label? _outcomeMissionLabel;
    private Label? _outcomeBodyLabel;
    private Label? _outcomeRivalQuoteLabel;
    private PanelContainer? _outcomeStatsPanel;
    private Label? _statDurationValue;
    private Label? _statHarvestedValue;
    private Label? _statBridgesValue;
    private Label? _statTurretsValue;
    private Label? _statCascadesValue;
    private Label? _statBlockersValue;
    private Label? _statGolemsValue;
    private Label? _statPriestsValue;
    private PanelContainer? _outcomeUnlockPanel;
    private Label? _outcomeUnlockLabel;
    private Button? _nextMissionButton;
    private Button? _retryMissionButton;

    // Cached styles
    private StyleBoxFlat? _bronzePanelStyle;
    private StyleBoxFlat? _modalPanelStyle;
    private StyleBoxFlat? _btnNormalStyle;
    private StyleBoxFlat? _btnHoverStyle;
    private StyleBoxFlat? _btnPressedStyle;
    private StyleBoxFlat? _btnDisabledStyle;
    private StyleBoxFlat? _btnActiveCyanBronzeStyle;
    private StyleBoxFlat? _btnSelectedBronzeStyle;
    private StyleBoxFlat? _btnLockedTurretStyle;
    private StyleBoxFlat? _cardNormalStyle;
    private StyleBoxFlat? _cardActiveStyle;

    public void Initialize()
    {
        if (_initialized)
        {
            return;
        }

        _initialized = true;
        Layer = 15;
        Name = "CampaignUiLayer";

        LoadProgress();
        CreateSharedStyles();
        BuildUiTree();
        RefreshCampaignMapState();
        UpdateBottomDockLayout();
    }

    public void UpdateHud(HudSnapshot snapshot)
    {
        ArgumentNullException.ThrowIfNull(snapshot);
        if (!_initialized)
        {
            Initialize();
        }

        bool missionChanged = _currentMissionId != snapshot.Mission.Id;
        _currentMissionId = snapshot.Mission.Id;
        if (missionChanged)
        {
            RefreshCampaignMapState();
        }

        UpdateTopBar(snapshot);
        UpdateSacrificeStrip(snapshot);
        UpdateBottomDock(snapshot);
    }

    public void UpdateMinimap(MinimapSnapshot snapshot)
    {
        ArgumentNullException.ThrowIfNull(snapshot);
        if (!_initialized)
        {
            Initialize();
        }

        _minimap?.UpdateSnapshot(snapshot);
    }

    public void SetHudVisible(bool visible)
    {
        if (_topMissionBar is not null)
        {
            _topMissionBar.Visible = visible;
        }
        if (_bottomDock is not null)
        {
            _bottomDock.Visible = visible;
        }
        if (_minimap is not null)
        {
            _minimap.Visible = visible;
        }
    }

    public void ToggleCampaignMap()
    {
        SetCampaignMapVisible(!IsCampaignMapOpen);
    }

    public void SetCampaignMapVisible(bool visible)
    {
        if (!_initialized)
        {
            Initialize();
        }

        if (_campaignBackdrop is null)
        {
            return;
        }

        bool wasOpen = _campaignBackdrop.Visible;
        _campaignBackdrop.Visible = visible;
        if (visible)
        {
            RefreshCampaignMapState();
        }
        else if (wasOpen)
        {
            CampaignMapClosed?.Invoke();
        }
    }

    public void ShowVictory(CampaignMission mission, MatchStats? stats = null)
    {
        ArgumentNullException.ThrowIfNull(mission);
        if (!_initialized)
        {
            Initialize();
        }

        if (_outcomeBackdrop is null || _outcomeTitleLabel is null || _outcomeMissionLabel is null ||
            _outcomeBodyLabel is null || _outcomeUnlockPanel is null || _outcomeUnlockLabel is null ||
            _nextMissionButton is null || _retryMissionButton is null || _outcomePanel is null)
        {
            return;
        }

        SetCampaignMapVisible(false);

        _outcomePanel.AddThemeStyleboxOverride("panel", CreatePanelStyle(ModalSlateBg, GoldAccent, 2, 10, 22, 18));
        _outcomeTitleLabel.Text = "VICTORY — MISSION COMPLETE";
        _outcomeTitleLabel.AddThemeColorOverride("font_color", GoldAccent);

        _outcomeMissionLabel.Text = $"[{mission.Code}] {mission.Title}  ·  {FormatActName(mission.Act)}";

        CampaignMission? nextMission = CampaignCatalog.GetNext(mission.Id);
        string completionNote = mission.TargetStormPowerGoal > 0
            ? $"Storm Power mastery achieved ({mission.TargetStormPowerGoal} SP). Your island network commands the sky."
            : "The rival High Priest has been vanquished and their storm-sanctum claimed.";
        if (nextMission is null)
        {
            completionNote += "\nAll 12 campaign missions have been conquered!";
        }

        _outcomeBodyLabel.Text = completionNote;

        if (_outcomeRivalQuoteLabel is not null)
        {
            RivalDialogue dialogue = CampaignCatalog.GetRivalDialogue(mission.Id);
            if (!string.IsNullOrWhiteSpace(dialogue.DefeatLine))
            {
                _outcomeRivalQuoteLabel.Visible = true;
                _outcomeRivalQuoteLabel.Text = $"\"{dialogue.DefeatLine}\" — {dialogue.PriestName}";
            }
            else
            {
                _outcomeRivalQuoteLabel.Visible = false;
            }
        }

        ApplyOutcomeMatchStats(stats);

        if (mission.UnlockReward is { } reward)
        {
            TurretSpec spec = TurretCatalog.GetSpec(reward);
            _outcomeUnlockPanel.Visible = true;
            _outcomeUnlockLabel.Text = $"NEW SCHEMATIC UNLOCKED: {reward}  ({spec.StormPowerCost} SP · {spec.Fury} Fury)";
        }
        else
        {
            _outcomeUnlockPanel.Visible = false;
        }

        _nextMissionButton.Visible = nextMission is not null;
        _retryMissionButton.Visible = false;
        _outcomeBackdrop.Visible = true;
    }

    public void ShowDefeat(CampaignMission mission, string reason, MatchStats? stats = null)
    {
        ArgumentNullException.ThrowIfNull(mission);
        if (!_initialized)
        {
            Initialize();
        }

        if (_outcomeBackdrop is null || _outcomeTitleLabel is null || _outcomeMissionLabel is null ||
            _outcomeBodyLabel is null || _outcomeUnlockPanel is null ||
            _nextMissionButton is null || _retryMissionButton is null || _outcomePanel is null)
        {
            return;
        }

        SetCampaignMapVisible(false);

        _outcomePanel.AddThemeStyleboxOverride("panel", CreatePanelStyle(ModalSlateBg, CrimsonAlert, 2, 10, 22, 18));
        _outcomeTitleLabel.Text = "DEFEAT — SANCTUM FALLEN";
        _outcomeTitleLabel.AddThemeColorOverride("font_color", CrimsonAlert);

        _outcomeMissionLabel.Text = $"[{mission.Code}] {mission.Title}  ·  {FormatActName(mission.Act)}";
        _outcomeBodyLabel.Text = string.IsNullOrWhiteSpace(reason)
            ? "Your High Priest or vital bastion was lost to the storm."
            : reason;

        if (_outcomeRivalQuoteLabel is not null)
        {
            _outcomeRivalQuoteLabel.Visible = false;
        }

        ApplyOutcomeMatchStats(stats);

        _outcomeUnlockPanel.Visible = false;
        _nextMissionButton.Visible = false;
        _retryMissionButton.Visible = true;
        _outcomeBackdrop.Visible = true;
    }

    public void HideOutcomeModal()
    {
        if (_outcomeBackdrop is not null)
        {
            _outcomeBackdrop.Visible = false;
        }
    }

    public void MarkMissionCompleted(int missionId)
    {
        if (missionId <= 0)
        {
            return;
        }

        CompletedMissionIds.Add(missionId);
        SaveProgress();

        if (_initialized)
        {
            RefreshCampaignMapState();
        }
    }

    private void CreateSharedStyles()
    {
        _bronzePanelStyle = CreatePanelStyle(PanelSlateBg, AntiqueBronze, 2, 8, 12, 6);
        _modalPanelStyle = CreatePanelStyle(ModalSlateBg, AntiqueBronze, 2, 8, 18, 16);

        _btnNormalStyle = CreatePanelStyle(ButtonNormalBg, AntiqueBronze, 1, 6, 10, 4);
        _btnHoverStyle = CreatePanelStyle(ButtonHoverBg, BrightBronze, 1, 6, 10, 4);
        _btnPressedStyle = CreatePanelStyle(ButtonPressedBg, StormCyan, 2, 6, 10, 4);
        _btnDisabledStyle = CreatePanelStyle(ButtonDisabledBg, MutedBronze, 1, 6, 10, 4);

        _btnActiveCyanBronzeStyle = CreatePanelStyle(new Color(0.11f, 0.21f, 0.30f, 0.96f), StormCyan, 2, 6, 10, 4);
        _btnSelectedBronzeStyle = CreatePanelStyle(new Color(0.16f, 0.19f, 0.25f, 0.96f), BrightBronze, 2, 6, 8, 4);
        _btnLockedTurretStyle = CreatePanelStyle(new Color(0.05f, 0.07f, 0.11f, 0.65f), new Color(0.28f, 0.33f, 0.42f, 0.50f), 1, 6, 6, 4);

        _cardNormalStyle = CreatePanelStyle(InnerCardBg, MutedBronze, 1, 8, 12, 10);
        _cardActiveStyle = CreatePanelStyle(InnerCardActiveBg, StormCyan, 2, 8, 12, 10);
    }

    private void BuildUiTree()
    {
        _rootControl = new Control
        {
            Name = "CampaignUiRoot",
            MouseFilter = Control.MouseFilterEnum.Ignore,
        };
        _rootControl.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        _rootControl.Resized += UpdateBottomDockLayout;
        AddChild(_rootControl);

        BuildTopMissionBar(_rootControl);
        BuildBottomBuildDock(_rootControl);
        BuildMinimap(_rootControl);
        BuildCampaignMapModal(_rootControl);
        BuildOutcomeModal(_rootControl);
    }

    private void BuildMinimap(Control parent)
    {
        _minimap = new MinimapControl
        {
            Name = "TacticalMinimap",
            AnchorLeft = 1f,
            AnchorRight = 1f,
            AnchorTop = 1f,
            AnchorBottom = 1f,
            OffsetLeft = -232f,
            OffsetRight = -16f,
            OffsetTop = -278f,
            OffsetBottom = -104f,
        };
        _minimap.CameraJumpRequested += gridPos => MinimapCameraJumpRequested?.Invoke(gridPos);
        parent.AddChild(_minimap);
    }

    private void BuildTopMissionBar(Control parent)
    {
        PanelContainer topBar = new()
        {
            Name = "TopMissionBar",
            MouseFilter = Control.MouseFilterEnum.Stop,
            AnchorLeft = 0f,
            AnchorRight = 1f,
            AnchorTop = 0f,
            AnchorBottom = 0f,
            OffsetLeft = 10f,
            OffsetRight = -10f,
            OffsetTop = 8f,
            OffsetBottom = 66f,
        };
        _topMissionBar = topBar;
        topBar.AddThemeStyleboxOverride("panel", CreatePanelStyle(PanelSlateBg, AntiqueBronze, 2, 8, 12, 6));
        parent.AddChild(topBar);

        HBoxContainer row = new()
        {
            Alignment = BoxContainer.AlignmentMode.Center,
            MouseFilter = Control.MouseFilterEnum.Ignore,
        };
        row.AddThemeConstantOverride("separation", 10);
        topBar.AddChild(row);

        // Left: Mission Title & Act
        VBoxContainer leftBox = new()
        {
            CustomMinimumSize = new Vector2(205f, 0f),
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            SizeFlagsStretchRatio = 0.85f,
            Alignment = BoxContainer.AlignmentMode.Center,
        };
        leftBox.AddThemeConstantOverride("separation", 1);
        row.AddChild(leftBox);

        _missionTitleLabel = new Label
        {
            Text = "[T1] Bridges & Storm Power",
            TextOverrunBehavior = TextServer.OverrunBehavior.TrimEllipsis,
            ClipText = true,
        };
        _missionTitleLabel.AddThemeFontSizeOverride("font_size", 14);
        _missionTitleLabel.AddThemeColorOverride("font_color", WarmIvory);
        leftBox.AddChild(_missionTitleLabel);

        HBoxContainer subRow = new();
        subRow.AddThemeConstantOverride("separation", 8);
        leftBox.AddChild(subRow);

        _missionActLabel = new Label { Text = "Training" };
        _missionActLabel.AddThemeFontSizeOverride("font_size", 11);
        _missionActLabel.AddThemeColorOverride("font_color", BrightBronze);
        subRow.AddChild(_missionActLabel);

        _sunBlockerBadge = new Label
        {
            Text = "Blocker: INTACT",
            Visible = false,
        };
        _sunBlockerBadge.AddThemeFontSizeOverride("font_size", 11);
        _sunBlockerBadge.AddThemeColorOverride("font_color", EmeraldGlow);
        subRow.AddChild(_sunBlockerBadge);

        row.AddChild(CreateVerticalDivider());

        // Center-Left: Storm Power & Objective
        VBoxContainer centerLeft = new()
        {
            CustomMinimumSize = new Vector2(250f, 0f),
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            SizeFlagsStretchRatio = 1.35f,
            Alignment = BoxContainer.AlignmentMode.Center,
        };
        centerLeft.AddThemeConstantOverride("separation", 1);
        row.AddChild(centerLeft);

        HBoxContainer economyRow = new();
        economyRow.AddThemeConstantOverride("separation", 10);
        centerLeft.AddChild(economyRow);

        _stormPowerLabel = new Label { Text = "Storm Power: 220 (+0/s)" };
        _stormPowerLabel.AddThemeFontSizeOverride("font_size", 14);
        _stormPowerLabel.AddThemeColorOverride("font_color", StormCyan);
        economyRow.AddChild(_stormPowerLabel);

        _statsLabel = new Label { Text = "Tiles 0 · Turrets 0" };
        _statsLabel.AddThemeFontSizeOverride("font_size", 11);
        _statsLabel.AddThemeColorOverride("font_color", SoftSilver);
        economyRow.AddChild(_statsLabel);

        _objectiveLabel = new Label
        {
            Text = "Accumulate 400 Storm Power by bridging to neutral geysers.",
            TextOverrunBehavior = TextServer.OverrunBehavior.TrimEllipsis,
            ClipText = true,
            MouseFilter = Control.MouseFilterEnum.Pass,
        };
        _objectiveLabel.AddThemeFontSizeOverride("font_size", 11);
        _objectiveLabel.AddThemeColorOverride("font_color", WarmIvory);
        centerLeft.AddChild(_objectiveLabel);

        row.AddChild(CreateVerticalDivider());

        // Center-Right: 5-Rune Sacrifice Strip
        PanelContainer runeTray = new()
        {
            SizeFlagsVertical = Control.SizeFlags.ShrinkCenter,
        };
        runeTray.AddThemeStyleboxOverride("panel", CreatePanelStyle(new Color(0.035f, 0.055f, 0.098f, 0.80f), MutedBronze, 1, 6, 6, 4));
        row.AddChild(runeTray);

        HBoxContainer runeRow = new() { Alignment = BoxContainer.AlignmentMode.Center };
        runeRow.AddThemeConstantOverride("separation", 4);
        runeTray.AddChild(runeRow);

        _runePills.Clear();
        foreach (string runeName in SacrificeRitual.SacrificeRuneNames)
        {
            Color runeColor = GetRuneElementalColor(runeName);
            PanelContainer pill = new()
            {
                CustomMinimumSize = new Vector2(52f, 26f),
                TooltipText = $"{runeName} Sacrifice Rune",
            };
            pill.AddThemeStyleboxOverride("panel", CreateRunePillStyle(runeColor, isLit: false, isChanneling: false));

            Label lbl = new()
            {
                Text = runeName,
                HorizontalAlignment = HorizontalAlignment.Center,
                VerticalAlignment = VerticalAlignment.Center,
            };
            lbl.AddThemeFontSizeOverride("font_size", 11);
            lbl.AddThemeColorOverride("font_color", DimSlateText);
            pill.AddChild(lbl);
            runeRow.AddChild(pill);

            _runePills.Add(new RunePillUi
            {
                Name = runeName,
                ElementalColor = runeColor,
                Panel = pill,
                Label = lbl,
            });
        }

        row.AddChild(CreateVerticalDivider());

        // Right: Campaign & Skirmish buttons
        HBoxContainer actionButtons = new() { SizeFlagsVertical = Control.SizeFlags.ShrinkCenter };
        actionButtons.AddThemeConstantOverride("separation", 6);
        row.AddChild(actionButtons);

        Button campaignBtn = CreateActionButton("Campaign [M]", 104f, 34f, 12);
        campaignBtn.Pressed += ToggleCampaignMap;
        actionButtons.AddChild(campaignBtn);

        Button skirmishBtn = CreateActionButton("Skirmish [K]", 94f, 34f, 12);
        skirmishBtn.Pressed += () => SkirmishDemoRequested?.Invoke();
        actionButtons.AddChild(skirmishBtn);

        Button menuBtn = CreateActionButton("Menu [Esc]", 86f, 34f, 12);
        menuBtn.Pressed += () => PauseMenuRequested?.Invoke();
        actionButtons.AddChild(menuBtn);
    }

    private void BuildBottomBuildDock(Control parent)
    {
        _bottomDock = new PanelContainer
        {
            Name = "BottomBuildDock",
            MouseFilter = Control.MouseFilterEnum.Stop,
            AnchorLeft = 0.5f,
            AnchorRight = 0.5f,
            AnchorTop = 1f,
            AnchorBottom = 1f,
            OffsetLeft = -620f,
            OffsetRight = 620f,
            OffsetTop = -84f,
            OffsetBottom = -8f,
        };
        _bottomDock.AddThemeStyleboxOverride("panel", _bronzePanelStyle);
        parent.AddChild(_bottomDock);

        HBoxContainer row = new()
        {
            Alignment = BoxContainer.AlignmentMode.Begin,
            MouseFilter = Control.MouseFilterEnum.Ignore,
        };
        row.AddThemeConstantOverride("separation", 8);
        _bottomDock.AddChild(row);

        // Left: 2x2 Mode & Golem grid
        GridContainer modeGrid = new()
        {
            Columns = 2,
            SizeFlagsVertical = Control.SizeFlags.ShrinkCenter,
        };
        modeGrid.AddThemeConstantOverride("h_separation", 4);
        modeGrid.AddThemeConstantOverride("v_separation", 4);
        row.AddChild(modeGrid);

        _bridgeModeBtn = CreateActionButton("Bridge [B]", 84f, 27f, 11);
        _bridgeModeBtn.Pressed += () => ModeSelected?.Invoke("BRIDGE");
        modeGrid.AddChild(_bridgeModeBtn);

        _buildModeBtn = CreateActionButton("Build [T]", 84f, 27f, 11);
        _buildModeBtn.Pressed += () => ModeSelected?.Invoke("BUILD");
        modeGrid.AddChild(_buildModeBtn);

        _priestModeBtn = CreateActionButton("Priest [P]", 84f, 27f, 11);
        _priestModeBtn.Pressed += () => ModeSelected?.Invoke("PRIEST");
        modeGrid.AddChild(_priestModeBtn);

        _golemBtn = CreateActionButton("Golem [G]", 84f, 27f, 11);
        _golemBtn.TooltipText = "Summon a Stone Golem from your Sun Workshop (60 SP)";
        _golemBtn.Pressed += () => SpawnGolemRequested?.Invoke();
        modeGrid.AddChild(_golemBtn);

        row.AddChild(CreateVerticalDivider());

        // Middle-Left: Bridge Hand Slots (visible in BRIDGE mode)
        _bridgeHandContainer = new HBoxContainer
        {
            SizeFlagsVertical = Control.SizeFlags.ShrinkCenter,
        };
        _bridgeHandContainer.AddThemeConstantOverride("separation", 4);
        row.AddChild(_bridgeHandContainer);

        for (int i = 0; i < 3; i++)
        {
            int slotIndex = i;
            Button slotBtn = CreateActionButton($"[{i + 1}] Line4\n{BridgePiece.DefaultStormPowerCost} SP", 82f, 54f, 11);
            slotBtn.Pressed += () => BridgeSlotSelected?.Invoke(slotIndex);
            _bridgeHandContainer.AddChild(slotBtn);
            _bridgeSlotButtons[i] = slotBtn;
        }

        // Middle-Right: Scrollable Turret / Structure Row
        _turretTrayHighlight = new PanelContainer
        {
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            SizeFlagsVertical = Control.SizeFlags.ShrinkCenter,
        };
        _turretTrayHighlight.AddThemeStyleboxOverride("panel", CreatePanelStyle(new Color(0.03f, 0.05f, 0.09f, 0.50f), MutedBronze, 1, 6, 4, 3));
        row.AddChild(_turretTrayHighlight);

        ScrollContainer turretScroll = new()
        {
            CustomMinimumSize = new Vector2(160f, 54f),
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            HorizontalScrollMode = ScrollContainer.ScrollMode.Auto,
            VerticalScrollMode = ScrollContainer.ScrollMode.Disabled,
        };
        _turretTrayHighlight.AddChild(turretScroll);

        HBoxContainer turretRow = new() { SizeFlagsVertical = Control.SizeFlags.ShrinkCenter };
        turretRow.AddThemeConstantOverride("separation", 4);
        turretScroll.AddChild(turretRow);

        _turretButtons.Clear();
        foreach ((TurretKind kind, string shortName) in TurretButtonOrder)
        {
            TurretSpec spec = TurretCatalog.GetSpec(kind);
            Button btn = CreateActionButton($"{shortName}\n{spec.StormPowerCost} SP", 72f, 44f, 10);
            btn.TooltipText = BuildTurretTooltip(kind, shortName, spec);
            btn.Pressed += () => TurretSelected?.Invoke(kind);
            turretRow.AddChild(btn);

            _turretButtons[kind] = new TurretButtonUi
            {
                Kind = kind,
                ShortName = shortName,
                Cost = spec.StormPowerCost,
                Button = btn,
            };
        }

        row.AddChild(CreateVerticalDivider());

        // Right: AnchorStatus & StatusMessage readout
        VBoxContainer rightReadout = new()
        {
            CustomMinimumSize = new Vector2(205f, 0f),
            SizeFlagsVertical = Control.SizeFlags.ShrinkCenter,
        };
        rightReadout.AddThemeConstantOverride("separation", 2);
        row.AddChild(rightReadout);

        _activeItemLabel = new Label
        {
            Text = "Bridge · Anchor Ready",
            TextOverrunBehavior = TextServer.OverrunBehavior.TrimEllipsis,
            ClipText = true,
            MouseFilter = Control.MouseFilterEnum.Pass,
        };
        _activeItemLabel.AddThemeFontSizeOverride("font_size", 12);
        _activeItemLabel.AddThemeColorOverride("font_color", StormCyan);
        rightReadout.AddChild(_activeItemLabel);

        _statusMessageLabel = new Label
        {
            Text = "Select an island tile or bridge edge.",
            TextOverrunBehavior = TextServer.OverrunBehavior.TrimEllipsis,
            ClipText = true,
            MouseFilter = Control.MouseFilterEnum.Pass,
        };
        _statusMessageLabel.AddThemeFontSizeOverride("font_size", 11);
        _statusMessageLabel.AddThemeColorOverride("font_color", WarmIvory);
        rightReadout.AddChild(_statusMessageLabel);
    }

    private void BuildCampaignMapModal(Control parent)
    {
        _campaignBackdrop = new ColorRect
        {
            Name = "CampaignMapBackdrop",
            Visible = false,
            Color = new Color(0.015f, 0.028f, 0.055f, 0.80f),
            MouseFilter = Control.MouseFilterEnum.Stop,
        };
        _campaignBackdrop.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        parent.AddChild(_campaignBackdrop);

        PanelContainer modal = new()
        {
            Name = "CampaignMapModal",
            MouseFilter = Control.MouseFilterEnum.Stop,
            AnchorLeft = 0.06f,
            AnchorRight = 0.94f,
            AnchorTop = 0.06f,
            AnchorBottom = 0.94f,
        };
        modal.AddThemeStyleboxOverride("panel", _modalPanelStyle);
        _campaignBackdrop.AddChild(modal);

        VBoxContainer vbox = new();
        vbox.AddThemeConstantOverride("separation", 12);
        modal.AddChild(vbox);

        // Header
        HBoxContainer header = new() { Alignment = BoxContainer.AlignmentMode.Center };
        header.AddThemeConstantOverride("separation", 12);
        vbox.AddChild(header);

        VBoxContainer titleGroup = new() { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        titleGroup.AddThemeConstantOverride("separation", 2);
        header.AddChild(titleGroup);

        Label title = new() { Text = "CAMPAIGN ARCHIVES — ISLANDS AT WAR" };
        title.AddThemeFontSizeOverride("font_size", 20);
        title.AddThemeColorOverride("font_color", WarmIvory);
        titleGroup.AddChild(title);

        Label subtitle = new() { Text = "Select a Sky-Archipelago campaign mission across the four Acts." };
        subtitle.AddThemeFontSizeOverride("font_size", 12);
        subtitle.AddThemeColorOverride("font_color", SoftSilver);
        titleGroup.AddChild(subtitle);

        PanelContainer progressPill = new() { SizeFlagsVertical = Control.SizeFlags.ShrinkCenter };
        progressPill.AddThemeStyleboxOverride("panel", CreatePanelStyle(InnerCardBg, AntiqueBronze, 1, 6, 12, 5));
        header.AddChild(progressPill);

        _campaignProgressLabel = new Label { Text = "0 / 12 Completed" };
        _campaignProgressLabel.AddThemeFontSizeOverride("font_size", 12);
        _campaignProgressLabel.AddThemeColorOverride("font_color", GoldAccent);
        progressPill.AddChild(_campaignProgressLabel);

        Button closeBtn = CreateActionButton("Close [M]", 96f, 34f, 12);
        closeBtn.Pressed += () => SetCampaignMapVisible(false);
        header.AddChild(closeBtn);

        vbox.AddChild(CreateHorizontalDivider());

        // Scrollable mission acts
        ScrollContainer scroll = new()
        {
            SizeFlagsVertical = Control.SizeFlags.ExpandFill,
            HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled,
            VerticalScrollMode = ScrollContainer.ScrollMode.Auto,
        };
        vbox.AddChild(scroll);

        VBoxContainer actsContainer = new() { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        actsContainer.AddThemeConstantOverride("separation", 16);
        scroll.AddChild(actsContainer);

        _missionCards.Clear();
        CampaignAct[] acts =
        [
            CampaignAct.Training,
            CampaignAct.StruggleForFreedom,
            CampaignAct.ANationRises,
            CampaignAct.CompleteVictory,
        ];

        foreach (CampaignAct act in acts)
        {
            List<CampaignMission> actMissions = CampaignCatalog.All.Where(m => m.Act == act).ToList();
            if (actMissions.Count == 0)
            {
                continue;
            }

            VBoxContainer actSection = new() { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
            actSection.AddThemeConstantOverride("separation", 8);
            actsContainer.AddChild(actSection);

            HBoxContainer actHeader = new();
            actHeader.AddThemeConstantOverride("separation", 10);
            actSection.AddChild(actHeader);

            Label actLabel = new() { Text = $"{FormatActRoman(act)}  ·  {FormatActName(act).ToUpperInvariant()}" };
            actLabel.AddThemeFontSizeOverride("font_size", 14);
            actLabel.AddThemeColorOverride("font_color", BrightBronze);
            actHeader.AddChild(actLabel);

            Control actLine = CreateHorizontalDivider();
            actLine.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
            actLine.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
            actHeader.AddChild(actLine);

            GridContainer cardsGrid = new()
            {
                Columns = 2,
                SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            };
            cardsGrid.AddThemeConstantOverride("h_separation", 10);
            cardsGrid.AddThemeConstantOverride("v_separation", 10);
            actSection.AddChild(cardsGrid);

            foreach (CampaignMission mission in actMissions)
            {
                MissionCardUi cardUi = BuildMissionCard(mission);
                cardsGrid.AddChild(cardUi.CardPanel);
                _missionCards.Add(cardUi);
            }
        }
    }

    private MissionCardUi BuildMissionCard(CampaignMission mission)
    {
        PanelContainer card = new()
        {
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
        };
        card.AddThemeStyleboxOverride("panel", _cardNormalStyle);

        VBoxContainer cardVBox = new();
        cardVBox.AddThemeConstantOverride("separation", 6);
        card.AddChild(cardVBox);

        // Top row: Title, Badges, Play button
        HBoxContainer topRow = new();
        topRow.AddThemeConstantOverride("separation", 8);
        cardVBox.AddChild(topRow);

        Label titleLabel = new()
        {
            Text = $"[{mission.Code}] {mission.Title}",
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            TextOverrunBehavior = TextServer.OverrunBehavior.TrimEllipsis,
            ClipText = true,
        };
        titleLabel.AddThemeFontSizeOverride("font_size", 14);
        titleLabel.AddThemeColorOverride("font_color", WarmIvory);
        topRow.AddChild(titleLabel);

        Label activeBadge = new()
        {
            Text = "ACTIVE",
            Visible = false,
            VerticalAlignment = VerticalAlignment.Center,
        };
        activeBadge.AddThemeFontSizeOverride("font_size", 11);
        activeBadge.AddThemeColorOverride("font_color", StormCyan);
        topRow.AddChild(activeBadge);

        Label completedBadge = new()
        {
            Text = "✓",
            Visible = false,
            VerticalAlignment = VerticalAlignment.Center,
        };
        completedBadge.AddThemeFontSizeOverride("font_size", 15);
        completedBadge.AddThemeColorOverride("font_color", EmeraldGlow);
        topRow.AddChild(completedBadge);

        int missionId = mission.Id;
        Button playBtn = CreateActionButton("Play", 72f, 28f, 12);
        playBtn.Pressed += () =>
        {
            SetCampaignMapVisible(false);
            MissionStartRequested?.Invoke(missionId);
        };
        topRow.AddChild(playBtn);

        // Briefing
        Label briefing = new()
        {
            Text = mission.Briefing,
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
        };
        briefing.AddThemeFontSizeOverride("font_size", 12);
        briefing.AddThemeColorOverride("font_color", SoftSilver);
        cardVBox.AddChild(briefing);

        // Objective
        Label objective = new()
        {
            Text = $"Objective: {mission.ObjectiveSummary}",
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
        };
        objective.AddThemeFontSizeOverride("font_size", 11);
        objective.AddThemeColorOverride("font_color", WarmIvory);
        cardVBox.AddChild(objective);

        // Footer badges
        HBoxContainer badges = new();
        badges.AddThemeConstantOverride("separation", 6);
        cardVBox.AddChild(badges);

        if (mission.UnlockReward is { } reward)
        {
            TurretSpec spec = TurretCatalog.GetSpec(reward);
            Color furyColor = GetFuryColor(spec.Fury);
            badges.AddChild(CreateBadgePill($"Unlock: {reward}", furyColor));
        }

        badges.AddChild(CreateBadgePill($"AI: {mission.EnemyAi} · {mission.PlayerStartPower:0} SP", SoftSilver));

        if (mission.RequireSunBlockerSurvival)
        {
            badges.AddChild(CreateBadgePill("Protect SunBlocker", GoldAccent));
        }

        if (mission.TargetStormPowerGoal > 0)
        {
            badges.AddChild(CreateBadgePill($"Goal: {mission.TargetStormPowerGoal} SP", StormCyan));
        }

        return new MissionCardUi
        {
            Mission = mission,
            CardPanel = card,
            CompletedBadge = completedBadge,
            ActiveBadge = activeBadge,
        };
    }

    private void BuildOutcomeModal(Control parent)
    {
        _outcomeBackdrop = new ColorRect
        {
            Name = "OutcomeBackdrop",
            Visible = false,
            Color = new Color(0.012f, 0.020f, 0.045f, 0.80f),
            MouseFilter = Control.MouseFilterEnum.Stop,
        };
        _outcomeBackdrop.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        parent.AddChild(_outcomeBackdrop);

        CenterContainer center = new() { MouseFilter = Control.MouseFilterEnum.Ignore };
        center.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        _outcomeBackdrop.AddChild(center);

        _outcomePanel = new PanelContainer
        {
            Name = "OutcomeModal",
            CustomMinimumSize = new Vector2(600f, 0f),
            MouseFilter = Control.MouseFilterEnum.Stop,
        };
        _outcomePanel.AddThemeStyleboxOverride("panel", _modalPanelStyle);
        center.AddChild(_outcomePanel);

        VBoxContainer vbox = new() { Alignment = BoxContainer.AlignmentMode.Center };
        vbox.AddThemeConstantOverride("separation", 10);
        _outcomePanel.AddChild(vbox);

        _outcomeTitleLabel = new Label
        {
            Text = "VICTORY",
            HorizontalAlignment = HorizontalAlignment.Center,
        };
        _outcomeTitleLabel.AddThemeFontSizeOverride("font_size", 24);
        _outcomeTitleLabel.AddThemeColorOverride("font_color", GoldAccent);
        vbox.AddChild(_outcomeTitleLabel);

        _outcomeMissionLabel = new Label
        {
            Text = "[C1-1] The War Begins",
            HorizontalAlignment = HorizontalAlignment.Center,
        };
        _outcomeMissionLabel.AddThemeFontSizeOverride("font_size", 15);
        _outcomeMissionLabel.AddThemeColorOverride("font_color", WarmIvory);
        vbox.AddChild(_outcomeMissionLabel);

        vbox.AddChild(CreateHorizontalDivider());

        _outcomeBodyLabel = new Label
        {
            Text = "",
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
            HorizontalAlignment = HorizontalAlignment.Center,
            CustomMinimumSize = new Vector2(540f, 0f),
        };
        _outcomeBodyLabel.AddThemeFontSizeOverride("font_size", 13);
        _outcomeBodyLabel.AddThemeColorOverride("font_color", SoftSilver);
        vbox.AddChild(_outcomeBodyLabel);

        _outcomeRivalQuoteLabel = new Label
        {
            Text = "",
            Visible = false,
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
            HorizontalAlignment = HorizontalAlignment.Center,
            CustomMinimumSize = new Vector2(520f, 0f),
        };
        _outcomeRivalQuoteLabel.AddThemeFontSizeOverride("font_size", 12);
        _outcomeRivalQuoteLabel.AddThemeColorOverride("font_color", Color.FromHtml("#F5E2B8"));
        if (CreateItalicFont(_outcomeRivalQuoteLabel) is FontVariation italicFont)
        {
            _outcomeRivalQuoteLabel.AddThemeFontOverride("font", italicFont);
        }
        vbox.AddChild(_outcomeRivalQuoteLabel);

        _outcomeStatsPanel = new PanelContainer
        {
            Visible = false,
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
        };
        _outcomeStatsPanel.AddThemeStyleboxOverride("panel", CreatePanelStyle(InnerCardBg, MutedBronze, 1, 8, 14, 10));
        vbox.AddChild(_outcomeStatsPanel);

        VBoxContainer statsVBox = new();
        statsVBox.AddThemeConstantOverride("separation", 6);
        _outcomeStatsPanel.AddChild(statsVBox);

        Label statsHeader = new()
        {
            Text = "BATTLE STATISTICS",
            HorizontalAlignment = HorizontalAlignment.Center,
        };
        statsHeader.AddThemeFontSizeOverride("font_size", 11);
        statsHeader.AddThemeColorOverride("font_color", GoldAccent);
        statsVBox.AddChild(statsHeader);

        GridContainer statsGrid = new()
        {
            Columns = 2,
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
        };
        statsGrid.AddThemeConstantOverride("h_separation", 20);
        statsGrid.AddThemeConstantOverride("v_separation", 4);
        statsVBox.AddChild(statsGrid);

        _statDurationValue = CreateStatCell(statsGrid, "Duration");
        _statHarvestedValue = CreateStatCell(statsGrid, "Storm Harvested");
        _statBridgesValue = CreateStatCell(statsGrid, "Bridges Placed / Severed");
        _statTurretsValue = CreateStatCell(statsGrid, "Turrets Built / Destroyed");
        _statCascadesValue = CreateStatCell(statsGrid, "Cascades Collapsed");
        _statBlockersValue = CreateStatCell(statsGrid, "Sun Blocker Deflections");
        _statGolemsValue = CreateStatCell(statsGrid, "Golems Summoned");
        _statPriestsValue = CreateStatCell(statsGrid, "Priests Sacrificed");

        _outcomeUnlockPanel = new PanelContainer
        {
            Visible = false,
            SizeFlagsHorizontal = Control.SizeFlags.ShrinkCenter,
        };
        _outcomeUnlockPanel.AddThemeStyleboxOverride("panel", CreatePanelStyle(new Color(0.14f, 0.12f, 0.06f, 0.90f), GoldAccent, 1, 6, 14, 6));
        vbox.AddChild(_outcomeUnlockPanel);

        _outcomeUnlockLabel = new Label
        {
            Text = "NEW SCHEMATIC UNLOCKED",
            HorizontalAlignment = HorizontalAlignment.Center,
        };
        _outcomeUnlockLabel.AddThemeFontSizeOverride("font_size", 13);
        _outcomeUnlockLabel.AddThemeColorOverride("font_color", GoldAccent);
        _outcomeUnlockPanel.AddChild(_outcomeUnlockLabel);

        HBoxContainer btnRow = new() { Alignment = BoxContainer.AlignmentMode.Center };
        btnRow.AddThemeConstantOverride("separation", 12);
        vbox.AddChild(btnRow);

        _nextMissionButton = CreateActionButton("Next Mission", 145f, 38f, 13);
        _nextMissionButton.Pressed += () =>
        {
            HideOutcomeModal();
            NextMissionRequested?.Invoke();
        };
        btnRow.AddChild(_nextMissionButton);

        _retryMissionButton = CreateActionButton("Retry Mission", 145f, 38f, 13);
        _retryMissionButton.Pressed += () =>
        {
            HideOutcomeModal();
            RetryMissionRequested?.Invoke();
        };
        btnRow.AddChild(_retryMissionButton);

        Button mapBtn = CreateActionButton("Campaign Map", 145f, 38f, 13);
        mapBtn.Pressed += () =>
        {
            HideOutcomeModal();
            SetCampaignMapVisible(true);
        };
        btnRow.AddChild(mapBtn);
    }

    private void ApplyOutcomeMatchStats(MatchStats? stats)
    {
        if (_outcomeStatsPanel is null)
        {
            return;
        }

        if (stats is null)
        {
            _outcomeStatsPanel.Visible = false;
            return;
        }

        _outcomeStatsPanel.Visible = true;
        TimeSpan duration = TimeSpan.FromSeconds(Math.Max(0f, stats.ElapsedSeconds));
        int totalMinutes = (int)duration.TotalMinutes;

        if (_statDurationValue is not null)
            _statDurationValue.Text = $"{totalMinutes:D2}:{duration.Seconds:D2}";
        if (_statHarvestedValue is not null)
            _statHarvestedValue.Text = $"{Mathf.RoundToInt(stats.StormPowerHarvested)} SP";
        if (_statBridgesValue is not null)
            _statBridgesValue.Text = $"{stats.BridgesPlaced} / {stats.BridgesSevered}";
        if (_statTurretsValue is not null)
            _statTurretsValue.Text = $"{stats.TurretsBuilt} / {stats.TurretsDestroyed}";
        if (_statCascadesValue is not null)
            _statCascadesValue.Text = stats.CascadesCollapsed.ToString();
        if (_statBlockersValue is not null)
            _statBlockersValue.Text = stats.ShotsBlockedBySunBlocker.ToString();
        if (_statGolemsValue is not null)
            _statGolemsValue.Text = stats.GolemsSummoned.ToString();
        if (_statPriestsValue is not null)
            _statPriestsValue.Text = stats.PriestsSacrificed.ToString();
    }

    private static Label CreateStatCell(GridContainer grid, string labelText)
    {
        HBoxContainer row = new()
        {
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
        };
        row.AddThemeConstantOverride("separation", 8);
        grid.AddChild(row);

        Label nameLbl = new()
        {
            Text = labelText,
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
        };
        nameLbl.AddThemeFontSizeOverride("font_size", 11);
        nameLbl.AddThemeColorOverride("font_color", SoftSilver);
        row.AddChild(nameLbl);

        Label valueLbl = new()
        {
            Text = "0",
            HorizontalAlignment = HorizontalAlignment.Right,
        };
        valueLbl.AddThemeFontSizeOverride("font_size", 12);
        valueLbl.AddThemeColorOverride("font_color", StormCyan);
        row.AddChild(valueLbl);

        return valueLbl;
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

    private void UpdateTopBar(HudSnapshot snapshot)
    {
        if (_missionTitleLabel is not null)
        {
            _missionTitleLabel.Text = $"[{snapshot.Mission.Code}] {snapshot.Mission.Title}";
            _missionTitleLabel.TooltipText = snapshot.Mission.Briefing;
        }

        if (_missionActLabel is not null)
        {
            _missionActLabel.Text = FormatActName(snapshot.Mission.Act);
        }

        if (_sunBlockerBadge is not null)
        {
            _sunBlockerBadge.Visible = snapshot.RequireSunBlockerAlive;
            if (snapshot.RequireSunBlockerAlive)
            {
                _sunBlockerBadge.Text = snapshot.SunBlockerAlive ? "· SunBlocker: INTACT" : "· SunBlocker: LOST";
                _sunBlockerBadge.AddThemeColorOverride("font_color", snapshot.SunBlockerAlive ? EmeraldGlow : CrimsonAlert);
            }
        }

        if (_stormPowerLabel is not null)
        {
            string sign = snapshot.IncomePerSecond >= 0f ? "+" : "";
            _stormPowerLabel.Text = $"Storm Power: {Mathf.RoundToInt(snapshot.StormPower)} ({sign}{snapshot.IncomePerSecond:0.#}/s)";
        }

        if (_statsLabel is not null)
        {
            _statsLabel.Text = $"Tiles {snapshot.WalkableTiles} · Turrets {snapshot.TurretCount}";
        }

        if (_objectiveLabel is not null)
        {
            _objectiveLabel.Text = snapshot.Mission.ObjectiveSummary;
            _objectiveLabel.TooltipText = $"{snapshot.Mission.ObjectiveSummary}\n\n{snapshot.Mission.Briefing}";
        }
    }

    private void UpdateSacrificeStrip(HudSnapshot snapshot)
    {
        int litCount = Math.Clamp(snapshot.SacrificeLitRunes, 0, _runePills.Count);

        for (int i = 0; i < _runePills.Count; i++)
        {
            RunePillUi pill = _runePills[i];
            bool isLit = i < litCount;
            bool isChanneling = snapshot.SacrificeActive &&
                ((!string.IsNullOrEmpty(snapshot.SacrificeRuneName) &&
                  string.Equals(pill.Name, snapshot.SacrificeRuneName, StringComparison.OrdinalIgnoreCase)) ||
                 (!isLit && i == litCount));

            pill.Panel.AddThemeStyleboxOverride("panel", CreateRunePillStyle(pill.ElementalColor, isLit, isChanneling));

            Color textColor = isLit
                ? pill.ElementalColor.Lerp(WarmIvory, 0.55f)
                : isChanneling
                    ? pill.ElementalColor
                    : DimSlateText;
            pill.Label.AddThemeColorOverride("font_color", textColor);
        }
    }

    private void UpdateBottomDock(HudSnapshot snapshot)
    {
        ApplyModeButtonStyle(_bridgeModeBtn, snapshot.ActiveMode == "BRIDGE");
        ApplyModeButtonStyle(_buildModeBtn, snapshot.ActiveMode == "BUILD");
        ApplyModeButtonStyle(_priestModeBtn, snapshot.ActiveMode == "PRIEST");

        if (_bridgeHandContainer is not null)
        {
            bool bridgeMode = snapshot.ActiveMode == "BRIDGE";
            _bridgeHandContainer.Visible = bridgeMode;

            if (bridgeMode)
            {
                bool canAffordBridge = snapshot.StormPower >= BridgePiece.DefaultStormPowerCost;
                for (int i = 0; i < _bridgeSlotButtons.Length; i++)
                {
                    Button slotBtn = _bridgeSlotButtons[i];
                    if (i < snapshot.BridgeHandSlots.Count)
                    {
                        slotBtn.Visible = true;
                        BridgeShapeKind shape = snapshot.BridgeHandSlots[i];
                        slotBtn.Text = $"[{i + 1}] {shape}\n{BridgePiece.DefaultStormPowerCost} SP";
                        bool isSelected = i == snapshot.SelectedBridgeSlot;

                        ApplySelectButtonStyle(slotBtn, isSelected, useCyanHighlight: true);
                        slotBtn.Modulate = canAffordBridge ? Colors.White : new Color(0.82f, 0.80f, 0.84f, 0.82f);
                    }
                    else
                    {
                        slotBtn.Visible = false;
                    }
                }
            }
        }

        if (_turretTrayHighlight is not null)
        {
            Color border = snapshot.ActiveMode == "BUILD" ? AntiqueBronze : MutedBronze;
            int width = snapshot.ActiveMode == "BUILD" ? 2 : 1;
            _turretTrayHighlight.AddThemeStyleboxOverride(
                "panel",
                CreatePanelStyle(new Color(0.03f, 0.05f, 0.09f, 0.55f), border, width, 6, 4, 3));
        }

        foreach (TurretButtonUi item in _turretButtons.Values)
        {
            bool unlocked = snapshot.UnlockedTurrets.Contains(item.Kind);
            bool affordable = snapshot.StormPower >= item.Cost;
            bool selected = item.Kind == snapshot.SelectedTurretKind;

            item.Button.Disabled = !unlocked;
            if (!unlocked)
            {
                item.Button.Text = $"{item.ShortName}\n[LOCK]";
                item.Button.AddThemeStyleboxOverride("disabled", _btnLockedTurretStyle);
                item.Button.AddThemeColorOverride("font_disabled_color", DimSlateText);
                item.Button.Modulate = new Color(0.68f, 0.72f, 0.80f, 0.70f);
            }
            else
            {
                item.Button.Text = $"{item.ShortName}\n{item.Cost} SP";
                ApplySelectButtonStyle(item.Button, selected, useCyanHighlight: false);

                Color fontColor = affordable ? WarmIvory : CoralWarn;
                item.Button.AddThemeColorOverride("font_color", fontColor);
                item.Button.AddThemeColorOverride("font_hover_color", WarmIvory);
                item.Button.Modulate = affordable ? Colors.White : new Color(0.78f, 0.78f, 0.84f, 0.82f);
            }
        }

        if (_activeItemLabel is not null)
        {
            string activeLine = string.IsNullOrWhiteSpace(snapshot.AnchorStatus)
                ? snapshot.ActiveItemLabel
                : $"{snapshot.ActiveItemLabel} · {snapshot.AnchorStatus}";
            _activeItemLabel.Text = activeLine;
            _activeItemLabel.TooltipText = activeLine;
        }

        if (_statusMessageLabel is not null)
        {
            _statusMessageLabel.Text = snapshot.StatusMessage;
            _statusMessageLabel.TooltipText = snapshot.StatusMessage;
        }
    }

    private void RefreshCampaignMapState()
    {
        if (_campaignProgressLabel is not null)
        {
            _campaignProgressLabel.Text = $"{CompletedMissionIds.Count} / {CampaignCatalog.All.Count} Completed";
        }

        foreach (MissionCardUi card in _missionCards)
        {
            bool completed = CompletedMissionIds.Contains(card.Mission.Id);
            bool active = card.Mission.Id == _currentMissionId;

            card.CompletedBadge.Visible = completed;
            card.ActiveBadge.Visible = active;
            card.CardPanel.AddThemeStyleboxOverride("panel", active ? _cardActiveStyle : _cardNormalStyle);
        }
    }

    private void UpdateBottomDockLayout()
    {
        if (_bottomDock is null || _rootControl is null)
        {
            return;
        }

        float viewportWidth = _rootControl.Size.X;
        if (viewportWidth <= 0f)
        {
            viewportWidth = GetViewport().GetVisibleRect().Size.X;
        }

        float dockWidth = Mathf.Clamp(viewportWidth - 20f, 620f, 1520f);
        float halfWidth = dockWidth * 0.5f;

        _bottomDock.OffsetLeft = -halfWidth;
        _bottomDock.OffsetRight = halfWidth;
    }

    private void LoadProgress()
    {
        if (!GodotFileAccess.FileExists(ProgressPath))
        {
            return;
        }

        try
        {
            using GodotFileAccess? file = GodotFileAccess.Open(ProgressPath, GodotFileAccess.ModeFlags.Read);
            if (file is null)
            {
                return;
            }

            string json = file.GetAsText();
            if (string.IsNullOrWhiteSpace(json))
            {
                return;
            }

            CampaignProgressSave? data = JsonSerializer.Deserialize<CampaignProgressSave>(json);
            if (data?.CompletedMissionIds is null)
            {
                return;
            }

            foreach (int id in data.CompletedMissionIds)
            {
                if (id > 0)
                {
                    CompletedMissionIds.Add(id);
                }
            }
        }
        catch (Exception ex)
        {
            GD.PushWarning($"Failed to load campaign progress from {ProgressPath}: {ex.Message}");
        }
    }

    private void SaveProgress()
    {
        try
        {
            using GodotFileAccess? file = GodotFileAccess.Open(ProgressPath, GodotFileAccess.ModeFlags.Write);
            if (file is null)
            {
                GD.PushWarning($"Unable to open {ProgressPath} for writing: {GodotFileAccess.GetOpenError()}");
                return;
            }

            int[] sorted = CompletedMissionIds.Order().ToArray();
            string json = JsonSerializer.Serialize(new CampaignProgressSave(sorted), new JsonSerializerOptions
            {
                WriteIndented = true,
            });
            file.StoreString(json);
        }
        catch (Exception ex)
        {
            GD.PushWarning($"Failed to save campaign progress to {ProgressPath}: {ex.Message}");
        }
    }

    private void ApplyModeButtonStyle(Button? btn, bool active)
    {
        if (btn is null)
        {
            return;
        }

        btn.AddThemeStyleboxOverride("normal", active ? _btnActiveCyanBronzeStyle : _btnNormalStyle);
        btn.AddThemeStyleboxOverride("hover", active ? _btnActiveCyanBronzeStyle : _btnHoverStyle);
        btn.AddThemeStyleboxOverride("pressed", _btnPressedStyle);
        btn.AddThemeColorOverride("font_color", active ? StormCyan : WarmIvory);
    }

    private void ApplySelectButtonStyle(Button btn, bool selected, bool useCyanHighlight)
    {
        StyleBoxFlat? selectedStyle = useCyanHighlight ? _btnActiveCyanBronzeStyle : _btnSelectedBronzeStyle;
        btn.AddThemeStyleboxOverride("normal", selected ? selectedStyle : _btnNormalStyle);
        btn.AddThemeStyleboxOverride("hover", selected ? selectedStyle : _btnHoverStyle);
        btn.AddThemeStyleboxOverride("pressed", _btnPressedStyle);
    }

    private Button CreateActionButton(string text, float minWidth, float minHeight, int fontSize)
    {
        Button btn = new()
        {
            Text = text,
            CustomMinimumSize = new Vector2(minWidth, minHeight),
            FocusMode = Control.FocusModeEnum.None,
            MouseDefaultCursorShape = Control.CursorShape.PointingHand,
        };
        btn.AddThemeFontSizeOverride("font_size", fontSize);
        btn.AddThemeColorOverride("font_color", WarmIvory);
        btn.AddThemeColorOverride("font_hover_color", GoldAccent);
        btn.AddThemeColorOverride("font_pressed_color", StormCyan);
        btn.AddThemeStyleboxOverride("normal", _btnNormalStyle);
        btn.AddThemeStyleboxOverride("hover", _btnHoverStyle);
        btn.AddThemeStyleboxOverride("pressed", _btnPressedStyle);
        btn.AddThemeStyleboxOverride("disabled", _btnDisabledStyle);
        return btn;
    }

    private static PanelContainer CreateBadgePill(string text, Color accentColor)
    {
        PanelContainer pill = new();
        pill.AddThemeStyleboxOverride(
            "panel",
            CreatePanelStyle(new Color(0.05f, 0.08f, 0.14f, 0.85f), new Color(accentColor, 0.60f), 1, 5, 7, 2));

        Label lbl = new() { Text = text };
        lbl.AddThemeFontSizeOverride("font_size", 10);
        lbl.AddThemeColorOverride("font_color", accentColor);
        pill.AddChild(lbl);
        return pill;
    }

    private static ColorRect CreateVerticalDivider() => new()
    {
        CustomMinimumSize = new Vector2(1.5f, 34f),
        SizeFlagsVertical = Control.SizeFlags.ShrinkCenter,
        Color = MutedBronze,
        MouseFilter = Control.MouseFilterEnum.Ignore,
    };

    private static ColorRect CreateHorizontalDivider() => new()
    {
        CustomMinimumSize = new Vector2(0f, 1.5f),
        Color = MutedBronze,
        MouseFilter = Control.MouseFilterEnum.Ignore,
    };

    private static StyleBoxFlat CreateRunePillStyle(Color elementalColor, bool isLit, bool isChanneling)
    {
        Color bg = isLit
            ? new Color(elementalColor.R * 0.28f, elementalColor.G * 0.28f, elementalColor.B * 0.28f, 0.92f)
            : isChanneling
                ? new Color(elementalColor.R * 0.16f, elementalColor.G * 0.16f, elementalColor.B * 0.16f, 0.85f)
                : new Color(0.065f, 0.095f, 0.155f, 0.85f);

        Color border = isLit
            ? elementalColor
            : isChanneling
                ? new Color(elementalColor, 0.85f)
                : new Color(0.22f, 0.28f, 0.38f, 0.70f);

        int borderWidth = (isLit || isChanneling) ? 2 : 1;
        return CreatePanelStyle(bg, border, borderWidth, 5, 6, 2);
    }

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

    private static string BuildTurretTooltip(TurretKind kind, string shortName, TurretSpec spec)
    {
        string role = spec.CanAttack
            ? $"Dmg {spec.Damage:0} · Range {spec.RangeTiles:0.#} · Rate {spec.CooldownSeconds:0.##}s"
            : "Utility Structure";
        return $"{kind} ({shortName})\nCost: {spec.StormPowerCost} SP · Fury: {spec.Fury}\nHP: {spec.MaxHp:0} · {role}";
    }

    private static string FormatActName(CampaignAct act) => act switch
    {
        CampaignAct.Training => "Training",
        CampaignAct.StruggleForFreedom => "Struggle For Freedom",
        CampaignAct.ANationRises => "A Nation Rises",
        CampaignAct.CompleteVictory => "Complete Victory",
        _ => act.ToString(),
    };

    private static string FormatActRoman(CampaignAct act) => act switch
    {
        CampaignAct.Training => "ACT I",
        CampaignAct.StruggleForFreedom => "ACT II",
        CampaignAct.ANationRises => "ACT III",
        CampaignAct.CompleteVictory => "ACT IV",
        _ => "ACT",
    };

    private static Color GetRuneElementalColor(string runeName) => runeName switch
    {
        "Sun" => Color.FromHtml("#FFD166"),
        "Wind" => Color.FromHtml("#56E39F"),
        "Rain" => Color.FromHtml("#4EA8DE"),
        "Thunder" => Color.FromHtml("#B57BFF"),
        "Storm" => Color.FromHtml("#72EFDD"),
        _ => StormCyan,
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
