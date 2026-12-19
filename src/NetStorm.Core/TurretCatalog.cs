namespace NetStorm.Core;

public sealed record TurretSpec(
    TurretKind Kind,
    int StormPowerCost,
    float RangeTiles,
    float ChargeSeconds,
    float CooldownSeconds,
    float Damage,
    float MaxHp = 120f,
    FuryAlignment Fury = FuryAlignment.Sun,
    float RegenPerSecond = 0f,
    bool CanAttack = true,
    bool IsStructureUtility = false);

public static class TurretCatalog
{
    public const float WorkshopPowerPerSecond = 2.5f;

    public static int GetGolemCost(int ownedWorkshops) =>
        Math.Max(40, 65 - Math.Max(0, ownedWorkshops) * 15);

    public static TurretSpec GetSpec(TurretKind kind) => kind switch
    {
        TurretKind.Cannon => new(TurretKind.Cannon, 40, 5.5f, 0.55f, 1.1f, 20f, MaxHp: 125f, Fury: FuryAlignment.Sun),
        TurretKind.DiscThrower => new(TurretKind.DiscThrower, 55, 6.5f, 0.45f, 0.85f, 16f, MaxHp: 110f, Fury: FuryAlignment.Sun),
        TurretKind.SunTower => new(TurretKind.SunTower, 75, 7.5f, 0.85f, 1.5f, 38f, MaxHp: 140f, Fury: FuryAlignment.Sun),
        TurretKind.RainTower => new(TurretKind.RainTower, 70, 6.0f, 0.65f, 1.2f, 26f, MaxHp: 160f, Fury: FuryAlignment.Rain, RegenPerSecond: 6f),
        TurretKind.WindTower => new(TurretKind.WindTower, 60, 6.0f, 0.50f, 0.95f, 18f, MaxHp: 115f, Fury: FuryAlignment.Wind),
        TurretKind.Crossbow => new(TurretKind.Crossbow, 50, 6.0f, 0.30f, 0.55f, 12f, MaxHp: 100f, Fury: FuryAlignment.Wind),
        TurretKind.SunBlocker => new(TurretKind.SunBlocker, 25, 0f, 0f, 0f, 0f, MaxHp: 240f, Fury: FuryAlignment.Sun, CanAttack: false, IsStructureUtility: true),
        TurretKind.ThunderCannon => new(TurretKind.ThunderCannon, 110, 9.0f, 1.10f, 1.80f, 55f, MaxHp: 210f, Fury: FuryAlignment.Thunder),
        TurretKind.Whirlibase => new(TurretKind.Whirlibase, 70, 8.5f, 1.20f, 2.50f, 14f, MaxHp: 120f, Fury: FuryAlignment.Sun),
        TurretKind.SunWorkshop => new(TurretKind.SunWorkshop, 60, 0f, 0f, 0f, 0f, MaxHp: 160f, Fury: FuryAlignment.Sun, CanAttack: false, IsStructureUtility: true),
        TurretKind.Altar => new(TurretKind.Altar, 80, 0f, 0f, 0f, 0f, MaxHp: 220f, Fury: FuryAlignment.Sun, CanAttack: false, IsStructureUtility: true),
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
        CurrentHp = Spec.MaxHp;
    }

    public int Id { get; }

    public int OwnerId { get; }

    public GridCoord Coord { get; }

    public TurretSpec Spec { get; }

    public TurretStateMachine StateMachine { get; }

    public float MaxHp => Spec.MaxHp;

    public float CurrentHp { get; private set; }

    public bool IsDestroyed => CurrentHp <= 0f || StateMachine.State == TurretState.Destroyed;

    public float FrostSlowSeconds { get; private set; }

    public float EffectiveTickScale => FrostSlowSeconds > 0f ? 0.65f : 1.0f;

    public void ApplyFrostSlow(float durationSeconds = 3.0f)
    {
        if (IsDestroyed)
        {
            return;
        }

        float clamped = MathF.Max(0f, durationSeconds);
        FrostSlowSeconds = MathF.Max(FrostSlowSeconds, clamped);
    }

    public void TickStatusEffects(float dt)
    {
        FrostSlowSeconds = MathF.Max(0f, FrostSlowSeconds - MathF.Max(0f, dt));
    }

    public void ApplyDamage(float amount)
    {
        ArgumentOutOfRangeException.ThrowIfNegative(amount);
        if (IsDestroyed || amount == 0f)
        {
            return;
        }

        CurrentHp = MathF.Max(0f, CurrentHp - amount);
        if (CurrentHp <= 0f)
        {
            CurrentHp = 0f;
            StateMachine.Destroy();
        }
    }

    public void Heal(float amount)
    {
        ArgumentOutOfRangeException.ThrowIfNegative(amount);
        if (IsDestroyed || amount == 0f)
        {
            return;
        }

        CurrentHp = MathF.Min(MaxHp, CurrentHp + amount);
    }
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
