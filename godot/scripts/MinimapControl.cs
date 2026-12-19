using System;
using System.Collections.Generic;
using Godot;
using NetStorm.Core;

namespace NetStorm.Godot;

public sealed record MinimapTileEntry(GridCoord Coord, TileKind Kind, int OwnerId, GeyserState Geyser);

public sealed record MinimapUnitEntry(Vector2 GridPos, int OwnerId, bool IsPriest, bool IsStunned);

public sealed record MinimapPingEntry(Vector2 GridPos, Color Color, float RemainingRatio);

public sealed record MinimapSnapshot(
    IReadOnlyList<MinimapTileEntry> Tiles,
    IReadOnlyList<MinimapUnitEntry> Units,
    IReadOnlyList<MinimapPingEntry> Pings,
    Vector2 CameraGridCenter,
    float CameraZoomRadius);

/// <summary>
/// Tactical "Nimbus Radar" minimap control rendering floating islands, bridges, geysers,
/// temples, units, combat pings, and the camera viewport reticle with click/drag pan support.
/// </summary>
public partial class MinimapControl : Control
{
    private const float HeaderHeight = 20f;
    private const float InnerPadding = 8f;
    private const float BoundsMarginTiles = 2.5f;
    private const float MinGridSpan = 12f;

    private static readonly Color PanelBg = new(0.06f, 0.09f, 0.14f, 0.88f);
    private static readonly Color RadarWellBg = new(0.035f, 0.055f, 0.092f, 0.90f);
    private static readonly Color AntiqueBronze = Color.FromHtml("#B88D4A");
    private static readonly Color BrightBronze = Color.FromHtml("#E5B45B");
    private static readonly Color MutedBronze = new(0.722f, 0.553f, 0.290f, 0.45f);
    private static readonly Color GoldAccent = Color.FromHtml("#F5C451");

    private static readonly Color PlayerTileColor = new(0.16f, 0.78f, 0.72f, 0.95f);
    private static readonly Color EnemyTileColor = new(0.84f, 0.26f, 0.29f, 0.95f);
    private static readonly Color NeutralTileColor = new(0.43f, 0.51f, 0.34f, 0.92f);
    private static readonly Color BridgeTileColor = new(0.79f, 0.65f, 0.45f, 0.94f);
    private static readonly Color GeyserActiveColor = new(0.24f, 0.92f, 0.88f, 1.0f);
    private static readonly Color GeyserDormantColor = new(0.22f, 0.62f, 0.68f, 0.85f);
    private static readonly Color GeyserDepletedColor = new(0.32f, 0.38f, 0.44f, 0.75f);

    private static readonly Color PlayerUnitColor = new(0.31f, 0.82f, 1.0f, 1.0f);
    private static readonly Color EnemyUnitColor = new(1.0f, 0.34f, 0.34f, 1.0f);

    public event Action<Vector2>? CameraJumpRequested;

    private MinimapSnapshot? _snapshot;
    private bool _isDragging;

    public MinimapControl()
    {
        CustomMinimumSize = new Vector2(216f, 174f);
        MouseFilter = MouseFilterEnum.Stop;
        MouseDefaultCursorShape = CursorShape.Cross;
        ClipContents = true;
    }

    public void UpdateSnapshot(MinimapSnapshot snapshot)
    {
        ArgumentNullException.ThrowIfNull(snapshot);
        _snapshot = snapshot;
        QueueRedraw();
    }

    public override void _Process(double delta)
    {
        if (Visible && _snapshot is not null)
        {
            QueueRedraw();
        }
    }

    public override void _GuiInput(InputEvent @event)
    {
        if (@event is InputEventMouseButton mouseButton && mouseButton.ButtonIndex == MouseButton.Left)
        {
            if (mouseButton.Pressed)
            {
                if (new Rect2(Vector2.Zero, Size).HasPoint(mouseButton.Position))
                {
                    _isDragging = true;
                    EmitJumpForLocalPosition(mouseButton.Position);
                    AcceptEvent();
                }
            }
            else if (_isDragging)
            {
                _isDragging = false;
                AcceptEvent();
            }

            return;
        }

        if (@event is InputEventMouseMotion mouseMotion && _isDragging)
        {
            if ((mouseMotion.ButtonMask & MouseButtonMask.Left) != 0)
            {
                EmitJumpForLocalPosition(mouseMotion.Position);
                AcceptEvent();
            }
            else
            {
                _isDragging = false;
            }
        }
    }

