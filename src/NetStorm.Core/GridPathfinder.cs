namespace NetStorm.Core;

public static class GridPathfinder
{
    /// <summary>
    /// Computes a deterministic shortest 4-neighbor path across walkable tiles in <paramref name="grid"/>.
    /// Returns an empty list if <paramref name="start"/> or <paramref name="goal"/> is unwalkable or unreachable.
    /// </summary>
    public static IReadOnlyList<GridCoord> FindPath(IslandGrid grid, GridCoord start, GridCoord goal)
    {
        ArgumentNullException.ThrowIfNull(grid);

        if (!grid.IsWalkable(start) || !grid.IsWalkable(goal))
        {
            return Array.Empty<GridCoord>();
        }

        if (start == goal)
        {
            return [start];
        }

        Queue<GridCoord> frontier = new();
        Dictionary<GridCoord, GridCoord> cameFrom = new();
        HashSet<GridCoord> visited = new();

        frontier.Enqueue(start);
        visited.Add(start);

        while (frontier.Count > 0)
        {
            GridCoord current = frontier.Dequeue();

            foreach (GridCoord neighbor in current.Neighbors4())
            {
                if (!visited.Add(neighbor) || !grid.IsWalkable(neighbor))
                {
                    continue;
                }

                cameFrom[neighbor] = current;

                if (neighbor == goal)
                {
                    return ReconstructPath(cameFrom, start, goal);
                }

                frontier.Enqueue(neighbor);
            }
        }

        return Array.Empty<GridCoord>();
    }

    private static IReadOnlyList<GridCoord> ReconstructPath(
        Dictionary<GridCoord, GridCoord> cameFrom,
        GridCoord start,
        GridCoord goal)
    {
        List<GridCoord> path = new();
        GridCoord step = goal;
        path.Add(step);

        while (step != start)
        {
            step = cameFrom[step];
            path.Add(step);
        }

        path.Reverse();
        return path.AsReadOnly();
    }
}
