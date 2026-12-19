using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using NetStorm.Core;

namespace NetStorm.Godot;

public partial class GameWorld : Node3D
{
    private const int PlayerOwnerId = 1;
    private const float EconomyTickSeconds = 0.25f;
    private const int GridHalfExtent = 16;

    private static readonly BridgeShapeKind[] AllShapes = Enum.GetValues<BridgeShapeKind>();

    private readonly IslandGrid _grid = IslandGrid.CreateStarterMap();
    private readonly StormEconomy _economy = new();
    private readonly AStarGrid2D _astar = new();

    private readonly Dictionary<GridCoord, Node3D> _tileVisuals = new();
    private readonly List<MeshInstance3D> _ghostCells = new();

    private PackedScene? _islandScene;
    private PackedScene? _bridgeScene;
    private PackedScene? _geyserScene;

    private ShaderMaterial? _ghostMaterial;
    private ShaderMaterial? _geyserBeamMaterial;

    private Node3D? _tilesRoot;
    private Node3D? _ghostRoot;
    private Camera3D? _camera;
    private Label? _hudLabel;

    private Vector3 _cameraTarget = new(0.5f, 0f, -0.5f);
    private float _cameraDistance = 17.5f;
    private float _economyAccumulator;

    private int _shapeIndex = (int)BridgeShapeKind.LShape;
    private int _rotationTurns;
    private GridCoord _hoverAnchor = new(0, 0);
    private string _statusMessage = "Ready";

    private BridgePiece CurrentPiece =>
        BridgePiece.Create(AllShapes[_shapeIndex]).Rotate90(_rotationTurns);

    public override void _Ready()
    {
        LoadAssets();
        SetupEnvironmentAndLighting();
        SetupCamera();
        SetupCloudAbyss();
        SetupAStar();
        SetupHud();

        _tilesRoot = new Node3D { Name = "Tiles" };
        AddChild(_tilesRoot);

        _ghostRoot = new Node3D { Name = "BridgeGhost" };
        AddChild(_ghostRoot);

        RebuildAllTileVisuals();
        SyncAStarFromGrid();
        UpdateGhostPreview();
        UpdateHud();
    }

    public override void _PhysicsProcess(double delta)
    {
        _economyAccumulator += (float)delta;
        if (_economyAccumulator >= EconomyTickSeconds)
        {
            while (_economyAccumulator >= EconomyTickSeconds)
            {
                _economy.Tick(_grid, EconomyTickSeconds);
                _economyAccumulator -= EconomyTickSeconds;
            }
            UpdateHud();
        }
    }