    public override void _Draw()
    {
        Rect2 fullRect = new(Vector2.Zero, Size);
        if (fullRect.Size.X <= 4f || fullRect.Size.Y <= 4f)
        {
            return;
        }

        // Panel background & gothic-bronze border
        DrawRect(fullRect, PanelBg, filled: true);
        DrawRect(new Rect2(1f, 1f, fullRect.Size.X - 2f, fullRect.Size.Y - 2f), AntiqueBronze, filled: false, width: 2f);
        DrawRect(new Rect2(4f, 4f, fullRect.Size.X - 8f, fullRect.Size.Y - 8f), MutedBronze, filled: false, width: 1f);

        ComputeTransform(out Rect2 mapRect, out Vector2 gridCenter, out float pixelsPerTile);
        DrawRect(mapRect, RadarWellBg, filled: true);
        DrawRect(mapRect, MutedBronze, filled: false, width: 1f);

        // Micro-caption at top-left
        Font? font = GetThemeDefaultFont();
        if (font is not null)
        {
            DrawString(
                font,
                new Vector2(InnerPadding + 1f, 15f),
                "NIMBUS RADAR",
                HorizontalAlignment.Left,
                -1f,
                9,
                BrightBronze);
        }

        float timeSec = Time.GetTicksMsec() / 1000f;
        float pulse = 0.5f + 0.5f * Mathf.Sin(timeSec * 4.5f);

        if (_snapshot is null)
        {
            return;
        }

        // 1. Tiles (islands, bridges, structures, geysers, temples)
        foreach (MinimapTileEntry tile in _snapshot.Tiles)
        {
            if (tile.Kind == TileKind.Empty)
            {
                continue;
            }

            Vector2 center = GridToPixel(new Vector2(tile.Coord.X, tile.Coord.Y), mapRect, gridCenter, pixelsPerTile);
            float tileSize = tile.Kind == TileKind.Bridge
                ? Mathf.Max(2.2f, pixelsPerTile * 0.80f)
                : Mathf.Max(2.6f, pixelsPerTile * 0.94f);

            Color baseColor = tile.Kind == TileKind.Bridge
                ? BridgeTileColor
                : GetOwnerTileColor(tile.OwnerId);

            Rect2 tileRect = new(center - new Vector2(tileSize * 0.5f, tileSize * 0.5f), new Vector2(tileSize, tileSize));
            DrawRect(tileRect, baseColor, filled: true);

            if (tile.Kind == TileKind.Structure)
            {
                float pipSize = Mathf.Max(1.6f, tileSize * 0.48f);
                Rect2 pipRect = new(center - new Vector2(pipSize * 0.5f, pipSize * 0.5f), new Vector2(pipSize, pipSize));
                DrawRect(pipRect, new Color(1f, 0.96f, 0.85f, 0.85f), filled: true);
            }
            else if (tile.Kind == TileKind.Temple)
            {
                float r = Mathf.Max(3.6f, tileSize * 0.72f);
                Vector2[] diamond =
                [
                    center + new Vector2(0f, -r),
                    center + new Vector2(r, 0f),
                    center + new Vector2(0f, r),
                    center + new Vector2(-r, 0f),
                ];
                DrawColoredPolygon(diamond, GoldAccent);
                DrawPolyline(
                    [diamond[0], diamond[1], diamond[2], diamond[3], diamond[0]],
                    new Color(0.18f, 0.12f, 0.04f, 0.9f),
                    1.0f);
            }

            if (tile.Kind == TileKind.Geyser || tile.Geyser != GeyserState.None)
            {
                DrawGeyserMarker(center, tileSize, tile.Geyser, pulse);
            }
        }

        // 2. Units
        foreach (MinimapUnitEntry unit in _snapshot.Units)
        {
            Vector2 pos = GridToPixel(unit.GridPos, mapRect, gridCenter, pixelsPerTile);
            Color dotColor = unit.OwnerId == 1 ? PlayerUnitColor : EnemyUnitColor;
            float radius = unit.IsPriest ? 3.2f : 2.3f;

            DrawCircle(pos, radius, dotColor);

            if (unit.IsPriest)
            {
                DrawArc(pos, radius + 1.6f, 0f, Mathf.Tau, 16, GoldAccent, 1.5f, antialiased: true);
            }

            if (unit.IsStunned)
            {
                float stunRadius = radius + 2.4f + pulse * 2.5f;
                Color stunColor = new(1f, 1f, 1f, 0.45f + pulse * 0.55f);
                DrawArc(pos, stunRadius, 0f, Mathf.Tau, 16, stunColor, 1.4f, antialiased: true);
            }
        }

        // 3. Expanding combat ping rings
        foreach (MinimapPingEntry ping in _snapshot.Pings)
        {
            float ratio = Mathf.Clamp(ping.RemainingRatio, 0f, 1f);
            if (ratio <= 0.001f)
            {
                continue;
            }

            Vector2 pos = GridToPixel(ping.GridPos, mapRect, gridCenter, pixelsPerTile);
            float progress = 1f - ratio;
            float radius = Mathf.Lerp(3.0f, 18.0f, progress);
            Color ringColor = new(ping.Color.R, ping.Color.G, ping.Color.B, ping.Color.A * ratio);
            DrawArc(pos, radius, 0f, Mathf.Tau, 24, ringColor, 1.8f, antialiased: true);
        }

        // 4. Camera viewport reticle
        Vector2 camCenter = GridToPixel(_snapshot.CameraGridCenter, mapRect, gridCenter, pixelsPerTile);
        float halfW = Mathf.Clamp(_snapshot.CameraZoomRadius * pixelsPerTile, 10f, mapRect.Size.X * 0.48f);
        float halfH = Mathf.Clamp(halfW * 0.72f, 8f, mapRect.Size.Y * 0.48f);

        Rect2 reticle = new(camCenter - new Vector2(halfW, halfH), new Vector2(halfW * 2f, halfH * 2f));
        Rect2 clippedReticle = reticle.Intersection(mapRect);
        if (clippedReticle.HasArea())
        {
            DrawRect(clippedReticle, new Color(GoldAccent.R, GoldAccent.G, GoldAccent.B, 0.78f), filled: false, width: 1.3f);
        }
    }

