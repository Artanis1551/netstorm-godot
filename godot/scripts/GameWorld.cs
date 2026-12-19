using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using NetStorm.Core;

namespace NetStorm.Godot;

public partial class GameWorld : Node3D
{
    private enum BuildMode
    {
        Bridge,
        Build,
        Priest,
    }

    private enum GameScreenState
    {
        MainMenu,
        Playing,
        Paused,
    }

    private sealed class UnitVisualState
    {
        public required Node3D Node { get; init; }
        public required GridCoord CurrentCell { get; set; }
        public List<Vector3> Waypoints { get; } = new();
        public GridCoord? LastTarget { get; set; }
        public float BobPhase { get; init; }
        public HarvesterUnit? Harvester { get; init; }
        public HighPriestUnit? Priest { get; init; }
        public HighPriestUnit? CarryingPriest { get; set; }
        public MeshInstance3D? StunRing { get; set; }
    }

    private sealed class TurretVisualState
    {
        public required TurretInstance Instance { get; init; }
        public required Node3D Node { get; init; }
        public Node3D? ModelRoot { get; init; }
        public GridCoord? TargetCoord { get; set; }
        public Node3D? TargetNode { get; set; }
        public float RecoilOffset { get; set; }
        public float SpinAngle { get; set; }
        public Node3D? HpBarRoot { get; init; }
        public MeshInstance3D? HpFillMesh { get; init; }
        public StandardMaterial3D? HpFillMat { get; init; }
    }

    private sealed class FlyingWhirligig
    {
        public required Node3D Node { get; init; }
        public required Vector3 HomePos { get; init; }
        public required int OwnerId { get; init; }
        public float OrbitAngle { get; set; }
        public float OrbitRadius { get; init; }
        public Node3D? RotorBlades { get; init; }
        public Node3D? RotorHub { get; init; }
    }

    private sealed class ActiveLightningArc
    {
        public required Node3D Node { get; init; }
        public float RemainingSeconds { get; set; }
    }

    private sealed class ActiveProjectile
    {
        public required Node3D Node { get; init; }
        public required Vector3 StartPos { get; init; }
        public required Vector3 EndPos { get; init; }
        public required float ArcHeight { get; init; }
        public required float Duration { get; init; }
        public required float SpinSpeed { get; init; }
        public required Color ImpactColor { get; init; }
        public required TurretKind Kind { get; init; }
        public float Elapsed { get; set; }
    }

    private sealed class MinimapPingState
    {
        public required Vector2 GridPos { get; init; }
        public required Color Color { get; init; }
        public required float Duration { get; init; }
        public float Remaining { get; set; }
    }

    private sealed class ActiveSacrificeVisual
    {
        public required SacrificeRitual Ritual { get; init; }
        public required MeshInstance3D Beam { get; init; }
        public required ShaderMaterial Material { get; init; }
    }

    private const int PlayerOwnerId = 1;
    private const int EnemyOwnerId = 2;
    private const int BridgeRepairCost = 10;
    private const float SimTickSeconds = 0.25f;
    private const float UnitMoveSpeed = 2.4f;
    private const int GridHalfExtent = 18;

    private static readonly TurretKind[] AllTurretKinds = Enum.GetValues<TurretKind>();

    private CampaignMission _mission = CampaignCatalog.GetById(3) ?? CampaignCatalog.All[0];
    private IslandGrid _grid = new();
    private StormEconomy _economy = new();
    private BridgeHand _bridgeHand = new(seed: 1997);
    private AiDifficulty _activeDifficulty = AiDifficulty.HighPriest;
    private EnemyAiController _enemyAi = new(AiProfile.Harasser, seed: 1337, actionIntervalSeconds: 4.0f);
    private readonly MatchStats _matchStats = new();
    private readonly AStarGrid2D _astar = new();

    private readonly Dictionary<GridCoord, Node3D> _tileVisuals = new();
    private readonly Dictionary<GridCoord, float> _bridgeHp = new();
    private readonly List<MeshInstance3D> _ghostCells = new();
    private readonly List<UnitVisualState> _units = new();
    private readonly List<TurretVisualState> _turrets = new();
    private readonly List<FlyingWhirligig> _whirligigs = new();
    private readonly List<Node3D> _balloons = new();
    private readonly List<ActiveLightningArc> _lightningArcs = new();
    private readonly List<ActiveProjectile> _projectiles = new();
    private readonly List<MinimapPingState> _minimapPings = new();
    private ActiveSacrificeVisual? _activeSacrifice;
    private float _minimapAccumulator;
    private bool _isDragPanning;
    private bool _rmbPressed;
    private Vector2 _rmbDownPos;
    private Vector2 _lastDragPos;
    private float _rmbDragDistance;

    private PackedScene? _islandScene;
    private PackedScene? _bridgeScene;
    private PackedScene? _geyserScene;
    private PackedScene? _templeScene;
    private PackedScene? _golemScene;
    private PackedScene? _priestScene;
    private PackedScene? _whirligigScene;
    private PackedScene? _balloonScene;
    private readonly Dictionary<TurretKind, PackedScene?> _turretScenes = new();

    private StandardMaterial3D? _islandMossMat;
    private StandardMaterial3D? _islandStoneMat;
    private StandardMaterial3D? _altarRuneMat;
    private StandardMaterial3D? _gothicBronzeMat;
    private StandardMaterial3D? _bridgeDeckMat;
    private StandardMaterial3D? _turretMetalMat;
    private ShaderMaterial? _ghostMaterial;
    private ShaderMaterial? _geyserBeamMaterial;
    private Shader? _lightningShader;
    private Shader? _sacrificeShader;

    private Node3D? _worldRoot;
    private Node3D? _tilesRoot;
    private Node3D? _ghostRoot;
    private Node3D? _unitsRoot;
    private Node3D? _turretsRoot;
    private Node3D? _effectsRoot;
    private Node3D? _skyPropsRoot;
    private MeshInstance3D? _priestTargetMarker;
    private Camera3D? _camera;
    private CampaignUiController? _ui;
    private StormAudioController? _audio;
    private GameMenuController? _menus;
    private TutorialTracker? _tutorial;

    private UnitVisualState? _playerPriest;
    private UnitVisualState? _enemyPriest;

    private Vector3 _cameraTarget = new(0.5f, 0f, -0.5f);
    private float _cameraDistance = 18.5f;
    private float _cameraYawDeg = 45.0f;
    private float _simAccumulator;
    private float _visualTime;
    private int _nextTurretId = 1;
    private int _nextUnitId = 1;
    private int _lastSacrificeLitRunes;
    private bool _missionEnded;
    private bool _requiredBlockerSpawned;
    private GameScreenState _screenState = GameScreenState.MainMenu;

    private BuildMode _mode = BuildMode.Bridge;
    private int _turretIndex;
    private int _rotationTurns;
    private GridCoord _hoverAnchor = new(0, 0);
    private string _statusMessage = "Ready";

    private BridgePiece CurrentBridgePiece => _bridgeHand.GetActivePiece(_rotationTurns);
    private TurretKind CurrentTurretKind => AllTurretKinds[_turretIndex];

    public override void _Ready()
    {
        LoadAssets();
        StormVfxController.ConfigureRtxEnvironment(this);
        SetupCamera();
        StormVfxController.CreateCloudAbyssLayers(this);
        StormVfxController.CreateAmbientMistParticles(this);
        SetupAStar();

        _worldRoot = new Node3D { Name = "WorldRoot" };
        AddChild(_worldRoot);

        _tilesRoot = new Node3D { Name = "Tiles" };
        _worldRoot.AddChild(_tilesRoot);

        _ghostRoot = new Node3D { Name = "PreviewGhost" };
        _worldRoot.AddChild(_ghostRoot);

        _turretsRoot = new Node3D { Name = "Turrets" };
        _worldRoot.AddChild(_turretsRoot);

        _unitsRoot = new Node3D { Name = "Units" };
        _worldRoot.AddChild(_unitsRoot);

        _effectsRoot = new Node3D { Name = "Effects" };
        _worldRoot.AddChild(_effectsRoot);

        _skyPropsRoot = new Node3D { Name = "SkyProps" };
        _worldRoot.AddChild(_skyPropsRoot);

        _priestTargetMarker = new MeshInstance3D
        {
            Name = "PriestTargetMarker",
            Mesh = new TorusMesh { InnerRadius = 0.28f, OuterRadius = 0.36f, Rings = 16, RingSegments = 8 },
            MaterialOverride = new StandardMaterial3D
            {
                AlbedoColor = new Color(0.95f, 0.85f, 0.30f),
                EmissionEnabled = true,
                Emission = new Color(0.95f, 0.85f, 0.30f),
                EmissionEnergyMultiplier = 1.6f,
            },
            Visible = false,
        };
        _worldRoot.AddChild(_priestTargetMarker);

        SetupUi();
        SetupAudioAndMenus();
        LoadMission(_mission, showBriefing: false);
        EnterMainMenu();
    }

    private void SetupAudioAndMenus()
    {
        _audio = new StormAudioController { Name = "StormAudio" };
        AddChild(_audio);
        _audio.Initialize();
        ApplyDisplayAndVfxSettings(_audio.Settings, forceWindowed: false);

        _menus = new GameMenuController { Name = "GameMenus" };
        AddChild(_menus);
        _menus.Initialize(_audio.Settings);

        _menus.UiSoundRequested += sfx => _audio?.PlaySfx(sfx, volumeDbOffset: -3f, pitchJitter: true);
        _menus.SettingsChanged += settings =>
        {
            _audio?.SetSettings(settings);
            ApplyDisplayAndVfxSettings(settings);
        };

        _menus.StartEarlyMissionsRequested += () =>
        {
            CampaignMission t1 = CampaignCatalog.GetById(1) ?? CampaignCatalog.All[0];
            StartPlayMission(t1, showBriefing: true);
        };

        _menus.ContinueCampaignRequested += () =>
        {
            CampaignMission next = FindNextCampaignMission();
            StartPlayMission(next, showBriefing: true);
        };

        _menus.OpenCampaignArchivesRequested += () =>
        {
            _menus.HideMainMenu();
            _menus.HidePauseMenu();
            _ui?.SetCampaignMapVisible(true);
        };

        _menus.StartSkirmishRequested += () =>
        {
            _activeDifficulty = AiDifficulty.HighPriest;
            CampaignMission c1 = CampaignCatalog.GetById(3) ?? CampaignCatalog.All[0];
            StartPlayMission(c1, showBriefing: false);
            TriggerSkirmishShowcase();
        };

        _menus.CustomSkirmishLaunchRequested += cfg =>
        {
            _activeDifficulty = cfg.Difficulty;
            CampaignMission custom = SkirmishGenerator.BuildMission(cfg);
            _menus.HideSkirmishSetup();
            StartPlayMission(custom, showBriefing: false);
        };

        _menus.ResumeGameRequested += ResumeFromPause;
        _menus.RestartMissionRequested += () => StartPlayMission(_mission, showBriefing: false);
        _menus.ReturnToMainMenuRequested += EnterMainMenu;
        _menus.QuitGameRequested += () => GetTree().Quit();

        _menus.BriefingDismissed += () =>
        {
            _menus.HideMissionBriefing();
            _screenState = GameScreenState.Playing;
            _menus.UpdateTutorial(_tutorial);
            PushHudSnapshot();
        };

        _menus.SkipTutorialRequested += () =>
        {
            _tutorial?.Skip();
            _menus.UpdateTutorial(_tutorial);
            _statusMessage = "Tutorial guide skipped";
            PushHudSnapshot();
        };
    }

    private void ApplyDisplayAndVfxSettings(GameAudioSettings settings, bool forceWindowed = true)
    {
        StormVfxController.SetHighVfxEnabled(this, settings.HighVfxEnabled);
        if (!settings.Fullscreen && !forceWindowed)
        {
            return;
        }
        DisplayServer.WindowMode desired = settings.Fullscreen
            ? DisplayServer.WindowMode.Fullscreen
            : DisplayServer.WindowMode.Windowed;
        if (DisplayServer.WindowGetMode() != desired)
        {
            DisplayServer.WindowSetMode(desired);
        }
    }

    private CampaignMission FindNextCampaignMission()
    {
        if (_ui is not null)
        {
            foreach (CampaignMission m in CampaignCatalog.All)
            {
                if (!_ui.CompletedMissionIds.Contains(m.Id))
                {
                    return m;
                }
            }
        }
        return CampaignCatalog.GetById(3) ?? CampaignCatalog.All[0];
    }

    private void EnterMainMenu()
    {
        _screenState = GameScreenState.MainMenu;
        _ui?.SetCampaignMapVisible(false);
        _ui?.HideOutcomeModal();
        _ui?.SetHudVisible(false);
        _menus?.HidePauseMenu();
        _menus?.HideOptions();
        _menus?.HideMissionBriefing();
        _menus?.UpdateTutorial(null);
        _audio?.PlayMenuMusic();

        int completed = _ui?.CompletedMissionIds.Count ?? 0;
        bool trainingDone = _ui is not null &&
                            _ui.CompletedMissionIds.Contains(1) &&
                            _ui.CompletedMissionIds.Contains(2);
        _menus?.ShowMainMenu(FindNextCampaignMission(), completed, CampaignCatalog.All.Count, trainingDone);
    }

    private void StartPlayMission(CampaignMission mission, bool showBriefing)
    {
        _screenState = GameScreenState.Playing;
        _cameraYawDeg = 45.0f;
        _menus?.HideMainMenu();
        _menus?.HidePauseMenu();
        _menus?.HideOptions();
        _ui?.SetCampaignMapVisible(false);
        _ui?.SetHudVisible(true);
        _audio?.PlayBattleMusic();
        LoadMission(mission, showBriefing);
    }

    private void TogglePauseMenu()
    {
        if (_screenState == GameScreenState.Playing)
        {
            _screenState = GameScreenState.Paused;
            _menus?.ShowPauseMenu(_mission);
        }
        else if (_screenState == GameScreenState.Paused)
        {
            ResumeFromPause();
        }
    }

