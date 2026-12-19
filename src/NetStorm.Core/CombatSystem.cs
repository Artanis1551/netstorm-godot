namespace NetStorm.Core;

public sealed record CollapseResult(
    IReadOnlyList<GridCoord> CollapsedBridges,
    IReadOnlyList<int> DestroyedTurretIds);

public static class CombatSystem
{
    public const float DefaultBridgeHp = 60f;
    private const float SunBlockerInterceptionRadius = 0.75f;

    public static bool CanBeInterceptedBySunBlocker(TurretKind kind) =>
        kind is TurretKind.Cannon
            or TurretKind.DiscThrower
            or TurretKind.SunTower
            or TurretKind.ThunderCannon;

    public static TurretInstance? FindInterceptingSunBlocker(
        GridCoord attackerCoord,
        GridCoord targetCoord,
        int defenderOwnerId,
        IReadOnlyList<TurretInstance> turrets)
    {
        ArgumentNullException.ThrowIfNull(turrets);

        float dx = targetCoord.X - attackerCoord.X;
        float dy = targetCoord.Y - attackerCoord.Y;
        float segmentLengthSq = dx * dx + dy * dy;
        if (segmentLengthSq <= 0f)
        {
            return null;
        }

        float maxPerpSq = SunBlockerInterceptionRadius * SunBlockerInterceptionRadius;
        TurretInstance? best = null;
        float bestAttackerDistSq = float.MaxValue;
        float bestPerpSq = float.MaxValue;

        foreach (TurretInstance turret in turrets)
        {
            if (turret.IsDestroyed ||
                turret.OwnerId != defenderOwnerId ||
                turret.Spec.Kind != TurretKind.SunBlocker)
            {
                continue;
            }

            float px = turret.Coord.X - attackerCoord.X;
            float py = turret.Coord.Y - attackerCoord.Y;
            float t = (px * dx + py * dy) / segmentLengthSq;
            if (t <= 0f || t >= 1f)
            {
                continue;
            }

            float projX = t * dx;
            float projY = t * dy;
            float perpX = px - projX;
            float perpY = py - projY;
            float perpSq = perpX * perpX + perpY * perpY;
            if (perpSq > maxPerpSq)
            {
                continue;
            }

            float attackerDistSq = px * px + py * py;
            if (best is null ||
                attackerDistSq < bestAttackerDistSq ||
                (MathF.Abs(attackerDistSq - bestAttackerDistSq) < 1e-5f && perpSq < bestPerpSq) ||
                (MathF.Abs(attackerDistSq - bestAttackerDistSq) < 1e-5f &&
                 MathF.Abs(perpSq - bestPerpSq) < 1e-5f &&
                 CompareCoords(turret.Coord, best.Coord) < 0))
            {
                best = turret;
                bestAttackerDistSq = attackerDistSq;
                bestPerpSq = perpSq;
            }
        }

        return best;
    }

    public static bool TryRepairBridge(
        IslandGrid grid,
        Dictionary<GridCoord, float> bridgeHpMap,
        GridCoord coord,
        int ownerId,
        StormEconomy economy,
        int cost = 10,
        float healAmount = 30f)
    {
        ArgumentNullException.ThrowIfNull(grid);
        ArgumentNullException.ThrowIfNull(bridgeHpMap);
        ArgumentNullException.ThrowIfNull(economy);
        ArgumentOutOfRangeException.ThrowIfNegative(cost);
        ArgumentOutOfRangeException.ThrowIfNegative(healAmount);

        if (healAmount <= 0f)
        {
            return false;
        }

        if (!grid.TryGetTile(coord, out GridTile? tile) ||
            tile is null ||
            tile.Kind != TileKind.Bridge ||
            tile.OwnerId != ownerId)
        {
            return false;
        }

        float currentHp = bridgeHpMap.TryGetValue(coord, out float hp) ? hp : DefaultBridgeHp;
        if (currentHp >= DefaultBridgeHp)
        {
            return false;
        }

        if (!economy.TrySpend(ownerId, cost))
        {
            return false;
        }

        bridgeHpMap[coord] = MathF.Min(DefaultBridgeHp, currentHp + healAmount);
        return true;
    }

