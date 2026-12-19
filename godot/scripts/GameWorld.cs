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
        Turret,
        Priest,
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
    }

    private sealed class TurretVisualState
    {
        public required TurretInstance Instance { get; init; }
        public required Node3D Node { get; init; }
        public GridCoord? TargetCoord { get; set; }
    }

    private sealed class ActiveLightningArc
    {
        public required Node3D Node { get; init; }
        public float RemainingSeconds { get; set; }
    }

    private const int PlayerOwnerId = 1;
    private const int EnemyOwnerId = 2;
    private const float SimTickSeconds = 0.25f;
    private const float UnitMoveSpeed = 2.2f;
    private const int GridHalfExtent = 16;

    private static readonly BridgeShapeKind[] AllBridgeShapes = Enum.GetValues<BridgeShapeKind>();
    private static readonly TurretKind[] AllTurretKinds = Enum.GetValues<TurretKind>();

    private readonly IslandGrid _grid = IslandGrid.CreateStarterMap();
    private readonly StormEconomy _economy = new();
    private readonly AStarGrid2D _astar = new();

    private readonly Dictionary<GridCoord, Node3D> _tileVisuals = new();
    private readonly List<MeshInstance3D> _ghostCells = new();
    private readonly List<UnitVisualState> _units = new();
    private readonly List<TurretVisualState> _turrets = new();
    private readonly List<ActiveLightningArc> _lightningArcs = new();

    private PackedScene? _islandScene;
    private PackedScene? _bridgeScene;
    private PackedScene? _geyserScene;
    private PackedScene? _templeScene;
    private PackedScene? _harvesterScene;
    private PackedScene? _priestScene;
    private readonly Dictionary<TurretKind, PackedScene?> _turretScenes = new();

    private StandardMaterial3D? _islandStoneMat;
    private StandardMaterial3D? _bridgeDeckMat;
    private StandardMaterial3D? _turretMetalMat;
    private ShaderMaterial? _ghostMaterial;
    private ShaderMaterial? _geyserBeamMaterial;
    private Shader? _lightningShader;

    private Node3D? _tilesRoot;
    private Node3D? _ghostRoot;
    private Node3D? _unitsRoot;
    private Node3D? _turretsRoot;
    private Node3D? _effectsRoot;
    private MeshInstance3D? _priestTargetMarker;
    private Camera3D? _camera;
    private Label? _hudLabel;

    private UnitVisualState? _playerPriest;

    private Vector3 _cameraTarget = new(0.5f, 0f, -0.5f);
    private float _cameraDistance = 17.5f;
    private float _simAccumulator;
    private float _visualTime;
    private int _nextTurretId = 1;

    private BuildMode _mode = BuildMode.Bridge;
    private int _shapeIndex = (int)BridgeShapeKind.LShape;
    private int _turretIndex;
    private int _rotationTurns;
    private GridCoord _hoverAnchor = new(0, 0);
    private string _statusMessage = "Ready";

    private BridgePiece CurrentPiece =>
        BridgePiece.Create(AllBridgeShapes[_shapeIndex]).Rotate90(_rotationTurns);

    private TurretKind CurrentTurretKind => AllTurretKinds[_turretIndex];

    public override void _Ready()
    {
        LoadAssets();
        StormVfxController.ConfigureRtxEnvironment(this);
        SetupCamera();
        StormVfxController.CreateCloudAbyssLayers(this);
        StormVfxController.CreateAmbientMistParticles(this);
        SetupAStar();
        SetupHud();

        _tilesRoot = new Node3D { Name = "Tiles" };
        AddChild(_tilesRoot);

        _ghostRoot = new Node3D { Name = "PreviewGhost" };
        AddChild(_ghostRoot);

        _turretsRoot = new Node3D { Name = "Turrets" };
        AddChild(_turretsRoot);

        _unitsRoot = new Node3D { Name = "Units" };
        AddChild(_unitsRoot);

        _effectsRoot = new Node3D { Name = "Effects" };
        AddChild(_effectsRoot);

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
        AddChild(_priestTargetMarker);

        RebuildAllTileVisuals();
        SyncAStarFromGrid();
        SpawnStarterUnits();
        UpdateGhostPreview();
        UpdateHud();
    }

    public override void _PhysicsProcess(double delta)
    {
        _simAccumulator += (float)delta;
        if (_simAccumulator >= SimTickSeconds)
        {
            while (_simAccumulator >= SimTickSeconds)
            {
                StepSimulation(SimTickSeconds);
                _simAccumulator -= SimTickSeconds;
            }
            UpdateHud();
        }
    }

    public override void _Process(double delta)
    {
        float dt = (float)delta;
        _visualTime += dt;

        UpdateCameraPan(dt);
        UpdateUnitMovement(dt);
        UpdateTurretAiming(dt);
        UpdateLightningArcs(dt);
    }

    public override void _UnhandledInput(InputEvent @event)
    {
        switch (@event)
        {
            case InputEventMouseMotion motion:
                if (TryRaycastGridCoord(motion.Position, out GridCoord coord) && coord != _hoverAnchor)
                {
                    _hoverAnchor = coord;
                    UpdateGhostPreview();
                    UpdateHud();
                }
                break;

            case InputEventMouseButton button when button.Pressed:
                if (button.ButtonIndex == MouseButton.Left)
                {
                    HandlePrimaryClick();
                }
                else if (button.ButtonIndex == MouseButton.Right)
                {
                    if (_mode == BuildMode.Bridge)
                    {
                        RotateBridgePiece();
                    }
                }
                else if (button.ButtonIndex == MouseButton.WheelUp)
                {
                    _cameraDistance = Mathf.Clamp(_cameraDistance - 1.5f, 8.0f, 34.0f);
                    UpdateCameraTransform();
                }
                else if (button.ButtonIndex == MouseButton.WheelDown)
                {
                    _cameraDistance = Mathf.Clamp(_cameraDistance + 1.5f, 8.0f, 34.0f);
                    UpdateCameraTransform();
                }
                break;

            case InputEventKey key when key.Pressed && !key.Echo:
                HandleKeyPress(key.Keycode);
                break;
        }
    }

    private void StepSimulation(float dt)
    {
        _economy.Tick(_grid, dt);

        foreach (UnitVisualState unit in _units)
        {
            if (unit.Harvester is not HarvesterUnit harvester)
            {
                continue;
            }

            bool atTarget = harvester.TargetCoord is GridCoord target &&
                            harvester.Position == target &&
                            unit.Waypoints.Count == 0;

            float deposited = harvester.AdvanceWork(dt, atTarget, _grid, _economy);
            if (deposited > 0f && unit.Harvester.OwnerId == PlayerOwnerId)
            {
                _statusMessage = $"Harvester deposited {deposited:0} Storm Power";
            }

            if (harvester.TargetCoord != unit.LastTarget)
            {
                unit.LastTarget = harvester.TargetCoord;
                AssignUnitPath(unit, harvester.TargetCoord);
            }
        }

        foreach (TurretVisualState turret in _turrets)
        {
            GridCoord? target = FindNearestEnemyTarget(turret.Instance);
            turret.TargetCoord = target;
            TurretTickResult tick = turret.Instance.StateMachine.Tick(dt, target is not null);
            if (tick.DidFire && target is GridCoord hitCoord)
            {
                SpawnLightningArc(turret.Instance.Coord, hitCoord, turret.Instance.Spec.Kind);
            }
        }
    }

    private GridCoord? FindNearestEnemyTarget(TurretInstance turret)
    {
        float maxRangeSq = turret.Spec.RangeTiles * turret.Spec.RangeTiles;
        GridCoord? best = null;
        float bestDistSq = float.MaxValue;

        foreach (UnitVisualState unit in _units)
        {
            int owner = unit.Harvester?.OwnerId ?? unit.Priest?.OwnerId ?? 0;
            if (owner == 0 || owner == turret.OwnerId)
            {
                continue;
            }

            float dx = unit.CurrentCell.X - turret.Coord.X;
            float dy = unit.CurrentCell.Y - turret.Coord.Y;
            float distSq = dx * dx + dy * dy;
            if (distSq <= maxRangeSq && distSq < bestDistSq)
            {
                bestDistSq = distSq;
                best = unit.CurrentCell;
            }
        }

        foreach (KeyValuePair<GridCoord, GridTile> entry in _grid.FindTiles((_, t) => t.Kind == TileKind.Temple && t.OwnerId != turret.OwnerId && t.OwnerId > 0))
        {
            float dx = entry.Key.X - turret.Coord.X;
            float dy = entry.Key.Y - turret.Coord.Y;
            float distSq = dx * dx + dy * dy;
            if (distSq <= maxRangeSq && distSq < bestDistSq)
            {
                bestDistSq = distSq;
                best = entry.Key;
            }
        }

        return best;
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
            _cameraTarget += pan.Normalized() * (10.0f * dt);
            UpdateCameraTransform();
        }
    }

    private void UpdateUnitMovement(float dt)
    {
        foreach (UnitVisualState unit in _units)
        {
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
                    unit.Node.Position = new Vector3(
                        current.X + dir.X * UnitMoveSpeed * dt,
                        0f,
                        current.Z + dir.Z * UnitMoveSpeed * dt);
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
                    _statusMessage = $"Consecrated geyser at {dest}!";
                    UpdateHud();
                }
            }

            float bob = unit.Harvester is not null ? 0.025f : 0.04f;
            Vector3 pos = unit.Node.Position;
            unit.Node.Position = new Vector3(pos.X, Mathf.Sin(_visualTime * 3.0f + unit.BobPhase) * bob + bob, pos.Z);
        }
    }

    private void UpdateTurretAiming(float dt)
    {
        foreach (TurretVisualState turret in _turrets)
        {
            if (turret.TargetCoord is not GridCoord target)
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
                UpdateHud();
                break;

            case Key.T:
                _mode = BuildMode.Turret;
                _statusMessage = $"Turret mode ({CurrentTurretKind})";
                UpdateGhostPreview();
                UpdateHud();
                break;

            case Key.P:
                _mode = BuildMode.Priest;
                _statusMessage = "Priest command mode";
                UpdateGhostPreview();
                UpdateHud();
                break;

            case Key.K:
                TriggerSkirmishDemo();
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
                    _shapeIndex = (_shapeIndex + 1) % AllBridgeShapes.Length;
                    _statusMessage = $"Selected {AllBridgeShapes[_shapeIndex]}";
                }
                else if (_mode == BuildMode.Turret)
                {
                    _turretIndex = (_turretIndex + 1) % AllTurretKinds.Length;
                    _statusMessage = $"Selected {CurrentTurretKind}";
                }
                UpdateGhostPreview();
                UpdateHud();
                break;

            case Key.Key1:
            case Key.Key2:
            case Key.Key3:
            case Key.Key4:
            case Key.Key5:
            case Key.Key6:
            case Key.Key7:
                int idx = (int)(keycode - Key.Key1);
                if (_mode == BuildMode.Bridge && idx < AllBridgeShapes.Length)
                {
                    _shapeIndex = idx;
                    _statusMessage = $"Selected {AllBridgeShapes[_shapeIndex]}";
                }
                else if (_mode == BuildMode.Turret && idx < AllTurretKinds.Length)
                {
                    _turretIndex = idx;
                    _statusMessage = $"Selected {CurrentTurretKind}";
                }
                UpdateGhostPreview();
                UpdateHud();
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
            case BuildMode.Turret:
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
        UpdateGhostPreview();
        UpdateHud();
    }

    private void TryPlaceCurrentBridge()
    {
        BridgePiece piece = CurrentPiece;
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
                    SpawnTileVisual(cell, tile);
                }
            }
            SyncAStarFromGrid();
        }

        UpdateGhostPreview();
        UpdateHud();
    }

    private void TryPlaceCurrentTurret()
    {
        if (_turretsRoot is null)
        {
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
            TurretInstance instance = new(_nextTurretId++, PlayerOwnerId, _hoverAnchor, CurrentTurretKind);
            Node3D holder = new()
            {
                Name = $"Turret_{instance.Id}_{CurrentTurretKind}",
                Position = new Vector3(_hoverAnchor.X, 0f, _hoverAnchor.Y),
            };

            if (_turretScenes.TryGetValue(CurrentTurretKind, out PackedScene? scene) && scene?.Instantiate() is Node3D model)
            {
                ApplyTurretMetalMaterial(model);
                holder.AddChild(model);
            }

            _turretsRoot.AddChild(holder);
            _turrets.Add(new TurretVisualState { Instance = instance, Node = holder });
        }

        UpdateGhostPreview();
        UpdateHud();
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
        if (_playerPriest?.Priest is null)
        {
            return;
        }

        if (!IsReachableByPriest(destination))
        {
            _statusMessage = $"Destination {destination} unreachable";
            UpdateHud();
            return;
        }

        _playerPriest.Priest.Destination = destination;
        AssignUnitPath(_playerPriest, destination);
        if (_priestTargetMarker is not null)
        {
            _priestTargetMarker.Visible = true;
            _priestTargetMarker.Position = new Vector3(destination.X, 0.08f, destination.Y);
        }
        _statusMessage = $"High Priest moving to {destination}";
        UpdateGhostPreview();
        UpdateHud();
    }

    private void AssignUnitPath(UnitVisualState unit, GridCoord? target)
    {
        unit.Waypoints.Clear();
        if (target is not GridCoord goal || !_grid.IsWalkable(goal))
        {
            return;
        }

        Vector2I startId = new(unit.CurrentCell.X, unit.CurrentCell.Y);
        Vector2I goalId = new(goal.X, goal.Y);
        global::Godot.Collections.Array<Vector2I> path = _astar.GetIdPath(startId, goalId);

        for (int i = 1; i < path.Count; i++)
        {
            unit.Waypoints.Add(new Vector3(path[i].X, 0f, path[i].Y));
        }
    }

    private void SpawnStarterUnits()
    {
        SpawnHarvester(id: 1, ownerId: PlayerOwnerId, start: new GridCoord(-5, -1), bobPhase: 0f);
        _playerPriest = SpawnHighPriest(id: 2, ownerId: PlayerOwnerId, start: new GridCoord(-4, -1), bobPhase: 1.5f);
        SpawnHarvester(id: 3, ownerId: EnemyOwnerId, start: new GridCoord(6, 1), bobPhase: 3.0f);
    }

    private void SpawnHarvester(int id, int ownerId, GridCoord start, float bobPhase)
    {
        if (_unitsRoot is null)
        {
            return;
        }

        Node3D holder = new()
        {
            Name = $"Harvester_{id}",
            Position = new Vector3(start.X, 0f, start.Y),
        };
        if (_harvesterScene?.Instantiate() is Node3D model)
        {
            holder.AddChild(model);
        }
        _unitsRoot.AddChild(holder);

        _units.Add(new UnitVisualState
        {
            Node = holder,
            CurrentCell = start,
            BobPhase = bobPhase,
            Harvester = new HarvesterUnit(id, ownerId, start),
        });
    }

    private UnitVisualState SpawnHighPriest(int id, int ownerId, GridCoord start, float bobPhase)
    {
        Node3D holder = new()
        {
            Name = $"HighPriest_{id}",
            Position = new Vector3(start.X, 0f, start.Y),
        };
        if (_priestScene?.Instantiate() is Node3D model)
        {
            holder.AddChild(model);
        }
        _unitsRoot?.AddChild(holder);

        UnitVisualState state = new()
        {
            Node = holder,
            CurrentCell = start,
            BobPhase = bobPhase,
            Priest = new HighPriestUnit(id, ownerId, start),
        };
        _units.Add(state);
        return state;
    }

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
            TurretKind.WindTower => new Color(0.42f, 1.0f, 0.85f),
            _ => new Color(0.45f, 0.92f, 1.0f),
        };

        ShaderMaterial mat = new() { Shader = _lightningShader };
        mat.SetShaderParameter("arc_color", arcColor);
        mat.SetShaderParameter("flicker_seed", _visualTime * 13.7f);

        Node3D arcNode = new() { Name = "LightningArc" };
        arcNode.LookAtFromPosition((start + end) * 0.5f, end, Vector3.Up);

        QuadMesh quad = new() { Size = new Vector2(length, 0.45f) };
        arcNode.AddChild(new MeshInstance3D
        {
            Mesh = quad,
            MaterialOverride = mat,
            RotationDegrees = new Vector3(0f, 90f, 0f),
        });
        arcNode.AddChild(new MeshInstance3D
        {
            Mesh = quad,
            MaterialOverride = mat,
            RotationDegrees = new Vector3(90f, 90f, 0f),
        });

        _effectsRoot.AddChild(arcNode);
        _lightningArcs.Add(new ActiveLightningArc { Node = arcNode, RemainingSeconds = 0.24f });
        StormVfxController.SpawnImpactSparks(_effectsRoot, end, arcColor);
    }

    private void TriggerSkirmishDemo()
    {
        if (_economy.GetPower(PlayerOwnerId) < 400f)
        {
            _economy.AddPower(PlayerOwnerId, 400f);
        }

        // Place a 4-tile Line4 bridge span toward Player 2 if unoccupied
        BridgePiece span = BridgePiece.Create(BridgeShapeKind.Line4);
        BridgePlacementResult bridgeResult = BridgePlacementValidator.TryPlace(
            _grid,
            span,
            new GridCoord(0, 0),
            PlayerOwnerId,
            _economy);

        if (bridgeResult.IsValid)
        {
            foreach (GridCoord cell in bridgeResult.Cells)
            {
                if (_grid.TryGetTile(cell, out GridTile? tile) && tile is not null)
                {
                    SpawnTileVisual(cell, tile);
                }
            }
            SyncAStarFromGrid();
        }

        PlaceTurretAt(new GridCoord(2, 0), TurretKind.SunTower);
        PlaceTurretAt(new GridCoord(1, 0), TurretKind.Cannon);
        PlaceTurretAt(new GridCoord(0, 0), TurretKind.RainTower);

        CommandHighPriest(new GridCoord(-1, 0));
        _statusMessage = "Skirmish demo active! Turrets engaging Player 2";
        UpdateGhostPreview();
        UpdateHud();
    }

    private void PlaceTurretAt(GridCoord coord, TurretKind kind)
    {
        if (_turretsRoot is null)
        {
            return;
        }

        GridCoord[] existingCoords = _turrets.Select(t => t.Instance.Coord).ToArray();
        TurretPlacementResult result = TurretPlacementValidator.TryPlace(
            _grid,
            coord,
            PlayerOwnerId,
            kind,
            existingCoords,
            _economy);

        if (!result.IsValid)
        {
            return;
        }

        TurretInstance instance = new(_nextTurretId++, PlayerOwnerId, coord, kind);
        Node3D holder = new()
        {
            Name = $"Turret_{instance.Id}_{kind}",
            Position = new Vector3(coord.X, 0f, coord.Y),
        };

        if (_turretScenes.TryGetValue(kind, out PackedScene? scene) && scene?.Instantiate() is Node3D model)
        {
            ApplyTurretMetalMaterial(model);
            holder.AddChild(model);
        }

        _turretsRoot.AddChild(holder);
        _turrets.Add(new TurretVisualState { Instance = instance, Node = holder });
    }

    private void LoadAssets()
    {
        _islandScene = ResourceLoader.Load<PackedScene>("res://assets/models/island_tile.glb");
        _bridgeScene = ResourceLoader.Load<PackedScene>("res://assets/models/bridge_tile.glb");
        _geyserScene = ResourceLoader.Load<PackedScene>("res://assets/models/geyser_pedestal.glb");
        _templeScene = ResourceLoader.Load<PackedScene>("res://assets/models/temple.glb");
        _harvesterScene = ResourceLoader.Load<PackedScene>("res://assets/models/unit_harvester.glb");
        _priestScene = ResourceLoader.Load<PackedScene>("res://assets/models/unit_high_priest.glb");

        _turretScenes[TurretKind.Cannon] = ResourceLoader.Load<PackedScene>("res://assets/models/turret_cannon.glb");
        _turretScenes[TurretKind.DiscThrower] = ResourceLoader.Load<PackedScene>("res://assets/models/turret_disc.glb");
        _turretScenes[TurretKind.SunTower] = ResourceLoader.Load<PackedScene>("res://assets/models/turret_sun.glb");
        _turretScenes[TurretKind.RainTower] = ResourceLoader.Load<PackedScene>("res://assets/models/turret_rain.glb");
        _turretScenes[TurretKind.WindTower] = ResourceLoader.Load<PackedScene>("res://assets/models/turret_wind.glb");

        _islandStoneMat = ResourceLoader.Load<StandardMaterial3D>("res://assets/materials/island_stone.tres");
        _bridgeDeckMat = ResourceLoader.Load<StandardMaterial3D>("res://assets/materials/bridge_deck.tres");
        _turretMetalMat = ResourceLoader.Load<StandardMaterial3D>("res://assets/materials/turret_metal.tres");

        Shader ghostShader = ResourceLoader.Load<Shader>("res://assets/shaders/bridge_ghost.gdshader");
        _ghostMaterial = new ShaderMaterial { Shader = ghostShader };

        Shader beamShader = ResourceLoader.Load<Shader>("res://assets/shaders/storm_geyser.gdshader");
        _geyserBeamMaterial = new ShaderMaterial { Shader = beamShader };

        _lightningShader = ResourceLoader.Load<Shader>("res://assets/shaders/lightning_arc.gdshader");
    }

    private void SetupCamera()
    {
        _camera = new Camera3D
        {
            Name = "IsometricCamera",
            Fov = 38.0f,
            Near = 0.1f,
            Far = 160.0f,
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
        float yawRad = Mathf.DegToRad(45.0f);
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

    private void SetupHud()
    {
        CanvasLayer layer = new() { Name = "HudLayer" };
        AddChild(layer);

        PanelContainer panel = new() { Position = new Vector2(16, 16) };
        StyleBoxFlat style = new()
        {
            BgColor = new Color(0.06f, 0.10f, 0.18f, 0.82f),
            CornerRadiusTopLeft = 8,
            CornerRadiusTopRight = 8,
            CornerRadiusBottomLeft = 8,
            CornerRadiusBottomRight = 8,
            ContentMarginLeft = 14,
            ContentMarginRight = 14,
            ContentMarginTop = 10,
            ContentMarginBottom = 10,
            BorderWidthLeft = 1,
            BorderWidthTop = 1,
            BorderWidthRight = 1,
            BorderWidthBottom = 1,
            BorderColor = new Color(0.32f, 0.72f, 0.90f, 0.55f),
        };
        panel.AddThemeStyleboxOverride("panel", style);
        layer.AddChild(panel);

        _hudLabel = new Label();
        _hudLabel.AddThemeFontSizeOverride("font_size", 14);
        _hudLabel.AddThemeColorOverride("font_color", new Color(0.92f, 0.96f, 1.0f));
        panel.AddChild(_hudLabel);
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
                ApplyMaterialToMeshSurface(islandMesh, surfaceIndex: 0, _islandStoneMat);
                holder.AddChild(islandMesh);
            }

            if (tile.OwnerId is 1 or 2)
            {
                AddOwnerRim(holder, tile.OwnerId);
            }
        }
        else if (tile.Kind == TileKind.Bridge)
        {
            if (_bridgeScene?.Instantiate() is Node3D bridgeMesh)
            {
                ApplyMaterialByNodeName(bridgeMesh, "BridgeDeck", _bridgeDeckMat);
                holder.AddChild(bridgeMesh);
            }
        }

        if (tile.Kind == TileKind.Temple && _templeScene?.Instantiate() is Node3D templeMesh)
        {
            holder.AddChild(templeMesh);
        }

        if (tile.Kind == TileKind.Geyser)
        {
            if (_geyserScene?.Instantiate() is Node3D geyserMesh)
            {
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

    private void ApplyTurretMetalMaterial(Node root)
    {
        if (_turretMetalMat is null)
        {
            return;
        }

        if (root is MeshInstance3D mi && mi.Mesh is not null)
        {
            for (int s = 0; s < mi.Mesh.GetSurfaceCount(); s++)
            {
                Material? existing = mi.GetActiveMaterial(s);
                string matName = existing?.ResourceName ?? string.Empty;
                bool isEmissive = existing is BaseMaterial3D bm && bm.EmissionEnabled;
                bool isAccent = matName.Contains("Gold", StringComparison.OrdinalIgnoreCase) ||
                                matName.Contains("Bronze", StringComparison.OrdinalIgnoreCase) ||
                                matName.Contains("Ivory", StringComparison.OrdinalIgnoreCase) ||
                                matName.Contains("Glow", StringComparison.OrdinalIgnoreCase) ||
                                matName.Contains("Crystal", StringComparison.OrdinalIgnoreCase) ||
                                matName.Contains("Sun", StringComparison.OrdinalIgnoreCase) ||
                                matName.Contains("Pool", StringComparison.OrdinalIgnoreCase);

                if (!isEmissive && !isAccent && (matName.Contains("Steel", StringComparison.OrdinalIgnoreCase) ||
                                                matName.Contains("Iron", StringComparison.OrdinalIgnoreCase) ||
                                                matName.Contains("Stone", StringComparison.OrdinalIgnoreCase) ||
                                                matName.Contains("Dark", StringComparison.OrdinalIgnoreCase)))
                {
                    mi.SetSurfaceOverrideMaterial(s, _turretMetalMat);
                }
            }
        }

        foreach (Node child in root.GetChildren())
        {
            ApplyTurretMetalMaterial(child);
        }
    }

    private static void AddOwnerRim(Node3D holder, int ownerId)
    {
        Color rimColor = ownerId == 1
            ? new Color(0.24f, 0.76f, 1.0f, 0.72f)
            : new Color(1.0f, 0.44f, 0.26f, 0.72f);

        StandardMaterial3D trimMat = new()
        {
            AlbedoColor = rimColor,
            Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
            Roughness = 0.5f,
        };

        const float thick = 0.065f;
        const float span = 0.96f;
        const float edgeOffset = 0.445f;
        const float y = 0.012f;

        BoxMesh nsMesh = new() { Size = new Vector3(span, 0.02f, thick) };
        BoxMesh ewMesh = new() { Size = new Vector3(thick, 0.02f, span - thick * 2f) };

        holder.AddChild(new MeshInstance3D { Mesh = nsMesh, MaterialOverride = trimMat, Position = new Vector3(0f, y, -edgeOffset) });
        holder.AddChild(new MeshInstance3D { Mesh = nsMesh, MaterialOverride = trimMat, Position = new Vector3(0f, y, edgeOffset) });
        holder.AddChild(new MeshInstance3D { Mesh = ewMesh, MaterialOverride = trimMat, Position = new Vector3(-edgeOffset, y, 0f) });
        holder.AddChild(new MeshInstance3D { Mesh = ewMesh, MaterialOverride = trimMat, Position = new Vector3(edgeOffset, y, 0f) });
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
                BridgePiece piece = CurrentPiece;
                BridgePlacementResult br = BridgePlacementValidator.Validate(_grid, piece, _hoverAnchor, PlayerOwnerId);
                cells = br.Cells;
                isValid = br.IsValid && _economy.CanAfford(PlayerOwnerId, piece.StormPowerCost);
                break;

            case BuildMode.Turret:
                GridCoord[] existingCoords = _turrets.Select(t => t.Instance.Coord).ToArray();
                TurretPlacementResult tr = TurretPlacementValidator.Validate(_grid, _hoverAnchor, PlayerOwnerId, existingCoords);
                TurretSpec spec = TurretCatalog.GetSpec(CurrentTurretKind);
                cells = [_hoverAnchor];
                isValid = tr.IsValid && _economy.CanAfford(PlayerOwnerId, spec.StormPowerCost);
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

    private void UpdateHud()
    {
        if (_hudLabel is null)
        {
            return;
        }

        int walkableCount = _grid.GetWalkableCoords().Count();
        float power = _economy.GetPower(PlayerOwnerId);

        string activeLine;
        string validity;

        switch (_mode)
        {
            case BuildMode.Bridge:
                BridgePiece piece = CurrentPiece;
                BridgePlacementResult br = BridgePlacementValidator.Validate(_grid, piece, _hoverAnchor, PlayerOwnerId);
                activeLine = $"Bridge: {piece.Kind}  |  Rot: {_rotationTurns * 90}°  |  Cost: {piece.StormPowerCost}";
                validity = br.IsValid ? "VALID" : $"BLOCKED ({br.Reason})";
                break;

            case BuildMode.Turret:
                TurretSpec spec = TurretCatalog.GetSpec(CurrentTurretKind);
                GridCoord[] existingCoords = _turrets.Select(t => t.Instance.Coord).ToArray();
                TurretPlacementResult tr = TurretPlacementValidator.Validate(_grid, _hoverAnchor, PlayerOwnerId, existingCoords);
                activeLine = $"Turret: {spec.Kind}  |  Range: {spec.RangeTiles:0.0}  |  Cost: {spec.StormPowerCost}";
                validity = tr.IsValid ? "VALID" : $"BLOCKED ({tr.Reason})";
                break;

            default:
                string posText = _playerPriest is null ? "?" : _playerPriest.CurrentCell.ToString();
                activeLine = $"High Priest at {posText}  |  Click neutral geyser to consecrate";
                validity = IsReachableByPriest(_hoverAnchor) ? "REACHABLE" : "UNREACHABLE";
                break;
        }

        _hudLabel.Text =
            $"NetStorm: Islands at War  |  Godot 4.8 (.NET 10)\n" +
            $"Mode: {_mode.ToString().ToUpperInvariant()}  |  Power: {power:0.0}  |  Walkable: {walkableCount}  |  Turrets: {_turrets.Count}\n" +
            $"{activeLine}\n" +
            $"Anchor: {_hoverAnchor}  |  {validity}\n" +
            $"Status: {_statusMessage}\n" +
            $"Controls: B Bridge | T Turret | P Priest | K Skirmish | LMB Act | R Rotate | Tab/1-7 Cycle | WASD Pan";
    }
}
