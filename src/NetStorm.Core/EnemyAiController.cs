namespace NetStorm.Core;

public enum AiProfile
{
    Passive,
    Harasser,
    Aggressive,
    Fortress,
}

public enum AiDifficulty
{
    Novice,
    HighPriest,
    StormLord,
}

public static class AiDifficultyExtensions
{
    public static float GetCadenceMultiplier(this AiDifficulty difficulty) => difficulty switch
    {
        AiDifficulty.Novice => 1.35f,
        AiDifficulty.HighPriest => 1.0f,
        AiDifficulty.StormLord => 0.72f,
        _ => throw new ArgumentOutOfRangeException(nameof(difficulty), difficulty, "Unknown AI difficulty."),
    };

    public static float GetIncomeMultiplier(this AiDifficulty difficulty) => difficulty switch
    {
        AiDifficulty.Novice => 0.80f,
        AiDifficulty.HighPriest => 1.0f,
        AiDifficulty.StormLord => 1.25f,
        _ => throw new ArgumentOutOfRangeException(nameof(difficulty), difficulty, "Unknown AI difficulty."),
    };
}

public sealed record AiActionResult(bool PlacedBridge, bool PlacedTurret, GridCoord? Anchor);

public sealed class EnemyAiController
{
    private readonly Random _rng;
    private readonly BridgeHand _bridgeHand;
    private float _elapsed;

    public EnemyAiController(
        AiProfile profile,
        int seed = 1337,
        float actionIntervalSeconds = 2.5f,
        AiDifficulty difficulty = AiDifficulty.HighPriest)
    {
        ArgumentOutOfRangeException.ThrowIfNegativeOrZero(actionIntervalSeconds);

        Profile = profile;
        Difficulty = difficulty;
        ActionIntervalSeconds = actionIntervalSeconds * difficulty.GetCadenceMultiplier();
        _rng = new Random(seed);
        _bridgeHand = new BridgeHand(seed);
    }

    public AiProfile Profile { get; }

    public AiDifficulty Difficulty { get; }

    public float ActionIntervalSeconds { get; }

    public AiActionResult Tick(
        float dt,
        IslandGrid grid,
        StormEconomy economy,
        IList<TurretInstance> turrets,
        int aiOwnerId,
        int playerOwnerId,
        IReadOnlyList<TurretKind> allowedTurrets)
    {
        ArgumentNullException.ThrowIfNull(grid);
        ArgumentNullException.ThrowIfNull(economy);
        ArgumentNullException.ThrowIfNull(turrets);
        ArgumentNullException.ThrowIfNull(allowedTurrets);

        if (Profile == AiProfile.Passive)
        {
            return new AiActionResult(false, false, null);
        }

        _elapsed += MathF.Max(0f, dt);
        if (_elapsed < ActionIntervalSeconds)
        {
            return new AiActionResult(false, false, null);
        }

        _elapsed -= ActionIntervalSeconds;

        List<GridCoord> targets = CollectTargets(grid, playerOwnerId);
        bool preferTurret = Profile switch
        {
            AiProfile.Fortress => _rng.NextDouble() < 0.75,
            AiProfile.Harasser => _rng.NextDouble() < 0.55,
            AiProfile.Aggressive => _rng.NextDouble() < 0.45,
            _ => false,
        };

        if (preferTurret)
        {
            AiActionResult turretResult = TryPlaceTurret(grid, economy, turrets, aiOwnerId, allowedTurrets, targets);
            if (turretResult.PlacedTurret)
            {
                return turretResult;
            }

            return TryPlaceBridge(grid, economy, aiOwnerId, targets);
        }

        AiActionResult bridgeResult = TryPlaceBridge(grid, economy, aiOwnerId, targets);
        if (bridgeResult.PlacedBridge)
        {
            return bridgeResult;
        }

        return TryPlaceTurret(grid, economy, turrets, aiOwnerId, allowedTurrets, targets);
    }

    private AiActionResult TryPlaceTurret(
        IslandGrid grid,
        StormEconomy economy,
        IList<TurretInstance> turrets,
        int aiOwnerId,
        IReadOnlyList<TurretKind> allowedTurrets,
        List<GridCoord> targets)
    {
        if (allowedTurrets.Count == 0)
        {
            return new AiActionResult(false, false, null);
        }

        float currentPower = economy.GetPower(aiOwnerId);
        List<TurretKind> affordableAttackTurrets = [];
        List<TurretKind> affordableAny = [];

        foreach (TurretKind kind in allowedTurrets)
        {
            TurretSpec spec = TurretCatalog.GetSpec(kind);
            if (spec.StormPowerCost > currentPower)
            {
                continue;
            }

            affordableAny.Add(kind);
            if (spec.CanAttack)
            {
                affordableAttackTurrets.Add(kind);
            }
        }

        List<TurretKind> pool = affordableAttackTurrets.Count > 0 ? affordableAttackTurrets : affordableAny;
        if (pool.Count == 0)
        {
            return new AiActionResult(false, false, null);
        }

        HashSet<GridCoord> occupiedTurrets = turrets.Where(t => !t.IsDestroyed).Select(t => t.Coord).ToHashSet();
        List<GridCoord> candidates = [];

        foreach (KeyValuePair<GridCoord, GridTile> entry in grid.Tiles)
        {
            if (entry.Value.OwnerId == aiOwnerId &&
                TurretPlacementValidator.Validate(grid, entry.Key, aiOwnerId, occupiedTurrets).IsValid)
            {
                candidates.Add(entry.Key);
            }
        }

        if (candidates.Count == 0)
        {
            return new AiActionResult(false, false, null);
        }

        candidates.Sort((a, b) =>
        {
            int distA = MinDistanceToTargets(a, targets);
            int distB = MinDistanceToTargets(b, targets);
            int cmp = distA.CompareTo(distB);
            return cmp != 0 ? cmp : CompareCoords(a, b);
        });

        int topCount = Math.Min(3, candidates.Count);
        GridCoord chosenCoord = candidates[_rng.Next(topCount)];
        TurretKind chosenKind = pool[_rng.Next(pool.Count)];

        TurretPlacementResult placement = TurretPlacementValidator.TryPlace(
            grid,
            chosenCoord,
            aiOwnerId,
            chosenKind,
            occupiedTurrets,
            economy);

        if (!placement.IsValid)
        {
            return new AiActionResult(false, false, null);
        }

        int nextId = turrets.Count == 0 ? 1 : turrets.Max(t => t.Id) + 1;
        turrets.Add(new TurretInstance(nextId, aiOwnerId, chosenCoord, chosenKind));
        return new AiActionResult(false, true, chosenCoord);
    }

