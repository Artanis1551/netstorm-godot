namespace NetStorm.Core;

public enum HarvesterState
{
    Idle,
    MovingToGeyser,
    Harvesting,
    ReturningToTemple,
    Depositing,
}

public sealed class HarvesterUnit
{
    public HarvesterUnit(
        int id,
        int ownerId,
        GridCoord startPosition,
        float maxCarryPower = 40f,
        float harvestRate = 20f)
    {
        ArgumentOutOfRangeException.ThrowIfNegativeOrZero(maxCarryPower);
        ArgumentOutOfRangeException.ThrowIfNegative(harvestRate);

        Id = id;
        OwnerId = ownerId;
        Position = startPosition;
        MaxCarryPower = maxCarryPower;
        HarvestRate = harvestRate;
        State = HarvesterState.Idle;
    }

    public int Id { get; }

    public int OwnerId { get; }

    public GridCoord Position { get; set; }

    public HarvesterState State { get; private set; }

    public float CarriedPower { get; private set; }

    public float MaxCarryPower { get; }

    public float HarvestRate { get; }

    public GridCoord? TargetCoord { get; set; }

    public float FrostSlowSeconds { get; private set; }

    public float MoveSpeedMultiplier => FrostSlowSeconds > 0f ? 0.55f : 1.0f;

    public void ApplyFrostSlow(float durationSeconds = 3.0f)
    {
        FrostSlowSeconds = MathF.Max(FrostSlowSeconds, MathF.Max(0f, durationSeconds));
    }

    public void TickStatusEffects(float dt)
    {
        FrostSlowSeconds = MathF.Max(0f, FrostSlowSeconds - MathF.Max(0f, dt));
    }

    /// <summary>
    /// Advances the harvester state machine for one simulation step.
    /// When arriving at the target temple in <see cref="HarvesterState.ReturningToTemple"/> (<paramref name="atTarget"/> is true),
    /// transitions through <see cref="HarvesterState.Depositing"/> and immediately deposits <see cref="CarriedPower"/> into
    /// <paramref name="economy"/>, resets <see cref="CarriedPower"/> to 0 and <see cref="TargetCoord"/> to null,
    /// returns to <see cref="HarvesterState.Idle"/>, and returns the deposited Storm Power amount.
    /// </summary>
    public float AdvanceWork(float deltaSeconds, bool atTarget, IslandGrid grid, StormEconomy economy)
    {
        ArgumentNullException.ThrowIfNull(grid);
        ArgumentNullException.ThrowIfNull(economy);

        float dt = MathF.Max(0f, deltaSeconds);

        switch (State)
        {
            case HarvesterState.Idle:
            {
                GridCoord? nearestGeyser = FindNearestTile(
                    grid,
                    Position,
                    (_, tile) => IsOwnedActiveGeyser(tile, OwnerId));

                if (nearestGeyser is GridCoord geyserCoord)
                {
                    TargetCoord = geyserCoord;
                    State = HarvesterState.MovingToGeyser;
                }

                return 0f;
            }

            case HarvesterState.MovingToGeyser:
            {
                if (!HasValidTarget(grid, TargetCoord, tile => IsOwnedActiveGeyser(tile, OwnerId)))
                {
                    TargetCoord = null;
                    State = HarvesterState.Idle;
                    return 0f;
                }

                if (atTarget)
                {
                    State = HarvesterState.Harvesting;
                }

                return 0f;
            }

            case HarvesterState.Harvesting:
            {
                if (!HasValidTarget(grid, TargetCoord, tile => IsOwnedActiveGeyser(tile, OwnerId)))
                {
                    TargetCoord = null;
                    State = HarvesterState.Idle;
                    return 0f;
                }

                CarriedPower = MathF.Min(MaxCarryPower, CarriedPower + HarvestRate * dt);

                if (CarriedPower >= MaxCarryPower)
                {
                    GridCoord? nearestTemple = FindNearestTile(
                        grid,
                        Position,
                        (_, tile) => IsOwnedTemple(tile, OwnerId));

                    if (nearestTemple is GridCoord templeCoord)
                    {
                        TargetCoord = templeCoord;
                        State = HarvesterState.ReturningToTemple;
                    }
                }

                return 0f;
            }

            case HarvesterState.ReturningToTemple:
            {
                if (!HasValidTarget(grid, TargetCoord, tile => IsOwnedTemple(tile, OwnerId)))
                {
                    TargetCoord = FindNearestTile(
                        grid,
                        Position,
                        (_, tile) => IsOwnedTemple(tile, OwnerId));

                    if (TargetCoord is null)
                    {
                        return 0f;
                    }
                }

                if (atTarget)
                {
                    State = HarvesterState.Depositing;
                    return CompleteDeposit(economy);
                }

                return 0f;
            }

            case HarvesterState.Depositing:
                return CompleteDeposit(economy);

            default:
                return 0f;
        }
    }