    public static GridCoord? FindHighestValueBridgeTarget(
        IslandGrid grid,
        IReadOnlyList<TurretInstance> turrets,
        GridCoord attackerCoord,
        float rangeTiles,
        int targetOwnerId)
    {
        ArgumentNullException.ThrowIfNull(grid);
        ArgumentNullException.ThrowIfNull(turrets);

        if (rangeTiles < 0f)
        {
            return null;
        }

        float rangeSq = rangeTiles * rangeTiles;
        List<GridCoord> allBridgeCoords = [];
        List<(GridCoord Coord, float DistSq)> candidates = [];

        foreach (KeyValuePair<GridCoord, GridTile> entry in grid.Tiles)
        {
            if (entry.Value.Kind != TileKind.Bridge)
            {
                continue;
            }

            allBridgeCoords.Add(entry.Key);

            if (entry.Value.OwnerId != targetOwnerId)
            {
                continue;
            }

            float dx = entry.Key.X - attackerCoord.X;
            float dy = entry.Key.Y - attackerCoord.Y;
            float distSq = dx * dx + dy * dy;
            if (distSq <= rangeSq)
            {
                candidates.Add((entry.Key, distSq));
            }
        }

        if (candidates.Count == 0)
        {
            return null;
        }

        List<TurretInstance> livingTurrets = [];
        foreach (TurretInstance turret in turrets)
        {
            if (!turret.IsDestroyed)
            {
                livingTurrets.Add(turret);
            }
        }

        GridCoord? bestCoord = null;
        int bestScore = -1;
        float bestDistSq = float.MaxValue;

        foreach ((GridCoord candidate, float distSq) in candidates)
        {
            HashSet<GridCoord> reachable = ComputeReachableFromAnchors(grid, excludedBridge: candidate);
            int score = 0;

            foreach (GridCoord bridgeCoord in allBridgeCoords)
            {
                if (bridgeCoord != candidate && !reachable.Contains(bridgeCoord))
                {
                    score++;
                }
            }

            foreach (TurretInstance turret in livingTurrets)
            {
                if (turret.Coord == candidate || !reachable.Contains(turret.Coord))
                {
                    score++;
                }
            }

            if (bestCoord is null ||
                score > bestScore ||
                (score == bestScore && distSq < bestDistSq) ||
                (score == bestScore && MathF.Abs(distSq - bestDistSq) < 1e-5f && CompareCoords(candidate, bestCoord.Value) < 0))
            {
                bestCoord = candidate;
                bestScore = score;
                bestDistSq = distSq;
            }
        }

        return bestCoord;
    }

    public static CollapseResult CollapseDisconnectedBridges(IslandGrid grid, IList<TurretInstance> turrets)
    {
        ArgumentNullException.ThrowIfNull(grid);
        ArgumentNullException.ThrowIfNull(turrets);

        HashSet<GridCoord> reachable = ComputeReachableFromAnchors(grid);

        List<GridCoord> collapsed = [];
        foreach (KeyValuePair<GridCoord, GridTile> entry in grid.Tiles)
        {
            if (entry.Value.Kind == TileKind.Bridge && !reachable.Contains(entry.Key))
            {
                collapsed.Add(entry.Key);
            }
        }

        collapsed.Sort(CompareCoords);

        HashSet<GridCoord> collapsedSet = [.. collapsed];
        foreach (GridCoord coord in collapsed)
        {
            grid.RemoveTile(coord);
        }

        List<int> destroyedTurretIds = [];
        foreach (TurretInstance turret in turrets)
        {
            if (collapsedSet.Contains(turret.Coord) && !turret.IsDestroyed)
            {
                turret.ApplyDamage(turret.MaxHp);
                destroyedTurretIds.Add(turret.Id);
            }
        }

        return new CollapseResult(collapsed.AsReadOnly(), destroyedTurretIds.AsReadOnly());
    }