    private void ResumeFromPause()
    {
        _menus?.HideOptions();
        _menus?.HidePauseMenu();
        _screenState = GameScreenState.Playing;
    }

    private void RecordTutorialEvent(TutorialEvent ev)
    {
        if (_tutorial is not { IsActive: true })
        {
            return;
        }

        if (_tutorial.RecordEvent(ev))
        {
            _audio?.PlaySfx("sfx_geyser_consecrate", volumeDbOffset: -4f, pitchJitter: false);
            _menus?.UpdateTutorial(_tutorial);
            if (_tutorial.IsCompleted)
            {
                _statusMessage = $"War College Lesson Complete: {_mission.Code}!";
            }
            else if (_tutorial.CurrentStep is { } nextStep)
            {
                _statusMessage = $"Step {nextStep.Index + 1}/{_tutorial.TotalCount}: {nextStep.Title}";
            }
            PushHudSnapshot();
        }
    }

    private void CenterCameraOnTemple()
    {
        GridCoord? temple = FindFirstTile(t => t.Kind == TileKind.Temple && t.OwnerId == PlayerOwnerId);
        _cameraTarget = temple is GridCoord tc ? new Vector3(tc.X, 0f, tc.Y) : ComputeMapCenter();
        _cameraYawDeg = 45.0f;
        UpdateCameraTransform();
        _audio?.PlaySfx("sfx_priest_command", volumeDbOffset: -3f);
        _statusMessage = "Centered on Temple [F4]";
        RecordTutorialEvent(TutorialEvent.CameraMovedOrCentered);
        PushHudSnapshot();
    }

    private void SetupUi()
    {
        _ui = new CampaignUiController { Name = "CampaignUi" };
        AddChild(_ui);
        _ui.Initialize();

        _ui.ModeSelected += mode =>
        {
            _mode = mode switch
            {
                "BUILD" => BuildMode.Build,
                "PRIEST" => BuildMode.Priest,
                _ => BuildMode.Bridge,
            };
            _statusMessage = $"{mode} mode";
            UpdateGhostPreview();
            PushHudSnapshot();
        };

        _ui.SpawnGolemRequested += SpawnPlayerGolem;

        _ui.BridgeSlotSelected += slot =>
        {
            if (slot >= 0 && slot < _bridgeHand.Slots.Count)
            {
                _bridgeHand.SelectSlot(slot);
                _mode = BuildMode.Bridge;
                _statusMessage = $"Bridge slot {slot + 1}: {_bridgeHand.Slots[slot]}";
                UpdateGhostPreview();
                PushHudSnapshot();
            }
        };

        _ui.TurretSelected += kind =>
        {
            int idx = Array.IndexOf(AllTurretKinds, kind);
            if (idx >= 0)
            {
                _turretIndex = idx;
                _mode = BuildMode.Build;
                _statusMessage = $"Selected {kind}";
                UpdateGhostPreview();
                PushHudSnapshot();
            }
        };

        _ui.MissionStartRequested += missionId =>
        {
            CampaignMission? target = CampaignCatalog.GetById(missionId);
            if (target is not null)
            {
                StartPlayMission(target, showBriefing: true);
            }
        };

        _ui.SkirmishDemoRequested += () =>
        {
            if (_screenState != GameScreenState.Playing)
            {
                CampaignMission c1 = CampaignCatalog.GetById(3) ?? CampaignCatalog.All[0];
                StartPlayMission(c1, showBriefing: false);
            }
            TriggerSkirmishShowcase();
        };
        _ui.PauseMenuRequested += TogglePauseMenu;
        _ui.MinimapCameraJumpRequested += gridPos =>
        {
            _cameraTarget = new Vector3(gridPos.X, 0f, gridPos.Y);
            UpdateCameraTransform();
            RecordTutorialEvent(TutorialEvent.CameraMovedOrCentered);
        };
        _ui.CampaignMapClosed += () =>
        {
            if (_screenState == GameScreenState.MainMenu)
            {
                EnterMainMenu();
            }
            else if (_screenState == GameScreenState.Paused)
            {
                _menus?.ShowPauseMenu(_mission);
            }
        };
        _ui.RetryMissionRequested += () => StartPlayMission(_mission, showBriefing: false);
        _ui.NextMissionRequested += () =>
        {
            CampaignMission? next = CampaignCatalog.GetNext(_mission.Id);
            if (next is not null)
            {
                StartPlayMission(next, showBriefing: true);
            }
        };
    }

    private void LoadMission(CampaignMission mission, bool showBriefing = false)
    {
        _mission = mission;
        _missionEnded = false;
        _lastSacrificeLitRunes = 0;
        _matchStats.Reset();
        if (mission.Id != 99)
        {
            _activeDifficulty = AiDifficulty.HighPriest;
        }
        _tutorial = TutorialTracker.CreateForMission(mission.Id);
        _ui?.HideOutcomeModal();

        ClearDynamicNodes();

        CampaignMapSetup setup = mission.BuildMap();
        _grid = setup.Grid;
        _economy = new StormEconomy(startingPower: mission.PlayerStartPower);
        if (Math.Abs(mission.EnemyStartPower - mission.PlayerStartPower) > 0.01f)
        {
            _economy.TrySpend(EnemyOwnerId, (int)Math.Max(0, mission.PlayerStartPower - mission.EnemyStartPower));
            if (mission.EnemyStartPower > mission.PlayerStartPower)
            {
                _economy.AddPower(EnemyOwnerId, mission.EnemyStartPower - mission.PlayerStartPower);
            }
        }

        _bridgeHand = new BridgeHand(seed: 1997 + mission.Id * 31);
        _enemyAi = new EnemyAiController(mission.EnemyAi, seed: 1337 + mission.Id * 17, actionIntervalSeconds: 4.5f, difficulty: _activeDifficulty);
        _bridgeHp.Clear();
        _nextTurretId = 1;
        _nextUnitId = 1;
        _rotationTurns = 0;

        // Default selection to first unlocked turret
        if (mission.PlayerUnlockedTurrets.Count > 0)
        {
            int idx = Array.IndexOf(AllTurretKinds, mission.PlayerUnlockedTurrets[0]);
            if (idx >= 0)
            {
                _turretIndex = idx;
            }
        }

        RebuildAllTileVisuals();
        SyncAStarFromGrid();

        foreach ((GridCoord coord, int ownerId, TurretKind kind) in setup.StartingTurrets)
        {
            SpawnTurretVisual(coord, ownerId, kind);
        }

        _requiredBlockerSpawned = mission.RequireSunBlockerSurvival &&
                                  _turrets.Any(t => t.Instance.OwnerId == PlayerOwnerId && t.Instance.Spec.Kind == TurretKind.SunBlocker);

        // Spawn High Priests
        _playerPriest = SpawnHighPriest(PlayerOwnerId, setup.PlayerPriestStart, bobPhase: 0.4f);
        _enemyPriest = SpawnHighPriest(EnemyOwnerId, setup.EnemyPriestStart, bobPhase: 2.1f);

        // Spawn starter Golems near each Temple
        GridCoord? p1Temple = FindFirstTile(t => t.Kind == TileKind.Temple && t.OwnerId == PlayerOwnerId);
        if (p1Temple is GridCoord t1)
        {
            SpawnGolem(PlayerOwnerId, t1, bobPhase: 0f);
        }

        GridCoord? p2Temple = FindFirstTile(t => t.Kind == TileKind.Temple && t.OwnerId == EnemyOwnerId);
        if (p2Temple is GridCoord t2)
        {
            SpawnGolem(EnemyOwnerId, t2, bobPhase: 3.0f);
        }

        SpawnAtmosphericBalloons();

        // Pick a sensible initial camera focus & valid bridge anchor
        _cameraTarget = ComputeMapCenter();
        _cameraDistance = 18.5f;
        UpdateCameraTransform();
        _hoverAnchor = FindDefaultHoverAnchor();

        _mode = BuildMode.Bridge;
        _statusMessage = $"[{mission.Code}] {mission.Title}";
        UpdateGhostPreview();
        PushHudSnapshot();

        if (showBriefing)
        {
            _menus?.UpdateTutorial(null);
            _menus?.ShowMissionBriefing(mission, hasTutorial: _tutorial.IsActive);
        }
        else if (_screenState == GameScreenState.Playing)
        {
            _menus?.HideMissionBriefing();
            _menus?.UpdateTutorial(_tutorial);
        }
    }

    private void ClearDynamicNodes()
    {
        foreach (Node3D n in _tileVisuals.Values)
        {
            n.QueueFree();
        }
        _tileVisuals.Clear();

        foreach (UnitVisualState u in _units)
        {
            u.Node.QueueFree();
        }
        _units.Clear();
        _playerPriest = null;
        _enemyPriest = null;

        foreach (TurretVisualState t in _turrets)
        {
            t.Node.QueueFree();
        }
        _turrets.Clear();

        foreach (FlyingWhirligig w in _whirligigs)
        {
            w.Node.QueueFree();
        }
        _whirligigs.Clear();

        foreach (Node3D b in _balloons)
        {
            b.QueueFree();
        }
        _balloons.Clear();

        foreach (ActiveLightningArc a in _lightningArcs)
        {
            a.Node.QueueFree();
        }
        _lightningArcs.Clear();

        foreach (ActiveProjectile p in _projectiles)
        {
            p.Node.QueueFree();
        }
        _projectiles.Clear();
        _minimapPings.Clear();

        if (_activeSacrifice is not null)
        {
            _activeSacrifice.Beam.QueueFree();
            _activeSacrifice = null;
        }

        if (_priestTargetMarker is not null)
        {
            _priestTargetMarker.Visible = false;
        }
    }

    private GridCoord? FindFirstTile(Func<GridTile, bool> predicate)
    {
        foreach (KeyValuePair<GridCoord, GridTile> pair in _grid.Tiles)
        {
            if (predicate(pair.Value))
            {
                return pair.Key;
            }
        }
        return null;
    }

    private Vector3 ComputeMapCenter()
    {
        if (_grid.Tiles.Count == 0)
        {
            return Vector3.Zero;
        }

        float sumX = 0f;
        float sumZ = 0f;
        foreach (GridCoord c in _grid.Tiles.Keys)
        {
            sumX += c.X;
            sumZ += c.Y;
        }

        return new Vector3(sumX / _grid.Tiles.Count, 0f, sumZ / _grid.Tiles.Count);
    }

    private GridCoord FindDefaultHoverAnchor()
    {
        BridgePiece piece = CurrentBridgePiece;
        for (int x = -3; x <= 3; x++)
        {
            for (int y = -3; y <= 3; y++)
            {
                GridCoord candidate = new(x, y);
                if (BridgePlacementValidator.Validate(_grid, piece, candidate, PlayerOwnerId).IsValid)
                {
                    return candidate;
                }
            }
        }
        return new GridCoord(0, 0);
    }

    public override void _PhysicsProcess(double delta)
    {
        if (_screenState != GameScreenState.Playing ||
            _ui?.IsCampaignMapOpen == true ||
            _menus?.IsBlockingGameplayInput == true)
        {
            return;
        }

        _simAccumulator += (float)delta;
        if (_simAccumulator >= SimTickSeconds)
        {
            while (_simAccumulator >= SimTickSeconds)
            {
                StepSimulation(SimTickSeconds);
                _simAccumulator -= SimTickSeconds;
            }
            PushHudSnapshot();
        }
    }

    public override void _Process(double delta)
    {
        float dt = (float)delta;
        _visualTime += dt;

        if (_screenState == GameScreenState.MainMenu)
        {
            // Gently orbit around the live 3D floating islands behind the Main Menu
            _cameraYawDeg = 45.0f + Mathf.Sin(_visualTime * 0.14f) * 26.0f;
            _cameraDistance = 17.0f;
            UpdateCameraTransform();
            UpdateWhirligigsAndBalloons(dt);
            return;
        }

        if (_screenState == GameScreenState.Paused || _menus?.IsBlockingGameplayInput == true)
        {
            return;
        }

        UpdateCameraPan(dt);
        UpdateUnitMovement(dt);
        UpdateTurretAiming(dt);
        UpdateTurretAnimations(dt);
        UpdateWhirligigsAndBalloons(dt);
        UpdateLightningArcs(dt);
        UpdateProjectiles(dt);
        UpdateMinimapPings(dt);
    }

