namespace NetStorm.Core;

public sealed record TurretSpec(
    TurretKind Kind,
    int StormPowerCost,
    float RangeTiles,
    float ChargeSeconds,
    float CooldownSeconds,
    float Damage);

public static class TurretCatalog
{
    public static TurretSpec GetSpec(TurretKind kind) => kind switch
    {
        TurretKind.Cannon => new(TurretKind.Cannon, 40, 5.5f, 0.55f, 1.1f, 20f),
        TurretKind.DiscThrower => new(TurretKind.DiscThrower, 55, 6.5f, 0.45f, 0.85f, 16f),
        TurretKind.SunTower => new(TurretKind.SunTower, 75, 7.5f, 0.85f, 1.5f, 38f),
        TurretKind.RainTower => new(TurretKind.RainTower, 70, 6.0f, 0.65f, 1.2f, 26f),
        TurretKind.WindTower => new(TurretKind.WindTower, 60, 6.0f, 0.50f, 0.95f, 18f),
        _ => throw new ArgumentOutOfRangeException(nameof(kind), kind, "Unknown turret kind."),
    };
}

public sealed class TurretInstance
{
    public TurretInstance(int id, int ownerId, GridCoord coord, TurretKind kind)
    {
        Id = id;
        OwnerId = ownerId;
        Coord = coord;
        Spec = TurretCatalog.GetSpec(kind);
        StateMachine = new TurretStateMachine(kind, Spec.ChargeSeconds, Spec.CooldownSeconds);
    }

    public int Id { get; }

    public int OwnerId { get; }

    public GridCoord Coord { get; }

    public TurretSpec Spec { get; }

    public TurretStateMachine StateMachine { get; }
}

public sealed record TurretPlacementResult(bool IsValid, string Reason);

public static class TurretPlacementValidator
{
    public static TurretPlacementResult Validate(
        IslandGrid grid,
        GridCoord coord,
        int ownerId,
        IReadOnlyCollection<GridCoord> existingTurretCoords)
    {
        ArgumentNullException.ThrowIfNull(grid);
        ArgumentNullException.ThrowIfNull(existingTurretCoords);

        if (!grid.TryGetTile(coord, out GridTile? tile) || tile is null)
        {
            return new TurretPlacementResult(false, $"Tile {coord} does not exist.");
        }

        if (tile.OwnerId != ownerId)
        {
            return new TurretPlacementResult(false, $"Tile {coord} is not owned by player {ownerId}.");
        }

        if (tile.Kind is not (TileKind.Island or TileKind.Bridge))
        {
            return new TurretPlacementResult(false, $"Cannot place turret on {tile.Kind} tile at {coord}.");
        }

        if (existingTurretCoords.Contains(coord))
        {
            return new TurretPlacementResult(false, $"Tile {coord} already has a turret.");
        }

        return new TurretPlacementResult(true, "Valid turret placement.");
    }

    public static TurretPlacementResult TryPlace(
        IslandGrid grid,
        GridCoord coord,
        int ownerId,
        TurretKind kind,
        IReadOnlyCollection<GridCoord> existingTurretCoords,
        StormEconomy? economy = null)
    {
        TurretPlacementResult validation = Validate(grid, coord, ownerId, existingTurretCoords);
        if (!validation.IsValid)
        {
            return validation;
        }

        TurretSpec spec = TurretCatalog.GetSpec(kind);
        if (economy is not null && !economy.CanAfford(ownerId, spec.StormPowerCost))
        {
            return new TurretPlacementResult(
                false,
                $"Insufficient Storm Power (need {spec.StormPowerCost}).");
        }

        economy?.TrySpend(ownerId, spec.StormPowerCost);
        return new TurretPlacementResult(true, "Turret placed.");
    }
}