    public static bool DamageBridge(
        IslandGrid grid,
        Dictionary<GridCoord, float> bridgeHpMap,
        GridCoord coord,
        float damage,
        IList<TurretInstance> turrets,
        out CollapseResult collapseResult)
    {
        ArgumentNullException.ThrowIfNull(grid);
        ArgumentNullException.ThrowIfNull(bridgeHpMap);
        ArgumentNullException.ThrowIfNull(turrets);
        ArgumentOutOfRangeException.ThrowIfNegative(damage);

        if (!grid.TryGetTile(coord, out GridTile? tile) || tile is null || tile.Kind != TileKind.Bridge)
        {
            collapseResult = new CollapseResult(Array.Empty<GridCoord>(), Array.Empty<int>());
            return false;
        }

        if (!bridgeHpMap.TryGetValue(coord, out float hp))
        {
            hp = DefaultBridgeHp;
        }

        hp -= damage;
        if (hp > 0f)
        {
            bridgeHpMap[coord] = hp;
            collapseResult = new CollapseResult(Array.Empty<GridCoord>(), Array.Empty<int>());
            return false;
        }

        grid.RemoveTile(coord);
        bridgeHpMap.Remove(coord);

        List<int> destroyedTurretIds = [];
        foreach (TurretInstance turret in turrets)
        {
            if (turret.Coord == coord && !turret.IsDestroyed)
            {
                turret.ApplyDamage(turret.MaxHp);
                destroyedTurretIds.Add(turret.Id);
            }
        }

        CollapseResult cascade = CollapseDisconnectedBridges(grid, turrets);
        foreach (GridCoord collapsedCoord in cascade.CollapsedBridges)
        {
            bridgeHpMap.Remove(collapsedCoord);
        }

        foreach (int turretId in cascade.DestroyedTurretIds)
        {
            if (!destroyedTurretIds.Contains(turretId))
            {
                destroyedTurretIds.Add(turretId);
            }
        }

        collapseResult = new CollapseResult(cascade.CollapsedBridges, destroyedTurretIds.AsReadOnly());
        return true;
    }

    private static HashSet<GridCoord> ComputeReachableFromAnchors(IslandGrid grid, GridCoord? excludedBridge = null)
    {
        HashSet<GridCoord> reachable = [];
        Queue<GridCoord> frontier = new();

        foreach (KeyValuePair<GridCoord, GridTile> entry in grid.Tiles)
        {
            if (IsSolidAnchor(entry.Value.Kind) && reachable.Add(entry.Key))
            {
                frontier.Enqueue(entry.Key);
            }
        }

        while (frontier.Count > 0)
        {
            GridCoord current = frontier.Dequeue();
            foreach (GridCoord neighbor in current.Neighbors4())
            {
                if ((excludedBridge is GridCoord ex && neighbor == ex) || reachable.Contains(neighbor))
                {
                    continue;
                }

                if (grid.TryGetTile(neighbor, out GridTile? tile) &&
                    tile is not null &&
                    (tile.Kind == TileKind.Bridge || IsSolidAnchor(tile.Kind)))
                {
                    reachable.Add(neighbor);
                    frontier.Enqueue(neighbor);
                }
            }
        }

        return reachable;
    }

    private static bool IsSolidAnchor(TileKind kind) =>
        kind is TileKind.Island or TileKind.Temple or TileKind.Geyser;

    private static int CompareCoords(GridCoord a, GridCoord b)
    {
        int cmpX = a.X.CompareTo(b.X);
        return cmpX != 0 ? cmpX : a.Y.CompareTo(b.Y);
    }
}