    public override void _UnhandledInput(InputEvent @event)
    {
        switch (@event)
        {
            case InputEventKey key when key.Pressed && !key.Echo && key.Keycode == Key.Escape:
                if (_menus?.IsOptionsOpen == true)
                {
                    _menus.HideOptions();
                }
                else if (_menus?.IsSkirmishSetupOpen == true)
                {
                    _menus.HideSkirmishSetup();
                    _menus.ShowMainMenu(
                        FindNextCampaignMission(),
                        _ui?.CompletedMissionIds.Count ?? 0,
                        CampaignCatalog.All.Count,
                        (_ui?.CompletedMissionIds.Contains(1) == true) && (_ui?.CompletedMissionIds.Contains(2) == true));
                }
                else if (_ui?.IsCampaignMapOpen == true)
                {
                    _ui.SetCampaignMapVisible(false);
                }
                else if (_menus?.IsBriefingOpen == true)
                {
                    _menus.HideMissionBriefing();
                    _screenState = GameScreenState.Playing;
                    _menus.UpdateTutorial(_tutorial);
                }
                else if (_screenState != GameScreenState.MainMenu)
                {
                    TogglePauseMenu();
                }
                return;

            case InputEventKey key when key.Pressed && !key.Echo && key.Keycode == Key.Space && _menus?.IsBriefingOpen == true:
                _menus.HideMissionBriefing();
                _screenState = GameScreenState.Playing;
                _menus.UpdateTutorial(_tutorial);
                _audio?.PlaySfx("sfx_ui_click", -3f, pitchJitter: false);
                return;

            case InputEventKey key when key.Pressed && !key.Echo && key.Keycode == Key.M && _screenState != GameScreenState.MainMenu && _menus?.IsOptionsOpen != true && _menus?.IsBriefingOpen != true && _menus?.IsSkirmishSetupOpen != true:
                _ui?.ToggleCampaignMap();
                return;

            case InputEventMouseMotion motion:
                if (_screenState != GameScreenState.Playing || _ui?.IsCampaignMapOpen == true || _menus?.IsBlockingGameplayInput == true)
                {
                    return;
                }
                if (_isDragPanning || _rmbPressed)
                {
                    Vector2 delta = motion.Position - _lastDragPos;
                    _lastDragPos = motion.Position;
                    if (_rmbPressed)
                    {
                        _rmbDragDistance += delta.Length();
                    }
                    if (_isDragPanning || _rmbDragDistance >= 6.0f)
                    {
                        float panScale = _cameraDistance * 0.0014f;
                        Vector3 right = new(Mathf.Cos(Mathf.DegToRad(_cameraYawDeg)), 0f, -Mathf.Sin(Mathf.DegToRad(_cameraYawDeg)));
                        Vector3 forward = new(-Mathf.Sin(Mathf.DegToRad(_cameraYawDeg)), 0f, -Mathf.Cos(Mathf.DegToRad(_cameraYawDeg)));
                        _cameraTarget += (-right * delta.X + forward * delta.Y) * panScale;
                        UpdateCameraTransform();
                        RecordTutorialEvent(TutorialEvent.CameraMovedOrCentered);
                        return;
                    }
                }
                if (TryRaycastGridCoord(motion.Position, out GridCoord coord) && coord != _hoverAnchor)
                {
                    _hoverAnchor = coord;
                    UpdateGhostPreview();
                    PushHudSnapshot();
                }
                break;

            case InputEventMouseButton button:
                if (_screenState != GameScreenState.Playing || _ui?.IsCampaignMapOpen == true || _menus?.IsBlockingGameplayInput == true)
                {
                    _isDragPanning = false;
                    _rmbPressed = false;
                    return;
                }
                if (button.ButtonIndex == MouseButton.Middle)
                {
                    _isDragPanning = button.Pressed;
                    _lastDragPos = button.Position;
                }
                else if (button.ButtonIndex == MouseButton.Right)
                {
                    if (button.Pressed)
                    {
                        _rmbPressed = true;
                        _rmbDownPos = button.Position;
                        _lastDragPos = button.Position;
                        _rmbDragDistance = 0f;
                    }
                    else
                    {
                        bool wasQuickClick = _rmbPressed && _rmbDragDistance < 6.0f;
                        _rmbPressed = false;
                        if (wasQuickClick && _mode == BuildMode.Bridge)
                        {
                            RotateBridgePiece();
                        }
                    }
                }
                else if (button.Pressed && button.ButtonIndex == MouseButton.Left)
                {
                    HandlePrimaryClick();
                }
                else if (button.Pressed && button.ButtonIndex == MouseButton.WheelUp)
                {
                    _cameraDistance = Mathf.Clamp(_cameraDistance - 1.5f, 8.0f, 38.0f);
                    UpdateCameraTransform();
                }
                else if (button.Pressed && button.ButtonIndex == MouseButton.WheelDown)
                {
                    _cameraDistance = Mathf.Clamp(_cameraDistance + 1.5f, 8.0f, 38.0f);
                    UpdateCameraTransform();
                }
                break;

            case InputEventKey key when key.Pressed && !key.Echo:
                if (_screenState != GameScreenState.Playing || _ui?.IsCampaignMapOpen == true || _menus?.IsBlockingGameplayInput == true)
                {
                    return;
                }
                HandleKeyPress(key.Keycode);
                break;
        }
    }

    private void StepSimulation(float dt)
    {
        if (_missionEnded)
        {
            return;
        }

        _matchStats.ElapsedSeconds += dt;
        float p1Before = _economy.GetPower(PlayerOwnerId);
        float p2Before = _economy.GetPower(EnemyOwnerId);
        _economy.Tick(_grid, dt);

        // Sun Workshop passive Storm Power generation (+2.5 SP/s per living owned Workshop)
        int p1Workshops = CountOwnedWorkshops(PlayerOwnerId);
        int p2Workshops = CountOwnedWorkshops(EnemyOwnerId);
        if (p1Workshops > 0)
        {
            _economy.AddPower(PlayerOwnerId, p1Workshops * TurretCatalog.WorkshopPowerPerSecond * dt);
        }
        if (p2Workshops > 0)
        {
            _economy.AddPower(EnemyOwnerId, p2Workshops * TurretCatalog.WorkshopPowerPerSecond * dt);
        }

        float p1Gained = MathF.Max(0f, _economy.GetPower(PlayerOwnerId) - p1Before);
        _matchStats.StormPowerHarvested += p1Gained;

        // Apply AI difficulty income multiplier bonus/penalty delta
        float p2BaseGain = MathF.Max(0f, _economy.GetPower(EnemyOwnerId) - p2Before);
        float diffMult = _activeDifficulty.GetIncomeMultiplier();
        if (p2BaseGain > 0f && MathF.Abs(diffMult - 1.0f) > 0.01f)
        {
            float adj = p2BaseGain * (diffMult - 1.0f);
            if (adj > 0f)
            {
                _economy.AddPower(EnemyOwnerId, adj);
            }
            else if (-adj >= 1f)
            {
                _economy.TrySpend(EnemyOwnerId, (int)(-adj));
            }
        }

        // Enemy AI
        List<TurretInstance> turretInstances = _turrets.Select(t => t.Instance).ToList();
        HashSet<int> knownTurretIds = turretInstances.Select(t => t.Id).ToHashSet();
        AiActionResult aiAction = _enemyAi.Tick(
            dt,
            _grid,
            _economy,
            turretInstances,
            EnemyOwnerId,
            PlayerOwnerId,
            _mission.EnemyAllowedTurrets);

        if (aiAction.PlacedBridge)
        {
            RebuildMissingTileVisuals();
            SyncAStarFromGrid();
        }
        if (aiAction.PlacedTurret)
        {
            foreach (TurretInstance added in turretInstances)
            {
                if (!knownTurretIds.Contains(added.Id))
                {
                    SpawnTurretVisual(added.Coord, added.OwnerId, added.Spec.Kind);
                }
            }
        }

        // Harvesters / Golems
        foreach (UnitVisualState unit in _units)
        {
            if (unit.Harvester is not HarvesterUnit harvester)
            {
                continue;
            }

            // If enemy priest is stunned and friendly Altar exists, carry them!
            if (harvester.OwnerId == PlayerOwnerId && _enemyPriest?.Priest is { State: PriestState.Stunned } stunned)
            {
                GridCoord? altarCoord = FindPlayerAltarCoord();
                if (altarCoord is GridCoord altar)
                {
                    unit.CarryingPriest = stunned;
                    stunned.BeginCarry(harvester.Id);
                    unit.LastTarget = altar;
                    AssignUnitPath(unit, altar);
                    _statusMessage = "Golem carrying stunned Priest to Altar!";
                    continue;
                }
            }

            if (unit.CarryingPriest is HighPriestUnit carried)
            {
                carried.Position = unit.CurrentCell;
                if (_enemyPriest is not null)
                {
                    _enemyPriest.Node.Position = unit.Node.Position + new Vector3(0f, 0.72f, 0f);
                }

                GridCoord? altarCoord = FindPlayerAltarCoord();
                if (altarCoord is GridCoord altar && unit.CurrentCell == altar && unit.Waypoints.Count == 0)
                {
                    unit.CarryingPriest = null;
                    StartSacrificeRitual(carried, PlayerOwnerId, altar);
                }
                continue;
            }

            bool atTarget = harvester.TargetCoord is GridCoord target &&
                            harvester.Position == target &&
                            unit.Waypoints.Count == 0;

            float deposited = harvester.AdvanceWork(dt, atTarget, _grid, _economy);
            if (deposited > 0f && harvester.OwnerId == PlayerOwnerId)
            {
                _matchStats.StormPowerHarvested += deposited;
                _statusMessage = $"Golem deposited {deposited:0} Storm Power";
            }

            harvester.TickStatusEffects(dt);
            if (harvester.TargetCoord != unit.LastTarget)
            {
                unit.LastTarget = harvester.TargetCoord;
                AssignUnitPath(unit, harvester.TargetCoord);
            }
        }

        foreach (UnitVisualState unit in _units)
        {
            unit.Priest?.TickStatusEffects(dt);
        }

        // Turret combat + Rain Tower self-regen + Frost slow + Sun Blocker interception
        List<TurretVisualState> destroyedNow = new();
        List<TurretInstance> allInstancesForSim = _turrets.Select(t => t.Instance).ToList();
        foreach (TurretVisualState turret in _turrets)
        {
            if (turret.Instance.IsDestroyed)
            {
                continue;
            }

            turret.Instance.TickStatusEffects(dt);

            if (turret.Instance.Spec.RegenPerSecond > 0f)
            {
                turret.Instance.Heal(turret.Instance.Spec.RegenPerSecond * dt);
            }

            if (!turret.Instance.Spec.CanAttack)
            {
                continue;
            }

            (GridCoord? targetCoord, Node3D? targetNode, TurretVisualState? targetTurret, UnitVisualState? targetUnit) =
                FindNearestEnemyTarget(turret.Instance, allInstancesForSim);

            turret.TargetCoord = targetCoord;
            turret.TargetNode = targetNode;

            TurretTickResult tick = turret.Instance.StateMachine.Tick(dt * turret.Instance.EffectiveTickScale, targetCoord is not null);
            if (tick.DidFire && targetCoord is GridCoord hitCoord)
            {
                TurretKind kind = turret.Instance.Spec.Kind;
                GridCoord finalHitCoord = hitCoord;
                TurretVisualState? finalTargetTurret = targetTurret;
                UnitVisualState? finalTargetUnit = targetUnit;

                // Check Sun Blocker directional interception on Sun/Thunder attacks
                int defenderOwnerId = turret.Instance.OwnerId == PlayerOwnerId ? EnemyOwnerId : PlayerOwnerId;
                if (CombatSystem.CanBeInterceptedBySunBlocker(kind))
                {
                    TurretInstance? blocker = CombatSystem.FindInterceptingSunBlocker(
                        turret.Instance.Coord, hitCoord, defenderOwnerId, allInstancesForSim);
                    if (blocker is not null)
                    {
                        finalHitCoord = blocker.Coord;
                        finalTargetTurret = _turrets.FirstOrDefault(t => t.Instance.Id == blocker.Id);
                        finalTargetUnit = null;
                        _matchStats.ShotsBlockedBySunBlocker++;
                        if (_effectsRoot is not null)
                        {
                            StormVfxController.SpawnShieldDeflectRing(_effectsRoot, new Vector3(blocker.Coord.X, 0f, blocker.Coord.Y));
                        }
                        AddMinimapPing(blocker.Coord, new Color(1.0f, 0.86f, 0.25f));
                        _statusMessage = blocker.OwnerId == PlayerOwnerId
                            ? "Sun Blocker intercepted incoming shot!"
                            : "Enemy Sun Blocker deflected our attack!";
                    }
                }

                // Visual kickback recoil & distinct projectile/beam per turret kind
                turret.RecoilOffset = kind is TurretKind.Cannon or TurretKind.ThunderCannon or TurretKind.Crossbow or TurretKind.DiscThrower ? 0.14f : 0f;
                SpawnWeaponEffect(turret.Instance.Coord, finalHitCoord, kind, turret.Instance.OwnerId);
                _audio?.PlaySfx("sfx_cannon_fire", volumeDbOffset: -5.5f);

                if (finalTargetTurret is not null)
                {
                    finalTargetTurret.Instance.ApplyDamage(turret.Instance.Spec.Damage);
                    if (kind == TurretKind.RainTower)
                    {
                        finalTargetTurret.Instance.ApplyFrostSlow(3.0f);
                        if (_effectsRoot is not null)
                        {
                            StormVfxController.SpawnFrostBurst(_effectsRoot, new Vector3(finalHitCoord.X, 0f, finalHitCoord.Y));
                        }
                    }
                    _audio?.PlaySfx("sfx_turret_hit", volumeDbOffset: -7.5f);
                    if (finalTargetTurret.Instance.IsDestroyed)
                    {
                        destroyedNow.Add(finalTargetTurret);
                    }
                }
                else if (finalTargetUnit?.Priest is HighPriestUnit hitPriest && hitPriest.State == PriestState.Active)
                {
                    hitPriest.ApplyDamage(turret.Instance.Spec.Damage);
                    if (kind == TurretKind.RainTower)
                    {
                        hitPriest.ApplyFrostSlow(3.0f);
                        if (_effectsRoot is not null)
                        {
                            StormVfxController.SpawnFrostBurst(_effectsRoot, new Vector3(finalHitCoord.X, 0f, finalHitCoord.Y));
                        }
                    }
                    _audio?.PlaySfx("sfx_turret_hit", volumeDbOffset: -7.5f);
                    if (hitPriest.State == PriestState.Stunned)
                    {
                        AddStunRing(finalTargetUnit);
                        _audio?.PlaySfx("sfx_priest_stun", volumeDbOffset: -2f);
                        AddMinimapPing(hitPriest.Position, new Color(1.0f, 0.90f, 0.30f));
                        if (hitPriest.OwnerId == EnemyOwnerId)
                        {
                            RecordTutorialEvent(TutorialEvent.EnemyPriestStunned);
                        }
                        _statusMessage = hitPriest.OwnerId == EnemyOwnerId
                            ? "Enemy High Priest STUNNED! Golem moving to capture!"
                            : "Your High Priest was stunned!";
                    }
                }
                else if (finalTargetUnit?.Harvester is HarvesterUnit hitGolem && kind == TurretKind.RainTower)
                {
                    hitGolem.ApplyFrostSlow(3.0f);
                    if (_effectsRoot is not null)
                    {
                        StormVfxController.SpawnFrostBurst(_effectsRoot, new Vector3(finalHitCoord.X, 0f, finalHitCoord.Y));
                    }
                    _audio?.PlaySfx("sfx_turret_hit", volumeDbOffset: -7.5f);
                }
                else if (_grid.TryGetTile(finalHitCoord, out GridTile? hitTile) &&
                         hitTile is not null &&
                         hitTile.Kind == TileKind.Bridge &&
                         hitTile.OwnerId != 0 &&
                         hitTile.OwnerId != turret.Instance.OwnerId)
                {
                    _audio?.PlaySfx("sfx_turret_hit", volumeDbOffset: -7.5f);
                    List<TurretInstance> allInstances = _turrets.Select(t => t.Instance).ToList();
                    if (CombatSystem.DamageBridge(_grid, _bridgeHp, finalHitCoord, turret.Instance.Spec.Damage, allInstances, out CollapseResult collapse))
                    {
                        _matchStats.BridgesSevered++;
                        _matchStats.CascadesCollapsed += collapse.CollapsedBridges.Count;
                        AddMinimapPing(finalHitCoord, new Color(1.0f, 0.38f, 0.22f));
                        RemoveBridgeVisualWithSparks(finalHitCoord);
                        foreach (GridCoord collapsedCoord in collapse.CollapsedBridges)
                        {
                            RemoveBridgeVisualWithSparks(collapsedCoord);
                        }

                        foreach (int destroyedId in collapse.DestroyedTurretIds)
                        {
                            TurretVisualState? doomed = _turrets.FirstOrDefault(t => t.Instance.Id == destroyedId);
                            if (doomed is not null && !destroyedNow.Contains(doomed))
                            {
                                destroyedNow.Add(doomed);
                            }
                        }

                        _audio?.PlaySfx("sfx_bridge_collapse", volumeDbOffset: -2.5f);
                        SyncAStarFromGrid();
                        _statusMessage = collapse.CollapsedBridges.Count > 0
                            ? $"Bridge severed! {collapse.CollapsedBridges.Count} disconnected tiles collapsed"
                            : "Bridge segment destroyed!";
                    }
                }
            }
        }

        foreach (TurretVisualState dtTurret in destroyedNow)
        {
            _matchStats.TurretsDestroyed++;
            AddMinimapPing(dtTurret.Instance.Coord, new Color(1.0f, 0.42f, 0.16f));
            if (_effectsRoot is not null)
            {
                StormVfxController.SpawnCollapseDebris(_effectsRoot, new Vector3(dtTurret.Instance.Coord.X, 0.35f, dtTurret.Instance.Coord.Y), new Color(0.76f, 0.64f, 0.48f));
            }
            dtTurret.Node.QueueFree();
            _turrets.Remove(dtTurret);
        }

        // Advance active 5-Rune Sacrifice Ritual
        if (_activeSacrifice is not null)
        {
            bool completed = _activeSacrifice.Ritual.Tick(dt);
            if (_activeSacrifice.Ritual.LitRunes > _lastSacrificeLitRunes)
            {
                _lastSacrificeLitRunes = _activeSacrifice.Ritual.LitRunes;
                _audio?.PlaySfx("sfx_sacrifice_rune", volumeDbOffset: -1.5f, pitchJitter: false);
            }
            _activeSacrifice.Material.SetShaderParameter("progress", Math.Max(0.25f, _activeSacrifice.Ritual.OverallProgress));
            if (completed)
            {
                RecordTutorialEvent(TutorialEvent.SacrificeCompleted);
                CompleteMissionVictory();
            }
        }

        EvaluateMissionOutcome();
    }

