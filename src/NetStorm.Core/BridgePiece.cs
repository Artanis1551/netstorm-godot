namespace NetStorm.Core;

public enum BridgeShapeKind
{
    Line4,
    LShape,
    JShape,
    TShape,
    SShape,
    ZShape,
    Square2x2,
}

public sealed class BridgePiece
{
    public const int DefaultStormPowerCost = 20;

    public BridgePiece(BridgeShapeKind kind, IEnumerable<GridCoord> offsets, int stormPowerCost = DefaultStormPowerCost)
    {
        ArgumentNullException.ThrowIfNull(offsets);
        GridCoord[] offsetArray = offsets.ToArray();
        if (offsetArray.Length == 0)
        {
            throw new ArgumentException("Bridge piece must contain at least one offset.", nameof(offsets));
        }

        Kind = kind;
        Offsets = Array.AsReadOnly(offsetArray);
        StormPowerCost = stormPowerCost;
    }

    public BridgeShapeKind Kind { get; }

    public int StormPowerCost { get; }

    public IReadOnlyList<GridCoord> Offsets { get; }

    public BridgePiece Rotate90(int quarterTurns = 1)
    {
        GridCoord[] rotated = Offsets.Select(o => o.Rotate90(quarterTurns)).ToArray();
        return new BridgePiece(Kind, rotated, StormPowerCost);
    }

    public IReadOnlyList<GridCoord> GetWorldCells(GridCoord anchor) =>
        Offsets.Select(o => anchor + o).ToArray();

    public static BridgePiece Create(BridgeShapeKind kind) => kind switch
    {
        BridgeShapeKind.Line4 => new(kind, [new(-1, 0), new(0, 0), new(1, 0), new(2, 0)]),
        BridgeShapeKind.LShape => new(kind, [new(-1, 0), new(0, 0), new(1, 0), new(1, 1)]),
        BridgeShapeKind.JShape => new(kind, [new(-1, 0), new(0, 0), new(1, 0), new(-1, 1)]),
        BridgeShapeKind.TShape => new(kind, [new(-1, 0), new(0, 0), new(1, 0), new(0, 1)]),
        BridgeShapeKind.SShape => new(kind, [new(0, 0), new(1, 0), new(-1, 1), new(0, 1)]),
        BridgeShapeKind.ZShape => new(kind, [new(-1, 0), new(0, 0), new(0, 1), new(1, 1)]),
        BridgeShapeKind.Square2x2 => new(kind, [new(0, 0), new(1, 0), new(0, 1), new(1, 1)]),
        _ => throw new ArgumentOutOfRangeException(nameof(kind), kind, "Unknown bridge shape."),
    };
}

public sealed record BridgePlacementResult(
    bool IsValid,
    string Reason,
    IReadOnlyList<GridCoord> Cells);

public static class BridgePlacementValidator
{
    public static BridgePlacementResult Validate(
        IslandGrid grid,
        BridgePiece piece,
        GridCoord anchor,
        int ownerId)
    {
        ArgumentNullException.ThrowIfNull(grid);
        ArgumentNullException.ThrowIfNull(piece);

        IReadOnlyList<GridCoord> cells = piece.GetWorldCells(anchor);
        bool connectedToOwned = false;

        foreach (GridCoord cell in cells)
        {
            if (grid.IsOccupied(cell))
            {
                return new BridgePlacementResult(false, $"Tile {cell} is already occupied.", cells);
            }

            if (grid.IsAdjacentToOwnedTile(cell, ownerId))
            {
                connectedToOwned = true;
            }
        }

        if (!connectedToOwned)
        {
            return new BridgePlacementResult(false, "Bridge must connect to an owned island or bridge.", cells);
        }

        return new BridgePlacementResult(true, "Valid placement.", cells);
    }

    public static BridgePlacementResult TryPlace(
        IslandGrid grid,
        BridgePiece piece,
        GridCoord anchor,
        int ownerId,
        StormEconomy? economy = null)
    {
        BridgePlacementResult result = Validate(grid, piece, anchor, ownerId);
        if (!result.IsValid)
        {
            return result;
        }

        if (economy is not null && !economy.CanAfford(ownerId, piece.StormPowerCost))
        {
            return new BridgePlacementResult(
                false,
                $"Insufficient Storm Power (need {piece.StormPowerCost}).",
                result.Cells);
        }

        if (economy is not null)
        {
            economy.TrySpend(ownerId, piece.StormPowerCost);
        }

        foreach (GridCoord cell in result.Cells)
        {
            grid.SetTile(cell, new GridTile(TileKind.Bridge, ownerId));
        }

        return new BridgePlacementResult(true, "Bridge placed.", result.Cells);
    }
}
