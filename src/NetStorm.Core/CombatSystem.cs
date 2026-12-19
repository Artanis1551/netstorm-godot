namespace NetStorm.Core;

public sealed record CollapseResult(
    IReadOnlyList<GridCoord> CollapsedBridges,
    IReadOnlyList<int> DestroyedTurretIds);

public static class CombatSystem
{
    public const float DefaultBridgeHp = 60f;

    public static CollapseResult CollapseDisconnectedBridges(IslandGrid grid, IList<TurretInstance> turrets)
    {
        ArgumentNullException.ThrowIfNull(grid);
        ArgumentNullException.ThrowIfNull(turrets);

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
                if (reachable.Contains(neighbor))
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

    private static bool IsSolidAnchor(TileKind kind) =>
        kind is TileKind.Island or TileKind.Temple or TileKind.Geyser;

    private static int CompareCoords(GridCoord a, GridCoord b)
    {
        int cmpX = a.X.CompareTo(b.X);
        return cmpX != 0 ? cmpX : a.Y.CompareTo(b.Y);
    }
}