    private void RebuildMissingTileVisuals()
    {
        foreach (KeyValuePair<GridCoord, GridTile> pair in _grid.Tiles)
        {
            if (!_tileVisuals.ContainsKey(pair.Key))
            {
                SpawnTileVisual(pair.Key, pair.Value);
            }
        }
    }

    private void RemoveBridgeVisualWithSparks(GridCoord coord)
    {
        if (_effectsRoot is not null)
        {
            StormVfxController.SpawnCollapseDebris(_effectsRoot, new Vector3(coord.X, 0.12f, coord.Y), new Color(0.79f, 0.67f, 0.50f));
        }
        if (_tileVisuals.Remove(coord, out Node3D? visual))
        {
            visual.QueueFree();
        }
    }

    private (GridCoord? Coord, Node3D? Node, TurretVisualState? Turret, UnitVisualState? Unit) FindNearestEnemyTarget(
        TurretInstance turret,
        IReadOnlyList<TurretInstance> allInstances)
    {
        float maxRangeSq = turret.Spec.RangeTiles * turret.Spec.RangeTiles;
        GridCoord? bestCoord = null;
        Node3D? bestNode = null;
        TurretVisualState? bestTurret = null;
        UnitVisualState? bestUnit = null;
        float bestDistSq = float.MaxValue;

        foreach (TurretVisualState other in _turrets)
        {
            if (other.Instance.IsDestroyed || other.Instance.OwnerId == turret.OwnerId)
            {
                continue;
            }
            float dx = other.Instance.Coord.X - turret.Coord.X;
            float dy = other.Instance.Coord.Y - turret.Coord.Y;
            float d2 = dx * dx + dy * dy;
            if (d2 <= maxRangeSq && d2 < bestDistSq)
            {
                bestDistSq = d2;
                bestCoord = other.Instance.Coord;
                bestNode = other.Node;
                bestTurret = other;
                bestUnit = null;
            }
        }

        foreach (UnitVisualState unit in _units)
        {
            int owner = unit.Harvester?.OwnerId ?? unit.Priest?.OwnerId ?? 0;
            if (owner == 0 || owner == turret.OwnerId)
            {
                continue;
            }
            if (unit.Priest is { State: PriestState.Sacrificed or PriestState.OnAltar or PriestState.Carried })
            {
                continue;
            }

            float dx = unit.CurrentCell.X - turret.Coord.X;
            float dy = unit.CurrentCell.Y - turret.Coord.Y;
            float d2 = dx * dx + dy * dy;
            if (d2 <= maxRangeSq && d2 < bestDistSq)
            {
                bestDistSq = d2;
                bestCoord = unit.CurrentCell;
                bestNode = unit.Node;
                bestTurret = null;
                bestUnit = unit;
            }
        }

        if (bestCoord is null)
        {
            int enemyOwner = turret.OwnerId == PlayerOwnerId ? EnemyOwnerId : PlayerOwnerId;
            GridCoord? leverageBridge = CombatSystem.FindHighestValueBridgeTarget(
                _grid, allInstances, turret.Coord, turret.Spec.RangeTiles, enemyOwner);
            if (leverageBridge is GridCoord bridgeCoord)
            {
                bestCoord = bridgeCoord;
                bestNode = _tileVisuals.GetValueOrDefault(bridgeCoord);
            }
        }

        return (bestCoord, bestNode, bestTurret, bestUnit);
    }

    private GridCoord? FindPlayerAltarCoord() =>
        _turrets.FirstOrDefault(t => !t.Instance.IsDestroyed && t.Instance.OwnerId == PlayerOwnerId && t.Instance.Spec.Kind == TurretKind.Altar)?.Instance.Coord;

    private void StartSacrificeRitual(HighPriestUnit target, int initiatorOwnerId, GridCoord altarCoord)
    {
        if (_activeSacrifice is not null || _effectsRoot is null || _sacrificeShader is null)
        {
            return;
        }

        target.PlaceOnAltar(altarCoord);
        if (_enemyPriest is not null)
        {
            _enemyPriest.Node.Position = new Vector3(altarCoord.X, 0.52f, altarCoord.Y);
        }

        ShaderMaterial mat = new() { Shader = _sacrificeShader };
        mat.SetShaderParameter("progress", 0.35f);

        MeshInstance3D beam = new()
        {
            Name = "SacrificeVortex",
            Mesh = new CylinderMesh
            {
                TopRadius = 0.72f,
                BottomRadius = 0.58f,
                Height = 6.2f,
                RadialSegments = 24,
                CapTop = false,
                CapBottom = false,
            },
            MaterialOverride = mat,
            Position = new Vector3(altarCoord.X, 3.1f, altarCoord.Y),
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
        };
        _effectsRoot.AddChild(beam);

        _activeSacrifice = new ActiveSacrificeVisual
        {
            Ritual = new SacrificeRitual(target, initiatorOwnerId, altarCoord, secondsPerRune: 1.8f),
            Beam = beam,
            Material = mat,
        };

        _statusMessage = "5-Rune Sacrifice Ritual begun!";
    }

    private void EvaluateMissionOutcome()
    {
        if (_missionEnded)
        {
            return;
        }

        if (_mission.TargetStormPowerGoal > 0 && _economy.GetPower(PlayerOwnerId) >= _mission.TargetStormPowerGoal)
        {
            RecordTutorialEvent(TutorialEvent.StormPowerGoalReached);
            CompleteMissionVictory();
            return;
        }

        if (_enemyPriest?.Priest is { State: PriestState.Sacrificed })
        {
            RecordTutorialEvent(TutorialEvent.SacrificeCompleted);
            CompleteMissionVictory();
            return;
        }

        if (_requiredBlockerSpawned &&
            !_turrets.Any(t => !t.Instance.IsDestroyed && t.Instance.OwnerId == PlayerOwnerId && t.Instance.Spec.Kind == TurretKind.SunBlocker))
        {
            _missionEnded = true;
            _audio?.PlaySfx("sfx_defeat_toll", volumeDbOffset: -1f, pitchJitter: false);
            _ui?.ShowDefeat(_mission, "Your vital Sun Blocker barricade was destroyed!", _matchStats);
            return;
        }

        if (_playerPriest?.Priest is { State: PriestState.Sacrificed })
        {
            _missionEnded = true;
            _audio?.PlaySfx("sfx_defeat_toll", volumeDbOffset: -1f, pitchJitter: false);
            _ui?.ShowDefeat(_mission, "Your High Priest was sacrificed to the Furies!", _matchStats);
        }
    }

    private void CompleteMissionVictory()
    {
        if (_missionEnded)
        {
            return;
        }
        _missionEnded = true;
        if (_enemyPriest?.Priest is { State: PriestState.Sacrificed })
        {
            _matchStats.PriestsSacrificed++;
        }
        _audio?.PlaySfx("sfx_victory_fanfare", volumeDbOffset: -1f, pitchJitter: false);
        _ui?.MarkMissionCompleted(_mission.Id);
        _ui?.ShowVictory(_mission, _matchStats);
        _statusMessage = $"Victory! Completed {_mission.Code}: {_mission.Title}";
    }

    private void AddStunRing(UnitVisualState unit)
    {
        if (unit.StunRing is not null)
        {
            return;
        }
        MeshInstance3D ring = new()
        {
            Mesh = new TorusMesh { InnerRadius = 0.25f, OuterRadius = 0.34f, Rings = 16, RingSegments = 8 },
            MaterialOverride = new StandardMaterial3D
            {
                AlbedoColor = new Color(1.0f, 0.85f, 0.25f),
                EmissionEnabled = true,
                Emission = new Color(1.0f, 0.85f, 0.25f),
                EmissionEnergyMultiplier = 2.0f,
            },
            Position = new Vector3(0f, 1.05f, 0f),
        };
        unit.Node.AddChild(ring);
        unit.StunRing = ring;
    }

    private void UpdateCameraPan(float dt)
    {
        Vector3 pan = Vector3.Zero;
        if (Input.IsKeyPressed(Key.W) || Input.IsKeyPressed(Key.Up))
        {
            pan += new Vector3(-1f, 0f, -1f);
        }
        if (Input.IsKeyPressed(Key.S) || Input.IsKeyPressed(Key.Down))
        {
            pan += new Vector3(1f, 0f, 1f);
        }
        if (Input.IsKeyPressed(Key.A) || Input.IsKeyPressed(Key.Left))
        {
            pan += new Vector3(-1f, 0f, 1f);
        }
        if (Input.IsKeyPressed(Key.D) || Input.IsKeyPressed(Key.Right))
        {
            pan += new Vector3(1f, 0f, -1f);
        }

        if (pan.LengthSquared() > 0.001f)
        {
            _cameraTarget += pan.Normalized() * (11.0f * dt);
            UpdateCameraTransform();
            RecordTutorialEvent(TutorialEvent.CameraMovedOrCentered);
        }
    }

    private void UpdateUnitMovement(float dt)
    {
        foreach (UnitVisualState unit in _units)
        {
            if (unit.Priest is { State: PriestState.Carried or PriestState.OnAltar or PriestState.Sacrificed })
            {
                continue;
            }

            if (unit.Waypoints.Count > 0)
            {
                Vector3 next = unit.Waypoints[0];
                Vector3 current = unit.Node.Position;
                Vector3 toNext = new(next.X - current.X, 0f, next.Z - current.Z);
                float dist = toNext.Length();

                if (dist <= UnitMoveSpeed * dt)
                {
                    unit.Node.Position = new Vector3(next.X, 0f, next.Z);
                    unit.CurrentCell = new GridCoord(Mathf.RoundToInt(next.X), Mathf.RoundToInt(next.Z));
                    if (unit.Harvester is not null)
                    {
                        unit.Harvester.Position = unit.CurrentCell;
                    }
                    if (unit.Priest is not null)
                    {
                        unit.Priest.Position = unit.CurrentCell;
                    }
                    unit.Waypoints.RemoveAt(0);
                }
                else
                {
                    Vector3 dir = toNext / dist;
                    float speedMult = unit.Harvester?.MoveSpeedMultiplier ?? unit.Priest?.MoveSpeedMultiplier ?? 1.0f;
                    unit.Node.Position = new Vector3(
                        current.X + dir.X * UnitMoveSpeed * speedMult * dt,
                        0f,
                        current.Z + dir.Z * UnitMoveSpeed * speedMult * dt);
                    float targetYaw = Mathf.Atan2(-dir.X, -dir.Z);
                    unit.Node.Rotation = new Vector3(0f, Mathf.LerpAngle(unit.Node.Rotation.Y, targetYaw, dt * 10f), 0f);
                }
            }
            else if (unit.Priest is not null && unit.Priest.Destination is GridCoord dest && unit.CurrentCell == dest)
            {
                unit.Priest.Destination = null;
                if (_priestTargetMarker is not null)
                {
                    _priestTargetMarker.Visible = false;
                }

                if (unit.Priest.TryConsecrateAtCurrentTile(_grid) && _grid.TryGetTile(dest, out GridTile? tile) && tile is not null)
                {
                    SpawnTileVisual(dest, tile);
                    SyncAStarFromGrid();
                    _audio?.PlaySfx("sfx_geyser_consecrate", volumeDbOffset: -2f, pitchJitter: false);
                    RecordTutorialEvent(TutorialEvent.GeyserConsecrated);
                    _statusMessage = $"Consecrated geyser at {dest}!";
                    PushHudSnapshot();
                }
            }

            float bob = unit.Harvester is not null ? 0.02f : 0.035f;
            Vector3 pos = unit.Node.Position;
            unit.Node.Position = new Vector3(pos.X, Mathf.Sin(_visualTime * 3.0f + unit.BobPhase) * bob + bob, pos.Z);
        }
    }

