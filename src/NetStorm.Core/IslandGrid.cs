namespace NetStorm.Core;

public sealed class IslandGrid
{
    private readonly Dictionary<GridCoord, GridTile> _tiles = new();

    public IReadOnlyDictionary<GridCoord, GridTile> Tiles => _tiles;

    public bool TryGetTile(GridCoord coord, out GridTile? tile) => _tiles.TryGetValue(coord, out tile);

    public void SetTile(GridCoord coord, GridTile tile)
    {
        ArgumentNullException.ThrowIfNull(tile);
        if (tile.Kind == TileKind.Empty)
        {
            _tiles.Remove(coord);
            return;
        }

        _tiles[coord] = tile;
    }

    public bool RemoveTile(GridCoord coord) => _tiles.Remove(coord);

    public bool IsOccupied(GridCoord coord) => _tiles.ContainsKey(coord);

    public bool IsWalkable(GridCoord coord) =>
        _tiles.TryGetValue(coord, out GridTile? tile) && tile.IsWalkable;

    public bool IsAdjacentToOwnedTile(GridCoord coord, int ownerId)
    {
        foreach (GridCoord neighbor in coord.Neighbors4())
        {
            if (_tiles.TryGetValue(neighbor, out GridTile? tile) && tile.OwnerId == ownerId)
            {
                return true;
            }
        }

        return false;
    }

    public IEnumerable<GridCoord> GetWalkableCoords() =>
        _tiles.Where(kv => kv.Value.IsWalkable).Select(kv => kv.Key);

    public static IslandGrid CreateStarterMap()
    {
        IslandGrid grid = new();

        // Player 1 island (owner 1) centered at (-4, 0)
        StampIrregularIsland(grid, center: new GridCoord(-4, 0), ownerId: 1);
        grid.SetTile(new GridCoord(-4, 0), new GridTile(TileKind.Geyser, OwnerId: 1, GeyserState.Active));

        // Player 2 island (owner 2) centered at (5, 0)
        StampIrregularIsland(grid, center: new GridCoord(5, 0), ownerId: 2);
        grid.SetTile(new GridCoord(5, 0), new GridTile(TileKind.Geyser, OwnerId: 2, GeyserState.Active));

        // Neutral central mini-isle (owner 0) at (0, -3)..(1, -2)
        for (int x = 0; x <= 1; x++)
        {
            for (int y = -3; y <= -2; y++)
            {
                grid.SetTile(new GridCoord(x, y), new GridTile(TileKind.Island, OwnerId: 0));
            }
        }
        grid.SetTile(new GridCoord(0, -3), new GridTile(TileKind.Geyser, OwnerId: 0, GeyserState.Dormant));

        return grid;
    }

    private static void StampIrregularIsland(IslandGrid grid, GridCoord center, int ownerId)
    {
        for (int dx = -2; dx <= 2; dx++)
        {
            for (int dy = -2; dy <= 2; dy++)
            {
                // Trim three corners for an organic silhouette
                bool isTrimmedCorner =
                    (dx == -2 && dy == -2) ||
                    (dx == 2 && dy == -2) ||
                    (dx == -2 && dy == 2);

                if (isTrimmedCorner)
                {
                    continue;
                }

                grid.SetTile(center + new GridCoord(dx, dy), new GridTile(TileKind.Island, ownerId));
            }
        }
    }
}