    private float CompleteDeposit(StormEconomy economy)
    {
        float deposited = CarriedPower;
        if (deposited > 0f)
        {
            economy.AddPower(OwnerId, deposited);
        }

        CarriedPower = 0f;
        TargetCoord = null;
        State = HarvesterState.Idle;
        return deposited;
    }

    private static bool IsOwnedActiveGeyser(GridTile tile, int ownerId) =>
        tile.Kind == TileKind.Geyser &&
        tile.Geyser == GeyserState.Active &&
        tile.OwnerId == ownerId;

    private static bool IsOwnedTemple(GridTile tile, int ownerId) =>
        tile.Kind == TileKind.Temple &&
        tile.OwnerId == ownerId;

    private static bool HasValidTarget(IslandGrid grid, GridCoord? target, Func<GridTile, bool> predicate) =>
        target is GridCoord coord &&
        grid.TryGetTile(coord, out GridTile? tile) &&
        tile is not null &&
        predicate(tile);

    private static GridCoord? FindNearestTile(
        IslandGrid grid,
        GridCoord origin,
        Func<GridCoord, GridTile, bool> predicate)
    {
        GridCoord? bestCoord = null;
        int bestDistance = int.MaxValue;

        foreach (KeyValuePair<GridCoord, GridTile> entry in grid.FindTiles(predicate))
        {
            GridCoord coord = entry.Key;
            if (GridPathfinder.FindPath(grid, origin, coord).Count == 0)
            {
                continue;
            }

            int distance = Math.Abs(coord.X - origin.X) + Math.Abs(coord.Y - origin.Y);

            if (distance < bestDistance ||
                (distance == bestDistance && bestCoord is GridCoord current && CompareCoords(coord, current) < 0))
            {
                bestDistance = distance;
                bestCoord = coord;
            }
        }

        return bestCoord;
    }

    private static int CompareCoords(GridCoord a, GridCoord b)
    {
        int cmpX = a.X.CompareTo(b.X);
        return cmpX != 0 ? cmpX : a.Y.CompareTo(b.Y);
    }
}

public sealed class HighPriestUnit
{
    public const float DefaultMaxHp = 120f;

    public HighPriestUnit(int id, int ownerId, GridCoord startPosition)
    {
        Id = id;
        OwnerId = ownerId;
        Position = startPosition;
        MaxHp = DefaultMaxHp;
        CurrentHp = MaxHp;
        State = PriestState.Active;
    }

    public int Id { get; }

    public int OwnerId { get; }

    public GridCoord Position { get; set; }

    public GridCoord? Destination { get; set; }

    public float MaxHp { get; }

    public float CurrentHp { get; private set; }

    public PriestState State { get; private set; }

    public int? CarriedByUnitId { get; private set; }

    public float FrostSlowSeconds { get; private set; }

    public float MoveSpeedMultiplier => FrostSlowSeconds > 0f ? 0.55f : 1.0f;

    public void ApplyFrostSlow(float durationSeconds = 3.0f)
    {
        FrostSlowSeconds = MathF.Max(FrostSlowSeconds, MathF.Max(0f, durationSeconds));
    }

    public void TickStatusEffects(float dt)
    {
        FrostSlowSeconds = MathF.Max(0f, FrostSlowSeconds - MathF.Max(0f, dt));
    }

    public void ApplyDamage(float amount)
    {
        ArgumentOutOfRangeException.ThrowIfNegative(amount);
        CurrentHp = MathF.Max(0f, CurrentHp - amount);
        if (CurrentHp <= 0f && State == PriestState.Active)
        {
            State = PriestState.Stunned;
        }
    }

    public void BeginCarry(int carrierUnitId)
    {
        State = PriestState.Carried;
        CarriedByUnitId = carrierUnitId;
    }

    public void PlaceOnAltar(GridCoord altarCoord)
    {
        Position = altarCoord;
        State = PriestState.OnAltar;
        CarriedByUnitId = null;
    }

    public void CompleteSacrifice()
    {
        State = PriestState.Sacrificed;
    }

    public bool TryConsecrateAtCurrentTile(IslandGrid grid)
    {
        ArgumentNullException.ThrowIfNull(grid);
        if (State != PriestState.Active)
        {
            return false;
        }

        return grid.TryConsecrateGeyser(Position, OwnerId);
    }
}