    private void UpdateTurretAiming(float dt)
    {
        foreach (TurretVisualState turret in _turrets)
        {
            if (turret.Instance.IsDestroyed || !turret.Instance.Spec.CanAttack || turret.TargetCoord is not GridCoord target)
            {
                continue;
            }
            if (turret.Instance.Spec.Kind is TurretKind.SunTower or TurretKind.RainTower or TurretKind.Whirlibase)
            {
                continue;
            }

            Vector3 dir = new(target.X - turret.Instance.Coord.X, 0f, target.Y - turret.Instance.Coord.Y);
            if (dir.LengthSquared() < 0.001f)
            {
                continue;
            }

            float targetYaw = Mathf.Atan2(-dir.X, -dir.Z);
            turret.Node.Rotation = new Vector3(0f, Mathf.LerpAngle(turret.Node.Rotation.Y, targetYaw, dt * 6f), 0f);
        }
    }

    private void UpdateTurretAnimations(float dt)
    {
        Vector3 camPos = _camera?.GlobalPosition ?? Vector3.Zero;
        foreach (TurretVisualState turret in _turrets)
        {
            if (turret.Instance.IsDestroyed)
            {
                continue;
            }

            // Recoil kickback spring along local +Z
            if (turret.ModelRoot is not null)
            {
                if (turret.RecoilOffset > 0.001f)
                {
                    turret.RecoilOffset = Mathf.Lerp(turret.RecoilOffset, 0f, dt * 11f);
                    turret.ModelRoot.Position = new Vector3(0f, 0f, turret.RecoilOffset);
                }
                else
                {
                    turret.ModelRoot.Position = Vector3.Zero;
                }

                // Ambient living motion on Wind Tower & Disc Thrower
                TurretKind k = turret.Instance.Spec.Kind;
                if (k == TurretKind.WindTower)
                {
                    turret.SpinAngle += dt * 0.45f * turret.Instance.EffectiveTickScale;
                    turret.ModelRoot.Rotation = new Vector3(0f, Mathf.Sin(turret.SpinAngle) * 0.22f, 0f);
                }
                else if (k == TurretKind.DiscThrower)
                {
                    turret.SpinAngle += dt * 1.4f * turret.Instance.EffectiveTickScale;
                    turret.ModelRoot.Rotation = new Vector3(0f, Mathf.Sin(turret.SpinAngle) * 0.14f, 0f);
                }
            }

            // Floating world-space HP bar (shown only when damaged)
            if (turret.HpBarRoot is not null && turret.HpFillMesh is not null && turret.HpFillMat is not null)
            {
                float ratio = Mathf.Clamp(turret.Instance.CurrentHp / MathF.Max(1f, turret.Instance.MaxHp), 0f, 1f);
                bool showBar = ratio < 0.995f;
                turret.HpBarRoot.Visible = showBar;
                if (showBar)
                {
                    turret.HpBarRoot.LookAt(camPos, Vector3.Up);
                    turret.HpFillMesh.Scale = new Vector3(MathF.Max(0.02f, ratio), 1f, 1f);
                    turret.HpFillMesh.Position = new Vector3((ratio - 1f) * 0.31f, 0f, 0.006f);
                    Color hpCol = ratio > 0.55f
                        ? new Color(0.28f, 0.90f, 0.42f)
                        : ratio > 0.28f
                            ? new Color(0.96f, 0.76f, 0.20f)
                            : new Color(0.96f, 0.28f, 0.22f);
                    turret.HpFillMat.AlbedoColor = hpCol;
                    turret.HpFillMat.Emission = hpCol;
                }
            }
        }
    }

    private void UpdateWhirligigsAndBalloons(float dt)
    {
        foreach (FlyingWhirligig w in _whirligigs)
        {
            w.OrbitAngle += dt * 1.15f;
            Vector3 pos = w.HomePos + new Vector3(
                Mathf.Cos(w.OrbitAngle) * w.OrbitRadius,
                1.15f + Mathf.Sin(_visualTime * 2.5f + w.OrbitAngle) * 0.14f,
                Mathf.Sin(w.OrbitAngle) * w.OrbitRadius);
            w.Node.Position = pos;
            w.Node.Rotation = new Vector3(0.08f, -w.OrbitAngle, 0.14f);
            if (w.RotorBlades is not null)
            {
                w.RotorBlades.RotateY(dt * 24.0f);
            }
            if (w.RotorHub is not null)
            {
                w.RotorHub.RotateY(dt * 24.0f);
            }
        }

        for (int i = 0; i < _balloons.Count; i++)
        {
            Vector3 p = _balloons[i].Position;
            p.Y += Mathf.Sin(_visualTime * 0.7f + i * 2.1f) * 0.12f * dt;
            _balloons[i].Position = p;
            _balloons[i].Rotation = new Vector3(0f, Mathf.Sin(_visualTime * 0.35f + i) * 0.18f, 0f);
        }
    }

    private void UpdateProjectiles(float dt)
    {
        for (int i = _projectiles.Count - 1; i >= 0; i--)
        {
            ActiveProjectile proj = _projectiles[i];
            proj.Elapsed += dt;
            float t = Mathf.Clamp(proj.Elapsed / proj.Duration, 0f, 1f);
            Vector3 pos = proj.StartPos.Lerp(proj.EndPos, t);
            pos.Y += Mathf.Sin(t * Mathf.Pi) * proj.ArcHeight;
            proj.Node.Position = pos;
            if (proj.SpinSpeed > 0f)
            {
                proj.Node.RotateY(proj.SpinSpeed * dt);
            }

            if (t >= 1f)
            {
                if (_effectsRoot is not null)
                {
                    StormVfxController.SpawnImpactSparks(_effectsRoot, proj.EndPos, proj.ImpactColor);
                }
                proj.Node.QueueFree();
                _projectiles.RemoveAt(i);
            }
        }
    }

    private void UpdateMinimapPings(float dt)
    {
        for (int i = _minimapPings.Count - 1; i >= 0; i--)
        {
            _minimapPings[i].Remaining -= dt;
            if (_minimapPings[i].Remaining <= 0f)
            {
                _minimapPings.RemoveAt(i);
            }
        }

        _minimapAccumulator += dt;
        if (_minimapAccumulator >= 0.10f)
        {
            _minimapAccumulator = 0f;
            PushMinimapSnapshot();
        }
    }

    private void AddMinimapPing(GridCoord coord, Color color, float duration = 1.4f)
    {
        if (_minimapPings.Count >= 16)
        {
            _minimapPings.RemoveAt(0);
        }
        _minimapPings.Add(new MinimapPingState
        {
            GridPos = new Vector2(coord.X, coord.Y),
            Color = color,
            Duration = duration,
            Remaining = duration,
        });
    }

    private void PushMinimapSnapshot()
    {
        if (_ui is null)
        {
            return;
        }

        List<MinimapTileEntry> tiles = new(_grid.Tiles.Count);
        foreach (KeyValuePair<GridCoord, GridTile> pair in _grid.Tiles)
        {
            tiles.Add(new MinimapTileEntry(pair.Key, pair.Value.Kind, pair.Value.OwnerId, pair.Value.Geyser));
        }

        List<MinimapUnitEntry> units = new(_units.Count);
        foreach (UnitVisualState u in _units)
        {
            int owner = u.Harvester?.OwnerId ?? u.Priest?.OwnerId ?? 0;
            bool isPriest = u.Priest is not null;
            bool isStunned = u.Priest is { State: PriestState.Stunned or PriestState.Carried or PriestState.OnAltar };
            units.Add(new MinimapUnitEntry(new Vector2(u.Node.Position.X, u.Node.Position.Z), owner, isPriest, isStunned));
        }

        List<MinimapPingEntry> pings = new(_minimapPings.Count);
        foreach (MinimapPingState p in _minimapPings)
        {
            pings.Add(new MinimapPingEntry(p.GridPos, p.Color, Mathf.Clamp(p.Remaining / p.Duration, 0f, 1f)));
        }

        _ui.UpdateMinimap(new MinimapSnapshot(
            Tiles: tiles,
            Units: units,
            Pings: pings,
            CameraGridCenter: new Vector2(_cameraTarget.X, _cameraTarget.Z),
            CameraZoomRadius: Mathf.Clamp(_cameraDistance * 0.25f, 2.0f, 7.5f)));
    }

    private void UpdateLightningArcs(float dt)
    {
        for (int i = _lightningArcs.Count - 1; i >= 0; i--)
        {
            _lightningArcs[i].RemainingSeconds -= dt;
            if (_lightningArcs[i].RemainingSeconds <= 0f)
            {
                _lightningArcs[i].Node.QueueFree();
                _lightningArcs.RemoveAt(i);
            }
        }
    }

    private void HandleKeyPress(Key keycode)
    {
        switch (keycode)
        {
            case Key.B:
                _mode = BuildMode.Bridge;
                _statusMessage = "Bridge mode";
                UpdateGhostPreview();
                PushHudSnapshot();
                break;

            case Key.T:
                _mode = BuildMode.Build;
                _statusMessage = $"Build mode ({CurrentTurretKind})";
                UpdateGhostPreview();
                PushHudSnapshot();
                break;

            case Key.P:
                _mode = BuildMode.Priest;
                _statusMessage = "Priest command mode";
                UpdateGhostPreview();
                PushHudSnapshot();
                break;

            case Key.G:
                SpawnPlayerGolem();
                break;

            case Key.K:
                TriggerSkirmishShowcase();
                break;

            case Key.F4:
                CenterCameraOnTemple();
                break;

            case Key.E:
                TryRepairBridgeAtHover();
                break;

            case Key.R:
                if (_mode == BuildMode.Bridge)
                {
                    RotateBridgePiece();
                }
                break;

            case Key.Tab:
                if (_mode == BuildMode.Bridge)
                {
                    _bridgeHand.SelectSlot((_bridgeHand.SelectedSlot + 1) % _bridgeHand.Slots.Count);
                    _statusMessage = $"Bridge slot {_bridgeHand.SelectedSlot + 1}: {CurrentBridgePiece.Kind}";
                }
                else if (_mode == BuildMode.Build && _mission.PlayerUnlockedTurrets.Count > 0)
                {
                    int curIdx = _mission.PlayerUnlockedTurrets.ToList().IndexOf(CurrentTurretKind);
                    TurretKind nextKind = _mission.PlayerUnlockedTurrets[(curIdx + 1) % _mission.PlayerUnlockedTurrets.Count];
                    _turretIndex = Array.IndexOf(AllTurretKinds, nextKind);
                    _statusMessage = $"Selected {nextKind}";
                }
                UpdateGhostPreview();
                PushHudSnapshot();
                break;

            case Key.Key1:
            case Key.Key2:
            case Key.Key3:
                int slotIdx = (int)(keycode - Key.Key1);
                if (_mode == BuildMode.Bridge)
                {
                    _bridgeHand.SelectSlot(slotIdx);
                    _statusMessage = $"Bridge slot {slotIdx + 1}: {CurrentBridgePiece.Kind}";
                    UpdateGhostPreview();
                    PushHudSnapshot();
                }
                break;
        }
    }

    private void HandlePrimaryClick()
    {
        switch (_mode)
        {
            case BuildMode.Bridge:
                TryPlaceCurrentBridge();
                break;
            case BuildMode.Build:
                TryPlaceCurrentTurret();
                break;
            case BuildMode.Priest:
                CommandHighPriest(_hoverAnchor);
                break;
        }
    }

    private void RotateBridgePiece()
    {
        _rotationTurns = (_rotationTurns + 1) % 4;
        _statusMessage = $"Rotated {_rotationTurns * 90}°";
        _audio?.PlaySfx("sfx_bridge_rotate", volumeDbOffset: -3f);
        RecordTutorialEvent(TutorialEvent.BridgeRotated);
        UpdateGhostPreview();
        PushHudSnapshot();
    }

    private void TryPlaceCurrentBridge()
    {
        BridgePiece piece = CurrentBridgePiece;
        BridgePlacementResult result = BridgePlacementValidator.TryPlace(
            _grid,
            piece,
            _hoverAnchor,
            PlayerOwnerId,
            _economy);

        _statusMessage = result.Reason;
        if (result.IsValid)
        {
            foreach (GridCoord cell in result.Cells)
            {
                if (_grid.TryGetTile(cell, out GridTile? tile) && tile is not null)
                {
                    _bridgeHp[cell] = CombatSystem.DefaultBridgeHp;
                    SpawnTileVisual(cell, tile);
                }
            }
            _bridgeHand.ConsumeSelectedAndDraw();
            _matchStats.BridgesPlaced += result.Cells.Count;
            SyncAStarFromGrid();
            _audio?.PlaySfx("sfx_bridge_place", volumeDbOffset: -1.5f);
            RecordTutorialEvent(TutorialEvent.BridgePlaced);
        }
        else
        {
            _audio?.PlaySfx("sfx_bridge_invalid", volumeDbOffset: -3f);
        }

        UpdateGhostPreview();
        PushHudSnapshot();
    }