    private void DrawGeyserMarker(Vector2 center, float tileSize, GeyserState state, float pulse)
    {
        float radius = Mathf.Max(2.0f, tileSize * 0.42f);
        switch (state)
        {
            case GeyserState.Active:
            {
                Color core = GeyserActiveColor.Lerp(Colors.White, pulse * 0.35f);
                DrawCircle(center, radius, core);
                DrawArc(center, radius + 1.2f + pulse * 1.6f, 0f, Mathf.Tau, 14,
                    new Color(GeyserActiveColor.R, GeyserActiveColor.G, GeyserActiveColor.B, 0.35f + pulse * 0.45f),
                    1.1f, antialiased: true);
                break;
            }
            case GeyserState.Dormant:
                DrawCircle(center, radius * 0.9f, new Color(GeyserDormantColor.R, GeyserDormantColor.G, GeyserDormantColor.B, 0.65f + pulse * 0.25f));
                break;
            case GeyserState.Depleted:
                DrawCircle(center, radius * 0.8f, GeyserDepletedColor);
                break;
        }
    }

    private void EmitJumpForLocalPosition(Vector2 localPos)
    {
        ComputeTransform(out Rect2 mapRect, out Vector2 gridCenter, out float pixelsPerTile);
        Vector2 clamped = new(
            Mathf.Clamp(localPos.X, mapRect.Position.X, mapRect.End.X),
            Mathf.Clamp(localPos.Y, mapRect.Position.Y, mapRect.End.Y));
        Vector2 gridPos = PixelToGrid(clamped, mapRect, gridCenter, pixelsPerTile);
        CameraJumpRequested?.Invoke(gridPos);
    }

    private void ComputeTransform(out Rect2 mapRect, out Vector2 gridCenter, out float pixelsPerTile)
    {
        mapRect = new Rect2(
            InnerPadding,
            HeaderHeight,
            Mathf.Max(16f, Size.X - InnerPadding * 2f),
            Mathf.Max(16f, Size.Y - HeaderHeight - InnerPadding));

        if (_snapshot is null || _snapshot.Tiles.Count == 0)
        {
            gridCenter = _snapshot?.CameraGridCenter ?? Vector2.Zero;
            pixelsPerTile = Mathf.Min(mapRect.Size.X, mapRect.Size.Y) / MinGridSpan;
            return;
        }

        float minX = float.MaxValue;
        float maxX = float.MinValue;
        float minY = float.MaxValue;
        float maxY = float.MinValue;

        foreach (MinimapTileEntry tile in _snapshot.Tiles)
        {
            if (tile.Kind == TileKind.Empty)
            {
                continue;
            }

            minX = Mathf.Min(minX, tile.Coord.X);
            maxX = Mathf.Max(maxX, tile.Coord.X);
            minY = Mathf.Min(minY, tile.Coord.Y);
            maxY = Mathf.Max(maxY, tile.Coord.Y);
        }

        if (minX > maxX)
        {
            gridCenter = _snapshot.CameraGridCenter;
            pixelsPerTile = Mathf.Min(mapRect.Size.X, mapRect.Size.Y) / MinGridSpan;
            return;
        }

        minX -= BoundsMarginTiles;
        maxX += BoundsMarginTiles;
        minY -= BoundsMarginTiles;
        maxY += BoundsMarginTiles;

        float spanX = Mathf.Max(maxX - minX, MinGridSpan);
        float spanY = Mathf.Max(maxY - minY, MinGridSpan);

        gridCenter = new Vector2((minX + maxX) * 0.5f, (minY + maxY) * 0.5f);
        pixelsPerTile = Mathf.Min(mapRect.Size.X / spanX, mapRect.Size.Y / spanY);
    }

    private static Vector2 GridToPixel(Vector2 gridPos, Rect2 mapRect, Vector2 gridCenter, float pixelsPerTile)
        => mapRect.GetCenter() + (gridPos - gridCenter) * pixelsPerTile;

    private static Vector2 PixelToGrid(Vector2 pixelPos, Rect2 mapRect, Vector2 gridCenter, float pixelsPerTile)
        => gridCenter + (pixelPos - mapRect.GetCenter()) / Mathf.Max(0.001f, pixelsPerTile);

    private static Color GetOwnerTileColor(int ownerId) => ownerId switch
    {
        1 => PlayerTileColor,
        > 1 => EnemyTileColor,
        _ => NeutralTileColor,
    };
}