    private AiActionResult TryPlaceBridge(
        IslandGrid grid,
        StormEconomy economy,
        int aiOwnerId,
        List<GridCoord> targets)
    {
        if (!economy.CanAfford(aiOwnerId, BridgePiece.DefaultStormPowerCost))
        {
            return new AiActionResult(false, false, null);
        }

        List<GridCoord> frontierAnchors = CollectFrontierAnchors(grid, aiOwnerId);
        if (frontierAnchors.Count == 0)
        {
            return new AiActionResult(false, false, null);
        }

        int slotIndex = _rng.Next(_bridgeHand.Slots.Count);
        _bridgeHand.SelectSlot(slotIndex);

        int bestScore = int.MaxValue;
        GridCoord? bestAnchor = null;
        BridgePiece? bestPiece = null;

        for (int rot = 0; rot < 4; rot++)
        {
            BridgePiece piece = _bridgeHand.GetActivePiece(rot);
            foreach (GridCoord frontier in frontierAnchors)
            {
                for (int dx = -2; dx <= 2; dx++)
                {
                    for (int dy = -2; dy <= 2; dy++)
                    {
                        GridCoord anchor = frontier + new GridCoord(dx, dy);
                        BridgePlacementResult validation = BridgePlacementValidator.Validate(grid, piece, anchor, aiOwnerId);
                        if (!validation.IsValid)
                        {
                            continue;
                        }

                        int minDist = int.MaxValue;
                        foreach (GridCoord cell in validation.Cells)
                        {
                            int d = MinDistanceToTargets(cell, targets);
                            if (d < minDist)
                            {
                                minDist = d;
                            }
                        }

                        if (minDist < bestScore ||
                            (minDist == bestScore && bestAnchor is GridCoord curBest && CompareCoords(anchor, curBest) < 0))
                        {
                            bestScore = minDist;
                            bestAnchor = anchor;
                            bestPiece = piece;
                        }
                    }
                }
            }
        }

        if (bestAnchor is null || bestPiece is null)
        {
            return new AiActionResult(false, false, null);
        }

        BridgePlacementResult placed = BridgePlacementValidator.TryPlace(grid, bestPiece, bestAnchor.Value, aiOwnerId, economy);
        if (!placed.IsValid)
        {
            return new AiActionResult(false, false, null);
        }

        _bridgeHand.ConsumeSelectedAndDraw();
        return new AiActionResult(true, false, bestAnchor.Value);
    }

    private static List<GridCoord> CollectTargets(IslandGrid grid, int playerOwnerId)
    {
        List<GridCoord> targets = [];
        foreach (KeyValuePair<GridCoord, GridTile> entry in grid.Tiles)
        {
            if ((entry.Value.Kind == TileKind.Geyser && entry.Value.Geyser == GeyserState.Dormant && entry.Value.OwnerId == 0) ||
                entry.Value.OwnerId == playerOwnerId)
            {
                targets.Add(entry.Key);
            }
        }

        targets.Sort(CompareCoords);
        return targets;
    }

    private static List<GridCoord> CollectFrontierAnchors(IslandGrid grid, int ownerId)
    {
        List<GridCoord> frontier = [];
        foreach (KeyValuePair<GridCoord, GridTile> entry in grid.Tiles)
        {
            if (entry.Value.OwnerId != ownerId)
            {
                continue;
            }

            foreach (GridCoord neighbor in entry.Key.Neighbors4())
            {
                if (!grid.IsOccupied(neighbor))
                {
                    frontier.Add(entry.Key);
                    break;
                }
            }
        }

        frontier.Sort(CompareCoords);
        return frontier;
    }

    private static int MinDistanceToTargets(GridCoord coord, List<GridCoord> targets)
    {
        if (targets.Count == 0)
        {
            return Math.Abs(coord.X) + Math.Abs(coord.Y);
        }

        int best = int.MaxValue;
        foreach (GridCoord target in targets)
        {
            int dist = Math.Abs(coord.X - target.X) + Math.Abs(coord.Y - target.Y);
            if (dist < best)
            {
                best = dist;
            }
        }

        return best;
    }

    private static int CompareCoords(GridCoord a, GridCoord b)
    {
        int cmpX = a.X.CompareTo(b.X);
        return cmpX != 0 ? cmpX : a.Y.CompareTo(b.Y);
    }
}