    private void TryRepairBridgeAtHover()
    {
        if (CombatSystem.TryRepairBridge(_grid, _bridgeHp, _hoverAnchor, PlayerOwnerId, _economy, cost: BridgeRepairCost, healAmount: 30f))
        {
            if (_effectsRoot is not null)
            {
                StormVfxController.SpawnImpactSparks(_effectsRoot, new Vector3(_hoverAnchor.X, 0.35f, _hoverAnchor.Y), new Color(1.0f, 0.88f, 0.35f));
            }
            _audio?.PlaySfx("sfx_bridge_place", volumeDbOffset: -2f);
            _statusMessage = $"Repaired bridge at {_hoverAnchor} (-{BridgeRepairCost} SP)";
        }
        else
        {
            _statusMessage = "Hover a damaged friendly bridge to repair (10 SP)";
            _audio?.PlaySfx("sfx_bridge_invalid", volumeDbOffset: -4f);
        }
        PushHudSnapshot();
    }

    private void TryPlaceCurrentTurret()
    {
        if (!_mission.PlayerUnlockedTurrets.Contains(CurrentTurretKind))
        {
            _statusMessage = $"{CurrentTurretKind} locked in this mission";
            _audio?.PlaySfx("sfx_bridge_invalid", volumeDbOffset: -3f);
            PushHudSnapshot();
            return;
        }

        GridCoord[] existingCoords = _turrets.Select(t => t.Instance.Coord).ToArray();
        TurretPlacementResult result = TurretPlacementValidator.TryPlace(
            _grid,
            _hoverAnchor,
            PlayerOwnerId,
            CurrentTurretKind,
            existingCoords,
            _economy);

        _statusMessage = result.Reason;
        if (result.IsValid)
        {
            SpawnTurretVisual(_hoverAnchor, PlayerOwnerId, CurrentTurretKind);
            _matchStats.TurretsBuilt++;
            _audio?.PlaySfx("sfx_build_turret", volumeDbOffset: -1.5f);
            RecordTutorialEvent(TutorialEvent.TurretBuilt);
            if (CurrentTurretKind == TurretKind.Altar)
            {
                RecordTutorialEvent(TutorialEvent.AltarBuilt);
            }
        }
        else
        {
            _audio?.PlaySfx("sfx_bridge_invalid", volumeDbOffset: -3f);
        }

        UpdateGhostPreview();
        PushHudSnapshot();
    }

    private void SpawnTurretVisual(GridCoord coord, int ownerId, TurretKind kind)
    {
        if (_turretsRoot is null)
        {
            return;
        }

        TurretInstance instance = new(_nextTurretId++, ownerId, coord, kind);
        Node3D holder = new()
        {
            Name = $"Turret_{instance.Id}_{kind}",
            Position = new Vector3(coord.X, 0f, coord.Y),
        };

        Node3D? modelRoot = null;
        if (_turretScenes.TryGetValue(kind, out PackedScene? scene) && scene?.Instantiate() is Node3D model)
        {
            ApplyNetStormMaterials(model, kind);
            holder.AddChild(model);
            modelRoot = model;
        }

        AddFactionBaseRing(holder, ownerId, radius: 0.44f);

        // Floating world-space HP bar (hidden until damaged)
        Node3D hpBarRoot = new() { Name = "HpBar", Position = new Vector3(0f, 1.55f, 0f), Visible = false };
        StandardMaterial3D hpBgMat = new()
        {
            ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
            AlbedoColor = new Color(0.08f, 0.10f, 0.14f, 0.90f),
            Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
        };
        hpBarRoot.AddChild(new MeshInstance3D
        {
            Mesh = new QuadMesh { Size = new Vector2(0.68f, 0.10f) },
            MaterialOverride = hpBgMat,
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
        });
        StandardMaterial3D hpFillMat = new()
        {
            ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
            AlbedoColor = new Color(0.28f, 0.90f, 0.42f),
            EmissionEnabled = true,
            Emission = new Color(0.28f, 0.90f, 0.42f),
            EmissionEnergyMultiplier = 1.2f,
        };
        MeshInstance3D hpFillMesh = new()
        {
            Mesh = new QuadMesh { Size = new Vector2(0.62f, 0.06f) },
            MaterialOverride = hpFillMat,
            Position = new Vector3(0f, 0f, 0.006f),
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
        };
        hpBarRoot.AddChild(hpFillMesh);
        holder.AddChild(hpBarRoot);

        _turretsRoot.AddChild(holder);
        _turrets.Add(new TurretVisualState
        {
            Instance = instance,
            Node = holder,
            ModelRoot = modelRoot,
            HpBarRoot = hpBarRoot,
            HpFillMesh = hpFillMesh,
            HpFillMat = hpFillMat,
        });

        // Spawn hovering Whirligig around every Whirlibase
        if (kind == TurretKind.Whirlibase && _whirligigScene?.Instantiate() is Node3D wModel && _skyPropsRoot is not null)
        {
            wModel.Scale = Vector3.One * 0.85f;
            _skyPropsRoot.AddChild(wModel);
            _whirligigs.Add(new FlyingWhirligig
            {
                Node = wModel,
                HomePos = new Vector3(coord.X, 0f, coord.Y),
                OwnerId = ownerId,
                OrbitAngle = instance.Id * 1.1f,
                OrbitRadius = 1.35f,
                RotorBlades = wModel.FindChild("WhirligigRotorBlades", recursive: true, owned: false) as Node3D,
                RotorHub = wModel.FindChild("WhirligigRotorHub", recursive: true, owned: false) as Node3D,
            });
        }
    }

    private int CountOwnedWorkshops(int ownerId) =>
        _turrets.Count(t => !t.Instance.IsDestroyed && t.Instance.OwnerId == ownerId && t.Instance.Spec.Kind == TurretKind.SunWorkshop);

    private void SpawnPlayerGolem()
    {
        int workshops = CountOwnedWorkshops(PlayerOwnerId);
        int golemCost = TurretCatalog.GetGolemCost(workshops);
        if (!_economy.TrySpend(PlayerOwnerId, golemCost))
        {
            _statusMessage = $"Need {golemCost} SP to summon a Golem";
            PushHudSnapshot();
            return;
        }

        GridCoord spawn = FindFirstTile(t => t.Kind == TileKind.Temple && t.OwnerId == PlayerOwnerId) ?? new GridCoord(-4, 0);
        SpawnGolem(PlayerOwnerId, spawn, bobPhase: _visualTime);
        _matchStats.GolemsSummoned++;
        _audio?.PlaySfx("sfx_build_turret", volumeDbOffset: -2f);
        RecordTutorialEvent(TutorialEvent.GolemSummoned);
        _statusMessage = workshops > 0
            ? $"Summoned stone Golem! (-{golemCost} SP, Workshop discount)"
            : $"Summoned stone Golem! (-{golemCost} SP)";
        PushHudSnapshot();
    }

    private void SpawnGolem(int ownerId, GridCoord start, float bobPhase)
    {
        if (_unitsRoot is null)
        {
            return;
        }

        Node3D holder = new()
        {
            Name = $"Golem_{_nextUnitId}",
            Position = new Vector3(start.X, 0f, start.Y),
        };
        if (_golemScene?.Instantiate() is Node3D model)
        {
            holder.AddChild(model);
        }
        AddFactionBaseRing(holder, ownerId, radius: 0.34f);
        AddContactShadow(holder, radius: 0.28f);
        _unitsRoot.AddChild(holder);

        _units.Add(new UnitVisualState
        {
            Node = holder,
            CurrentCell = start,
            BobPhase = bobPhase,
            Harvester = new HarvesterUnit(_nextUnitId++, ownerId, start),
        });
    }

    private UnitVisualState SpawnHighPriest(int ownerId, GridCoord start, float bobPhase)
    {
        Node3D holder = new()
        {
            Name = $"HighPriest_{ownerId}_{_nextUnitId}",
            Position = new Vector3(start.X, 0f, start.Y),
        };
        if (_priestScene?.Instantiate() is Node3D model)
        {
            holder.AddChild(model);
        }
        AddFactionBaseRing(holder, ownerId, radius: 0.30f);
        AddContactShadow(holder, radius: 0.22f);
        _unitsRoot?.AddChild(holder);

        UnitVisualState state = new()
        {
            Node = holder,
            CurrentCell = start,
            BobPhase = bobPhase,
            Priest = new HighPriestUnit(_nextUnitId++, ownerId, start),
        };
        _units.Add(state);
        return state;
    }

    private void SpawnAtmosphericBalloons()
    {
        if (_skyPropsRoot is null || _balloonScene is null)
        {
            return;
        }

        Vector3[] spots =
        [
            new(-7.5f, 3.6f, -5.0f),
            new(8.5f, 4.2f, -4.5f),
        ];

        foreach (Vector3 spot in spots)
        {
            if (_balloonScene.Instantiate() is Node3D b)
            {
                b.Position = spot;
                b.Scale = Vector3.One * 1.15f;
                _skyPropsRoot.AddChild(b);
                _balloons.Add(b);
            }
        }
    }

    private void TriggerSkirmishShowcase()
    {
        _economy.AddPower(PlayerOwnerId, 1200f);

        // Ensure iconic NetStorm structures exist on Player 1's island + bridgehead
        TryForceBridge(new GridCoord(-1, 0));
        TryForceBridge(new GridCoord(0, 0));
        TryForceBridge(new GridCoord(1, 0));
        TryForceBridge(new GridCoord(2, 0));
        SyncAStarFromGrid();

        TryPlaceShowcaseTurret(new GridCoord(-3, -2), PlayerOwnerId, TurretKind.SunWorkshop);
        TryPlaceShowcaseTurret(new GridCoord(-3, 2), PlayerOwnerId, TurretKind.Whirlibase);
        TryPlaceShowcaseTurret(new GridCoord(-5, 1), PlayerOwnerId, TurretKind.Altar);
        TryPlaceShowcaseTurret(new GridCoord(-2, -1), PlayerOwnerId, TurretKind.SunBlocker);
        TryPlaceShowcaseTurret(new GridCoord(0, 0), PlayerOwnerId, TurretKind.Crossbow);
        TryPlaceShowcaseTurret(new GridCoord(1, 0), PlayerOwnerId, TurretKind.RainTower);
        TryPlaceShowcaseTurret(new GridCoord(2, 0), PlayerOwnerId, TurretKind.ThunderCannon);
        TryPlaceShowcaseTurret(new GridCoord(4, -1), EnemyOwnerId, TurretKind.SunTower);

        // Ignite a live 5-Rune Altar Sacrifice vortex showcase!
        GridCoord altarCoord = FindPlayerAltarCoord() ?? new GridCoord(-5, 1);
        if (_activeSacrifice is null && _enemyPriest?.Priest is not null)
        {
            StartSacrificeRitual(_enemyPriest.Priest, PlayerOwnerId, altarCoord);
            // Pre-light 2 runes so vortex reads immediately while giving time to watch the skirmish
            _activeSacrifice?.Ritual.Tick(1.8f);
            _activeSacrifice?.Material.SetShaderParameter("progress", _activeSacrifice.Ritual.OverallProgress);
        }

        CommandHighPriest(new GridCoord(-1, 0));
        _statusMessage = "NetStorm Universe Showcase: Altar Sacrifice & Thunder Assault!";
        UpdateGhostPreview();
        PushHudSnapshot();
    }

    private void TryForceBridge(GridCoord coord)
    {
        if (!_grid.IsOccupied(coord))
        {
            GridTile tile = new(TileKind.Bridge, PlayerOwnerId);
            _grid.SetTile(coord, tile);
            _bridgeHp[coord] = CombatSystem.DefaultBridgeHp;
            SpawnTileVisual(coord, tile);
        }
    }

    private void TryPlaceShowcaseTurret(GridCoord coord, int ownerId, TurretKind kind)
    {
        if (!_grid.TryGetTile(coord, out GridTile? tile) || tile is null || tile.Kind is not (TileKind.Island or TileKind.Bridge))
        {
            return;
        }
        if (_turrets.Any(t => t.Instance.Coord == coord))
        {
            return;
        }
        SpawnTurretVisual(coord, ownerId, kind);
    }

    private bool IsReachableByPriest(GridCoord destination)
    {
        if (_playerPriest is null || !_grid.IsWalkable(destination))
        {
            return false;
        }

        return _astar.GetIdPath(
            new Vector2I(_playerPriest.CurrentCell.X, _playerPriest.CurrentCell.Y),
            new Vector2I(destination.X, destination.Y)).Count > 0;
    }

    private void CommandHighPriest(GridCoord destination)
    {
        if (_playerPriest?.Priest is null || !IsReachableByPriest(destination))
        {
            _statusMessage = $"Destination {destination} unreachable";
            _audio?.PlaySfx("sfx_bridge_invalid", volumeDbOffset: -3f);
            PushHudSnapshot();
            return;
        }

        _playerPriest.Priest.Destination = destination;
        AssignUnitPath(_playerPriest, destination);
        if (_priestTargetMarker is not null)
        {
            _priestTargetMarker.Visible = true;
            _priestTargetMarker.Position = new Vector3(destination.X, 0.08f, destination.Y);
        }
        _audio?.PlaySfx("sfx_priest_command", volumeDbOffset: -2f);
        _statusMessage = $"High Priest moving to {destination}";
        UpdateGhostPreview();
        PushHudSnapshot();
    }

    private void AssignUnitPath(UnitVisualState unit, GridCoord? target)
    {
        unit.Waypoints.Clear();
        if (target is not GridCoord goal || !_grid.IsWalkable(goal))
        {
            return;
        }

        global::Godot.Collections.Array<Vector2I> path = _astar.GetIdPath(
            new Vector2I(unit.CurrentCell.X, unit.CurrentCell.Y),
            new Vector2I(goal.X, goal.Y));

        for (int i = 1; i < path.Count; i++)
        {
            unit.Waypoints.Add(new Vector3(path[i].X, 0f, path[i].Y));
        }
    }

    private static void AddContactShadow(Node3D holder, float radius)
    {
        holder.AddChild(new MeshInstance3D
        {
            Name = "ContactShadow",
            Mesh = new CylinderMesh
            {
                TopRadius = radius,
                BottomRadius = radius,
                Height = 0.012f,
                RadialSegments = 16,
            },
            MaterialOverride = new StandardMaterial3D
            {
                Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
                ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
                AlbedoColor = new Color(0.02f, 0.04f, 0.03f, 0.38f),
            },
            Position = new Vector3(0f, 0.008f, 0f),
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
        });
    }