    public override void _Process(double delta)
    {
        float dt = (float)delta;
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
                    TryPlaceCurrentBridge();
                }
                else if (button.ButtonIndex == MouseButton.Right)
                {
                    RotateBridgePiece();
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

    private void HandleKeyPress(Key keycode)
    {
        switch (keycode)
        {
            case Key.R:
                RotateBridgePiece();
                break;

            case Key.Tab:
                _shapeIndex = (_shapeIndex + 1) % AllShapes.Length;
                _statusMessage = $"Selected {AllShapes[_shapeIndex]}";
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
                _shapeIndex = (int)(keycode - Key.Key1);
                _statusMessage = $"Selected {AllShapes[_shapeIndex]}";
                UpdateGhostPreview();
                UpdateHud();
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

    private void LoadAssets()
    {
        _islandScene = ResourceLoader.Load<PackedScene>("res://assets/models/island_tile.glb");
        _bridgeScene = ResourceLoader.Load<PackedScene>("res://assets/models/bridge_tile.glb");
        _geyserScene = ResourceLoader.Load<PackedScene>("res://assets/models/geyser_pedestal.glb");

        Shader ghostShader = ResourceLoader.Load<Shader>("res://assets/shaders/bridge_ghost.gdshader");
        _ghostMaterial = new ShaderMaterial { Shader = ghostShader };

        Shader beamShader = ResourceLoader.Load<Shader>("res://assets/shaders/storm_geyser.gdshader");
        _geyserBeamMaterial = new ShaderMaterial { Shader = beamShader };
    }

    private void SetupEnvironmentAndLighting()
    {
        ProceduralSkyMaterial skyMat = new()
        {
            SkyTopColor = new Color(0.08f, 0.16f, 0.30f),
            SkyHorizonColor = new Color(0.38f, 0.56f, 0.74f),
            GroundHorizonColor = new Color(0.28f, 0.44f, 0.62f),
            GroundBottomColor = new Color(0.08f, 0.16f, 0.30f),
        };

        global::Godot.Environment env = new()
        {
            BackgroundMode = global::Godot.Environment.BGMode.Sky,
            Sky = new Sky { SkyMaterial = skyMat },
            AmbientLightSource = global::Godot.Environment.AmbientSource.Sky,
            AmbientLightEnergy = 0.55f,
            TonemapMode = global::Godot.Environment.ToneMapper.Filmic,
        };

        AddChild(new WorldEnvironment { Name = "WorldEnvironment", Environment = env });

        DirectionalLight3D sun = new()
        {
            Name = "SunLight",
            LightEnergy = 1.45f,
            LightColor = new Color(1.0f, 0.96f, 0.88f),
            ShadowEnabled = true,
            RotationDegrees = new Vector3(-52f, 38f, 0f),
        };
        AddChild(sun);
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

        // Classic 45-degree isometric orbit offset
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

    private void SetupCloudAbyss()
    {
        Shader cloudShader = ResourceLoader.Load<Shader>("res://assets/shaders/cloud_abyss.gdshader");
        ShaderMaterial cloudMat = new() { Shader = cloudShader };

        PlaneMesh plane = new()
        {
            Size = new Vector2(140f, 140f),
            SubdivideWidth = 1,
            SubdivideDepth = 1,
        };

        MeshInstance3D abyss = new()
        {
            Name = "CloudAbyss",
            Mesh = plane,
            MaterialOverride = cloudMat,
            Position = new Vector3(0f, -4.2f, 0f),
        };
        AddChild(abyss);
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
    }

    private void SetupHud()
    {
        CanvasLayer layer = new() { Name = "HudLayer" };
        AddChild(layer);

        PanelContainer panel = new()
        {
            Position = new Vector2(16, 16),
        };
        StyleBoxFlat style = new()
        {
            BgColor = new Color(0.06f, 0.10f, 0.18f, 0.80f),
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

        if (tile.Kind is TileKind.Island or TileKind.Geyser)
        {
            if (_islandScene?.Instantiate() is Node3D islandMesh)
            {
                holder.AddChild(islandMesh);
            }

            if (tile.OwnerId == 1 || tile.OwnerId == 2)
            {
                AddOwnerRim(holder, tile.OwnerId);
            }
        }
        else if (tile.Kind == TileKind.Bridge)
        {
            if (_bridgeScene?.Instantiate() is Node3D bridgeMesh)
            {
                holder.AddChild(bridgeMesh);
            }
        }

        if (tile.Kind == TileKind.Geyser)
        {
            if (_geyserScene?.Instantiate() is Node3D geyserMesh)
            {
                holder.AddChild(geyserMesh);
            }

            if (tile.Geyser == GeyserState.Active && _geyserBeamMaterial is not null)
            {
                CylinderMesh beam = new()
                {
                    TopRadius = 0.22f,
                    BottomRadius = 0.34f,
                    Height = 2.6f,
                    RadialSegments = 16,
                };
                holder.AddChild(new MeshInstance3D
                {
                    Name = "GeyserBeam",
                    Mesh = beam,
                    MaterialOverride = _geyserBeamMaterial,
                    Position = new Vector3(0f, 1.45f, 0f),
                });
            }
        }

        _tilesRoot.AddChild(holder);
        _tileVisuals[coord] = holder;
    }

    private static void AddOwnerRim(Node3D holder, int ownerId)
    {
        Color rimColor = ownerId == 1
            ? new Color(0.24f, 0.72f, 1.0f, 0.9f)
            : new Color(0.98f, 0.42f, 0.28f, 0.9f);

        BoxMesh marker = new() { Size = new Vector3(0.86f, 0.025f, 0.86f) };
        StandardMaterial3D mat = new()
        {
            AlbedoColor = rimColor,
            Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
            Roughness = 0.6f,
        };
        holder.AddChild(new MeshInstance3D
        {
            Mesh = marker,
            MaterialOverride = mat,
            Position = new Vector3(0f, 0.008f, 0f),
        });
    }

    private void UpdateGhostPreview()
    {
        if (_ghostRoot is null || _ghostMaterial is null)
        {
            return;
        }

        BridgePiece piece = CurrentPiece;
        BridgePlacementResult validation = BridgePlacementValidator.Validate(
            _grid,
            piece,
            _hoverAnchor,
            PlayerOwnerId);

        bool canPlace = validation.IsValid && _economy.CanAfford(PlayerOwnerId, piece.StormPowerCost);
        _ghostMaterial.SetShaderParameter("is_valid", canPlace);

        while (_ghostCells.Count < validation.Cells.Count)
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
            if (i < validation.Cells.Count)
            {
                GridCoord cell = validation.Cells[i];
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

        BridgePiece piece = CurrentPiece;
        BridgePlacementResult validation = BridgePlacementValidator.Validate(
            _grid,
            piece,
            _hoverAnchor,
            PlayerOwnerId);

        int walkableCount = _grid.GetWalkableCoords().Count();
        float power = _economy.GetPower(PlayerOwnerId);
        string validity = validation.IsValid ? "VALID" : $"BLOCKED ({validation.Reason})";

        _hudLabel.Text =
            $"NetStorm: Islands at War  |  Godot 4.8 (.NET 10)\n" +
            $"Storm Power: {power:0.0}   |   Walkable Tiles: {walkableCount}\n" +
            $"Bridge Piece: {piece.Kind}   |   Rotation: {_rotationTurns * 90}°   |   Cost: {piece.StormPowerCost}\n" +
            $"Anchor: {_hoverAnchor}   |   {validity}\n" +
            $"Status: {_statusMessage}\n" +
            $"Controls: LMB Place | R/RMB Rotate | Tab or 1-7 Shape | WASD Pan | Wheel Zoom";
    }
}