    private void SpawnWeaponEffect(GridCoord from, GridCoord to, TurretKind kind, int ownerId)
    {
        if (_effectsRoot is null)
        {
            return;
        }

        Vector3 start = new(from.X, 0.72f, from.Y);
        Vector3 end = new(to.X, 0.48f, to.Y);

        switch (kind)
        {
            case TurretKind.DiscThrower:
            {
                Color gold = new(1.0f, 0.82f, 0.22f);
                MeshInstance3D disc = new()
                {
                    Mesh = new CylinderMesh { TopRadius = 0.22f, BottomRadius = 0.22f, Height = 0.045f, RadialSegments = 12 },
                    MaterialOverride = MakeGlowMat(gold, 2.8f),
                    Position = start,
                };
                _effectsRoot.AddChild(disc);
                _projectiles.Add(new ActiveProjectile { Node = disc, StartPos = start, EndPos = end, ArcHeight = 0.42f, Duration = 0.28f, SpinSpeed = 18f, ImpactColor = gold, Kind = kind });
                StormVfxController.SpawnMuzzleFlash(_effectsRoot, start, gold);
                return;
            }
            case TurretKind.Crossbow:
            {
                Color cyan = new(0.32f, 0.94f, 1.0f);
                Node3D bolt = new() { Position = start };
                bolt.LookAtFromPosition(start, end, Vector3.Up);
                bolt.AddChild(new MeshInstance3D
                {
                    Mesh = new BoxMesh { Size = new Vector3(0.05f, 0.05f, 0.42f) },
                    MaterialOverride = MakeGlowMat(cyan, 2.6f),
                });
                _effectsRoot.AddChild(bolt);
                _projectiles.Add(new ActiveProjectile { Node = bolt, StartPos = start, EndPos = end, ArcHeight = 0.16f, Duration = 0.20f, SpinSpeed = 0f, ImpactColor = cyan, Kind = kind });
                return;
            }
            case TurretKind.RainTower:
            {
                Color frost = new(0.45f, 0.88f, 1.0f);
                Node3D cluster = new() { Position = start };
                for (int i = 0; i < 3; i++)
                {
                    float ox = (i - 1) * 0.14f;
                    cluster.AddChild(new MeshInstance3D
                    {
                        Mesh = new PrismMesh { Size = new Vector3(0.11f, 0.24f, 0.11f) },
                        MaterialOverride = MakeGlowMat(frost, 2.5f),
                        Position = new Vector3(ox, (i == 1 ? 0.08f : -0.02f), 0f),
                        RotationDegrees = new Vector3(90f, 0f, i * 25f),
                    });
                }
                _effectsRoot.AddChild(cluster);
                _projectiles.Add(new ActiveProjectile { Node = cluster, StartPos = start, EndPos = end, ArcHeight = 0.55f, Duration = 0.30f, SpinSpeed = 10f, ImpactColor = frost, Kind = kind });
                StormVfxController.SpawnMuzzleFlash(_effectsRoot, start, frost);
                return;
            }
            case TurretKind.WindTower:
            {
                Color wind = new(0.42f, 1.0f, 0.82f);
                MeshInstance3D ring = new()
                {
                    Mesh = new TorusMesh { InnerRadius = 0.14f, OuterRadius = 0.22f, Rings = 16, RingSegments = 8 },
                    MaterialOverride = MakeGlowMat(wind, 2.4f),
                    Position = start,
                };
                _effectsRoot.AddChild(ring);
                _projectiles.Add(new ActiveProjectile { Node = ring, StartPos = start, EndPos = end, ArcHeight = 0.22f, Duration = 0.26f, SpinSpeed = 12f, ImpactColor = wind, Kind = kind });
                return;
            }
            case TurretKind.Whirlibase:
            {
                FlyingWhirligig? w = _whirligigs.FirstOrDefault(x => x.OwnerId == ownerId);
                Vector3 bombStart = w?.Node.Position ?? (start + new Vector3(0f, 0.85f, 0f));
                Color amber = new(1.0f, 0.72f, 0.26f);
                MeshInstance3D orb = new()
                {
                    Mesh = new SphereMesh { Radius = 0.13f, Height = 0.26f, RadialSegments = 10, Rings = 6 },
                    MaterialOverride = MakeGlowMat(amber, 2.8f),
                    Position = bombStart,
                };
                _effectsRoot.AddChild(orb);
                _projectiles.Add(new ActiveProjectile { Node = orb, StartPos = bombStart, EndPos = end, ArcHeight = 0.20f, Duration = 0.34f, SpinSpeed = 8f, ImpactColor = amber, Kind = kind });
                return;
            }
            default:
            {
                // Cannon, ThunderCannon, SunTower: instant crackling energy arc + muzzle flash
                Color flashCol = kind == TurretKind.SunTower
                    ? new Color(1.0f, 0.84f, 0.26f)
                    : kind == TurretKind.ThunderCannon
                        ? new Color(0.75f, 0.45f, 1.0f)
                        : new Color(0.42f, 0.92f, 1.0f);
                StormVfxController.SpawnMuzzleFlash(_effectsRoot, start, flashCol);
                SpawnLightningArc(from, to, kind);
                return;
            }
        }
    }

    private static StandardMaterial3D MakeGlowMat(Color color, float energy) => new()
    {
        ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
        AlbedoColor = color,
        EmissionEnabled = true,
        Emission = color,
        EmissionEnergyMultiplier = energy,
    };

    private void SpawnLightningArc(GridCoord from, GridCoord to, TurretKind kind)
    {
        if (_effectsRoot is null || _lightningShader is null)
        {
            return;
        }

        Vector3 start = new(from.X, 0.72f, from.Y);
        Vector3 end = new(to.X, 0.55f, to.Y);
        float length = (end - start).Length();
        if (length < 0.1f)
        {
            return;
        }

        Color arcColor = kind switch
        {
            TurretKind.SunTower => new Color(1.0f, 0.80f, 0.25f),
            TurretKind.RainTower => new Color(0.35f, 0.65f, 1.0f),
            TurretKind.WindTower or TurretKind.Crossbow => new Color(0.42f, 1.0f, 0.85f),
            TurretKind.ThunderCannon => new Color(0.75f, 0.45f, 1.0f),
            _ => new Color(0.45f, 0.92f, 1.0f),
        };

        ShaderMaterial mat = new() { Shader = _lightningShader };
        mat.SetShaderParameter("arc_color", arcColor);
        mat.SetShaderParameter("flicker_seed", _visualTime * 13.7f);

        Node3D arcNode = new() { Name = "LightningArc" };
        arcNode.LookAtFromPosition((start + end) * 0.5f, end, Vector3.Up);

        QuadMesh quad = new() { Size = new Vector2(length, kind == TurretKind.ThunderCannon ? 0.65f : 0.45f) };
        arcNode.AddChild(new MeshInstance3D { Mesh = quad, MaterialOverride = mat, RotationDegrees = new Vector3(0f, 90f, 0f) });
        arcNode.AddChild(new MeshInstance3D { Mesh = quad, MaterialOverride = mat, RotationDegrees = new Vector3(90f, 90f, 0f) });

        _effectsRoot.AddChild(arcNode);
        _lightningArcs.Add(new ActiveLightningArc { Node = arcNode, RemainingSeconds = 0.26f });
        StormVfxController.SpawnImpactSparks(_effectsRoot, end, arcColor);
    }

    private void LoadAssets()
    {
        _islandScene = ResourceLoader.Load<PackedScene>("res://assets/models/island_tile.glb");
        _bridgeScene = ResourceLoader.Load<PackedScene>("res://assets/models/bridge_tile.glb");
        _geyserScene = ResourceLoader.Load<PackedScene>("res://assets/models/geyser_pedestal.glb");
        _templeScene = ResourceLoader.Load<PackedScene>("res://assets/models/temple.glb");
        _golemScene = ResourceLoader.Load<PackedScene>("res://assets/models/golem.glb");
        _priestScene = ResourceLoader.Load<PackedScene>("res://assets/models/unit_high_priest.glb");
        _whirligigScene = ResourceLoader.Load<PackedScene>("res://assets/models/whirligig.glb");
        _balloonScene = ResourceLoader.Load<PackedScene>("res://assets/models/sun_balloon.glb");

        _turretScenes[TurretKind.Cannon] = ResourceLoader.Load<PackedScene>("res://assets/models/turret_cannon.glb");
        _turretScenes[TurretKind.DiscThrower] = ResourceLoader.Load<PackedScene>("res://assets/models/turret_disc.glb");
        _turretScenes[TurretKind.SunTower] = ResourceLoader.Load<PackedScene>("res://assets/models/turret_sun.glb");
        _turretScenes[TurretKind.RainTower] = ResourceLoader.Load<PackedScene>("res://assets/models/turret_rain.glb");
        _turretScenes[TurretKind.WindTower] = ResourceLoader.Load<PackedScene>("res://assets/models/turret_wind.glb");
        _turretScenes[TurretKind.Crossbow] = ResourceLoader.Load<PackedScene>("res://assets/models/crossbow.glb");
        _turretScenes[TurretKind.SunBlocker] = ResourceLoader.Load<PackedScene>("res://assets/models/sun_blocker.glb");
        _turretScenes[TurretKind.ThunderCannon] = ResourceLoader.Load<PackedScene>("res://assets/models/turret_cannon.glb");
        _turretScenes[TurretKind.Whirlibase] = ResourceLoader.Load<PackedScene>("res://assets/models/whirlibase.glb");
        _turretScenes[TurretKind.SunWorkshop] = ResourceLoader.Load<PackedScene>("res://assets/models/sun_workshop.glb");
        _turretScenes[TurretKind.Altar] = ResourceLoader.Load<PackedScene>("res://assets/models/altar.glb");

        _islandMossMat = ResourceLoader.Load<StandardMaterial3D>("res://assets/materials/island_moss_stone.tres");
        _islandStoneMat = ResourceLoader.Load<StandardMaterial3D>("res://assets/materials/island_stone.tres");
        _altarRuneMat = ResourceLoader.Load<StandardMaterial3D>("res://assets/materials/altar_rune_stone.tres");
        _gothicBronzeMat = ResourceLoader.Load<StandardMaterial3D>("res://assets/materials/gothic_bronze.tres");
        _bridgeDeckMat = ResourceLoader.Load<StandardMaterial3D>("res://assets/materials/bridge_deck.tres");
        _turretMetalMat = ResourceLoader.Load<StandardMaterial3D>("res://assets/materials/turret_metal.tres");

        _ghostMaterial = new ShaderMaterial { Shader = ResourceLoader.Load<Shader>("res://assets/shaders/bridge_ghost.gdshader") };
        _geyserBeamMaterial = new ShaderMaterial { Shader = ResourceLoader.Load<Shader>("res://assets/shaders/storm_geyser.gdshader") };
        _lightningShader = ResourceLoader.Load<Shader>("res://assets/shaders/lightning_arc.gdshader");
        _sacrificeShader = ResourceLoader.Load<Shader>("res://assets/shaders/sacrifice_beam.gdshader");
    }

    private void SetupCamera()
    {
        _camera = new Camera3D
        {
            Name = "IsometricCamera",
            Fov = 38.0f,
            Near = 0.1f,
            Far = 180.0f,
        };
        AddChild(_camera);
        UpdateCameraTransform();
    }

    private void UpdateCameraTransform()
    {
        if (_camera is null)
        {
            return;
        }

        float pitchRad = Mathf.DegToRad(44.0f);
        float yawRad = Mathf.DegToRad(_cameraYawDeg);
        float horiz = _cameraDistance * Mathf.Cos(pitchRad);
        Vector3 offset = new(
            horiz * Mathf.Sin(yawRad),
            _cameraDistance * Mathf.Sin(pitchRad),
            horiz * Mathf.Cos(yawRad));

        _camera.GlobalPosition = _cameraTarget + offset;
        _camera.LookAt(_cameraTarget, Vector3.Up);
    }

    private void SetupAStar()
    {
        int size = GridHalfExtent * 2 + 1;
        _astar.Region = new Rect2I(-GridHalfExtent, -GridHalfExtent, size, size);
        _astar.CellSize = Vector2.One;
        _astar.DiagonalMode = AStarGrid2D.DiagonalModeEnum.Never;
        _astar.Update();
    }

    private void SyncAStarFromGrid()
    {
        for (int x = -GridHalfExtent; x <= GridHalfExtent; x++)
        {
            for (int y = -GridHalfExtent; y <= GridHalfExtent; y++)
            {
                bool walkable = _grid.IsWalkable(new GridCoord(x, y));
                _astar.SetPointSolid(new Vector2I(x, y), !walkable);
            }
        }

        foreach (UnitVisualState unit in _units)
        {
            if (unit.Harvester?.TargetCoord is GridCoord hTarget)
            {
                AssignUnitPath(unit, hTarget);
            }
            else if (unit.Priest?.Destination is GridCoord pDest)
            {
                AssignUnitPath(unit, pDest);
            }
        }
    }

    private void RebuildAllTileVisuals()
    {
        foreach (KeyValuePair<GridCoord, GridTile> pair in _grid.Tiles)
        {
            SpawnTileVisual(pair.Key, pair.Value);
        }
    }

    private void SpawnTileVisual(GridCoord coord, GridTile tile)
    {
        if (_tilesRoot is null)
        {
            return;
        }

        if (_tileVisuals.TryGetValue(coord, out Node3D? existing))
        {
            existing.QueueFree();
            _tileVisuals.Remove(coord);
        }

        Node3D holder = new()
        {
            Name = $"Tile_{coord.X}_{coord.Y}",
            Position = new Vector3(coord.X, 0f, coord.Y),
        };

        if (tile.Kind is TileKind.Island or TileKind.Geyser or TileKind.Temple)
        {
            if (_islandScene?.Instantiate() is Node3D islandMesh)
            {
                ApplyMaterialToMeshSurface(islandMesh, surfaceIndex: 0, _islandMossMat);
                ApplyMaterialToMeshSurface(islandMesh, surfaceIndex: 1, _islandStoneMat);
                holder.AddChild(islandMesh);
            }

            if (tile.OwnerId is 1 or 2)
            {
                AddOwnerRim(holder, coord, tile.OwnerId);
            }
        }
        else if (tile.Kind == TileKind.Bridge)
        {
            if (_bridgeScene?.Instantiate() is Node3D bridgeMesh)
            {
                ApplyMaterialByNodeName(bridgeMesh, "BridgeDeck", _bridgeDeckMat);
                ApplyMaterialByNodeName(bridgeMesh, "GothicBronze", _gothicBronzeMat);
                holder.AddChild(bridgeMesh);
            }
        }

        if (tile.Kind == TileKind.Temple && _templeScene?.Instantiate() is Node3D templeMesh)
        {
            // Keep TRELLIS baked 1024x1024 PBR cathedral textures untouched
            holder.AddChild(templeMesh);
        }

        if (tile.Kind == TileKind.Geyser)
        {
            if (_geyserScene?.Instantiate() is Node3D geyserMesh)
            {
                ApplyMaterialByNodeName(geyserMesh, "AltarRuneStone", _islandStoneMat);
                ApplyMaterialByNodeName(geyserMesh, "GothicBronze", _gothicBronzeMat);
                holder.AddChild(geyserMesh);
            }

            if (tile.Geyser == GeyserState.Active && _geyserBeamMaterial is not null)
            {
                holder.AddChild(new MeshInstance3D
                {
                    Name = "GeyserBeam",
                    Mesh = new CylinderMesh
                    {
                        TopRadius = 0.22f,
                        BottomRadius = 0.34f,
                        Height = 2.6f,
                        RadialSegments = 16,
                    },
                    MaterialOverride = _geyserBeamMaterial,
                    Position = new Vector3(0f, 1.45f, 0f),
                });

                GpuParticles3D motes = StormVfxController.CreateGeyserParticles();
                motes.Position = new Vector3(0f, 0.35f, 0f);
                holder.AddChild(motes);
            }
        }

        _tilesRoot.AddChild(holder);
        _tileVisuals[coord] = holder;
    }

    private void ApplyNetStormMaterials(Node3D root, TurretKind kind)
    {
        if (kind == TurretKind.ThunderCannon)
        {
            root.Scale = Vector3.One * 1.24f;
        }

        // Preserve TRELLIS baked 1024x1024 PBR materials untouched on AI hero models
        if (kind == TurretKind.SunWorkshop)
        {
            return;
        }

        // Bind 2K seamless PBR materials strictly to sculpted Blender turret material names
        ApplyMaterialByMatName(root, "AltarRuneStone", _altarRuneMat);
        ApplyMaterialByMatName(root, "GothicBronze", _gothicBronzeMat);
        ApplyMaterialByMatName(root, "StormSteel", _turretMetalMat);
        ApplyMaterialByMatName(root, "IslandMoss", _islandMossMat);
    }

    private static void AddFactionBaseRing(Node3D holder, int ownerId, float radius)
    {
        if (ownerId is not (1 or 2))
        {
            return;
        }

        Color glow = ownerId == 1
            ? new Color(0.24f, 0.84f, 1.0f, 0.85f)
            : new Color(1.0f, 0.36f, 0.22f, 0.85f);

        holder.AddChild(new MeshInstance3D
        {
            Name = "FactionBaseRing",
            Mesh = new TorusMesh
            {
                InnerRadius = radius - 0.025f,
                OuterRadius = radius + 0.015f,
                Rings = 24,
                RingSegments = 8,
            },
            MaterialOverride = new StandardMaterial3D
            {
                AlbedoColor = glow,
                EmissionEnabled = true,
                Emission = glow,
                EmissionEnergyMultiplier = 1.65f,
                Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
                Roughness = 0.35f,
            },
            Position = new Vector3(0f, 0.025f, 0f),
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
        });
    }

    private static void ApplyMaterialToMeshSurface(Node root, int surfaceIndex, Material? mat)
    {
        if (mat is null)
        {
            return;
        }
        if (root is MeshInstance3D mi && mi.Mesh is not null && mi.Mesh.GetSurfaceCount() > surfaceIndex)
        {
            mi.SetSurfaceOverrideMaterial(surfaceIndex, mat);
        }
        foreach (Node child in root.GetChildren())
        {
            ApplyMaterialToMeshSurface(child, surfaceIndex, mat);
        }
    }

    private static void ApplyMaterialByNodeName(Node root, string nameContains, Material? mat)
    {
        if (mat is null)
        {
            return;
        }
        if (root is MeshInstance3D mi && mi.Name.ToString().Contains(nameContains, StringComparison.OrdinalIgnoreCase))
        {
            mi.MaterialOverride = mat;
        }
        foreach (Node child in root.GetChildren())
        {
            ApplyMaterialByNodeName(child, nameContains, mat);
        }
    }

    private static void ApplyMaterialByMatName(Node root, string matContains, Material? mat)
    {
        if (mat is null)
        {
            return;
        }
        if (root is MeshInstance3D mi && mi.Mesh is not null)
        {
            for (int s = 0; s < mi.Mesh.GetSurfaceCount(); s++)
            {
                Material? existing = mi.GetActiveMaterial(s);
                if (existing is BaseMaterial3D bm && bm.EmissionEnabled)
                {
                    continue;
                }
                if ((existing?.ResourceName ?? string.Empty).Contains(matContains, StringComparison.OrdinalIgnoreCase))
                {
                    mi.SetSurfaceOverrideMaterial(s, mat);
                }
            }
        }
        foreach (Node child in root.GetChildren())
        {
            ApplyMaterialByMatName(child, matContains, mat);
        }
    }

    private void AddOwnerRim(Node3D holder, GridCoord coord, int ownerId)
    {
        bool SameOwnerSolid(GridCoord c) =>
            _grid.TryGetTile(c, out GridTile? n) &&
            n is not null &&
            n.OwnerId == ownerId &&
            n.Kind is TileKind.Island or TileKind.Geyser or TileKind.Temple;

        bool drawNorth = !SameOwnerSolid(new GridCoord(coord.X, coord.Y - 1));
        bool drawSouth = !SameOwnerSolid(new GridCoord(coord.X, coord.Y + 1));
        bool drawWest = !SameOwnerSolid(new GridCoord(coord.X - 1, coord.Y));
        bool drawEast = !SameOwnerSolid(new GridCoord(coord.X + 1, coord.Y));
        if (!drawNorth && !drawSouth && !drawWest && !drawEast)
        {
            return;
        }

        Color rimColor = ownerId == 1
            ? new Color(0.24f, 0.80f, 1.0f, 0.56f)
            : new Color(1.0f, 0.42f, 0.24f, 0.56f);

        StandardMaterial3D trimMat = new()
        {
            AlbedoColor = rimColor,
            EmissionEnabled = true,
            Emission = rimColor,
            EmissionEnergyMultiplier = 0.85f,
            Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
            Roughness = 0.45f,
        };

        const float thick = 0.036f;
        const float span = 1.0f;
        const float edgeOffset = 0.482f;
        const float y = 0.010f;

        BoxMesh nsMesh = new() { Size = new Vector3(span, 0.016f, thick) };
        BoxMesh ewMesh = new() { Size = new Vector3(thick, 0.016f, span) };

        if (drawNorth) holder.AddChild(new MeshInstance3D { Mesh = nsMesh, MaterialOverride = trimMat, Position = new Vector3(0f, y, -edgeOffset) });
        if (drawSouth) holder.AddChild(new MeshInstance3D { Mesh = nsMesh, MaterialOverride = trimMat, Position = new Vector3(0f, y, edgeOffset) });
        if (drawWest) holder.AddChild(new MeshInstance3D { Mesh = ewMesh, MaterialOverride = trimMat, Position = new Vector3(-edgeOffset, y, 0f) });
        if (drawEast) holder.AddChild(new MeshInstance3D { Mesh = ewMesh, MaterialOverride = trimMat, Position = new Vector3(edgeOffset, y, 0f) });
    }

    private void UpdateGhostPreview()
    {
        if (_ghostRoot is null || _ghostMaterial is null)
        {
            return;
        }

        IReadOnlyList<GridCoord> cells;
        bool isValid;

        switch (_mode)
        {
            case BuildMode.Bridge:
                BridgePiece piece = CurrentBridgePiece;
                BridgePlacementResult br = BridgePlacementValidator.Validate(_grid, piece, _hoverAnchor, PlayerOwnerId);
                cells = br.Cells;
                isValid = br.IsValid && _economy.CanAfford(PlayerOwnerId, piece.StormPowerCost);
                break;

            case BuildMode.Build:
                GridCoord[] existingCoords = _turrets.Select(t => t.Instance.Coord).ToArray();
                TurretPlacementResult tr = TurretPlacementValidator.Validate(_grid, _hoverAnchor, PlayerOwnerId, existingCoords);
                TurretSpec spec = TurretCatalog.GetSpec(CurrentTurretKind);
                cells = [_hoverAnchor];
                isValid = tr.IsValid &&
                          _mission.PlayerUnlockedTurrets.Contains(CurrentTurretKind) &&
                          _economy.CanAfford(PlayerOwnerId, spec.StormPowerCost);
                break;

            default:
                cells = [_hoverAnchor];
                isValid = IsReachableByPriest(_hoverAnchor);
                break;
        }

        _ghostMaterial.SetShaderParameter("is_valid", isValid);

        while (_ghostCells.Count < cells.Count)
        {
            MeshInstance3D cellMesh = new()
            {
                Mesh = new BoxMesh { Size = new Vector3(0.92f, 0.14f, 0.92f) },
                MaterialOverride = _ghostMaterial,
                CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            };
            _ghostRoot.AddChild(cellMesh);
            _ghostCells.Add(cellMesh);
        }

        for (int i = 0; i < _ghostCells.Count; i++)
        {
            if (i < cells.Count)
            {
                GridCoord cell = cells[i];
                _ghostCells[i].Visible = true;
                _ghostCells[i].Position = new Vector3(cell.X, 0.09f, cell.Y);
            }
            else
            {
                _ghostCells[i].Visible = false;
            }
        }
    }

    private bool TryRaycastGridCoord(Vector2 screenPos, out GridCoord coord)
    {
        coord = default;
        if (_camera is null)
        {
            return false;
        }

        Vector3 origin = _camera.ProjectRayOrigin(screenPos);
        Vector3 dir = _camera.ProjectRayNormal(screenPos);
        Plane ground = new(Vector3.Up, 0f);
        Vector3? hit = ground.IntersectsRay(origin, dir);
        if (hit is null)
        {
            return false;
        }

        int gx = Mathf.Clamp(Mathf.RoundToInt(hit.Value.X), -GridHalfExtent, GridHalfExtent);
        int gy = Mathf.Clamp(Mathf.RoundToInt(hit.Value.Z), -GridHalfExtent, GridHalfExtent);
        coord = new GridCoord(gx, gy);
        return true;
    }

    private void PushHudSnapshot()
    {
        if (_ui is null)
        {
            return;
        }

        int activeGeysers = _grid.Tiles.Values.Count(t => t.Kind == TileKind.Geyser && t.Geyser == GeyserState.Active && t.OwnerId == PlayerOwnerId);
        int ownedWorkshops = CountOwnedWorkshops(PlayerOwnerId);
        float income = activeGeysers * _economy.PowerPerGeyserPerSecond + ownedWorkshops * TurretCatalog.WorkshopPowerPerSecond;

        string activeLabel;
        string anchorStatus;

        switch (_mode)
        {
            case BuildMode.Bridge:
                BridgePiece bp = CurrentBridgePiece;
                BridgePlacementResult br = BridgePlacementValidator.Validate(_grid, bp, _hoverAnchor, PlayerOwnerId);
                activeLabel = $"{bp.Kind} ({_rotationTurns * 90}°, {bp.StormPowerCost} SP)";
                anchorStatus = br.IsValid ? $"{_hoverAnchor} VALID" : $"{_hoverAnchor} BLOCKED";
                break;

            case BuildMode.Build:
                TurretSpec spec = TurretCatalog.GetSpec(CurrentTurretKind);
                GridCoord[] existingCoords = _turrets.Select(t => t.Instance.Coord).ToArray();
                TurretPlacementResult tr = TurretPlacementValidator.Validate(_grid, _hoverAnchor, PlayerOwnerId, existingCoords);
                activeLabel = $"{spec.Kind} ({spec.StormPowerCost} SP)";
                anchorStatus = tr.IsValid ? $"{_hoverAnchor} VALID" : $"{_hoverAnchor} BLOCKED";
                break;

            default:
                activeLabel = "High Priest Order";
                anchorStatus = IsReachableByPriest(_hoverAnchor) ? $"{_hoverAnchor} REACHABLE" : $"{_hoverAnchor} UNREACHABLE";
                break;
        }

        bool blockerAlive = _turrets.Any(t => !t.Instance.IsDestroyed && t.Instance.OwnerId == PlayerOwnerId && t.Instance.Spec.Kind == TurretKind.SunBlocker);

        _ui.UpdateHud(new HudSnapshot(
            Mission: _mission,
            ActiveMode: _mode.ToString().ToUpperInvariant(),
            StormPower: _economy.GetPower(PlayerOwnerId),
            IncomePerSecond: income,
            WalkableTiles: _grid.GetWalkableCoords().Count(),
            TurretCount: _turrets.Count(t => !t.Instance.IsDestroyed),
            ActiveItemLabel: activeLabel,
            AnchorStatus: anchorStatus,
            StatusMessage: _statusMessage,
            BridgeHandSlots: _bridgeHand.Slots,
            SelectedBridgeSlot: _bridgeHand.SelectedSlot,
            UnlockedTurrets: _mission.PlayerUnlockedTurrets,
            SelectedTurretKind: CurrentTurretKind,
            SacrificeLitRunes: _activeSacrifice?.Ritual.LitRunes ?? 0,
            SacrificeRuneName: _activeSacrifice?.Ritual.CurrentRuneName ?? string.Empty,
            SacrificeActive: _activeSacrifice is not null,
            RequireSunBlockerAlive: _mission.RequireSunBlockerSurvival,
            SunBlockerAlive: blockerAlive));
    }
}
