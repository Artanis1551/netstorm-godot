using NetStorm.Core;
using Xunit;

namespace NetStorm.Core.Tests;

public sealed class GridPathfinderTests
{
    [Fact]
    public void FindPath_ConnectedTiles_ReturnsShortest4NeighborPath()
    {
        IslandGrid grid = IslandGrid.CreateStarterMap();
        GridCoord start = new(-5, -1); // Player 1 Temple (walkable)
        GridCoord goal = new(-4, 0);   // Player 1 Active Geyser (walkable)

        IReadOnlyList<GridCoord> path = GridPathfinder.FindPath(grid, start, goal);

        Assert.Equal(3, path.Count); // Manhattan distance 2 + 1
        Assert.Equal(start, path[0]);
        Assert.Equal(goal, path[^1]);
        for (int i = 1; i < path.Count; i++)
        {
            int manhattan = Math.Abs(path[i].X - path[i - 1].X) + Math.Abs(path[i].Y - path[i - 1].Y);
            Assert.Equal(1, manhattan);
            Assert.True(grid.IsWalkable(path[i]));
        }
    }

    [Fact]
    public void FindPath_SameWalkableStartAndGoal_ReturnsSingleElement()
    {
        IslandGrid grid = IslandGrid.CreateStarterMap();
        GridCoord start = new(-4, 0);

        IReadOnlyList<GridCoord> path = GridPathfinder.FindPath(grid, start, start);

        Assert.Equal([start], path);
    }

    [Fact]
    public void FindPath_BlockedByCloudGap_ReturnsEmpty()
    {
        IslandGrid grid = IslandGrid.CreateStarterMap();

        IReadOnlyList<GridCoord> path = GridPathfinder.FindPath(grid, new GridCoord(-4, 0), new GridCoord(5, 0));

        Assert.Empty(path);
    }

    [Fact]
    public void FindPath_BridgeConnectsIslands_FindsContinuousPath()
    {
        IslandGrid grid = IslandGrid.CreateStarterMap();
        BridgePiece line = BridgePiece.Create(BridgeShapeKind.Line4);

        // Player 1 island right edge at y=0 is x=-2. Anchor at (0,0) covers (-1,0)..(2,0).
        // Player 2 island left edge at y=0 is x=3.
        BridgePlacementResult placed = BridgePlacementValidator.TryPlace(grid, line, new GridCoord(0, 0), ownerId: 1);
        Assert.True(placed.IsValid);

        IReadOnlyList<GridCoord> path = GridPathfinder.FindPath(grid, new GridCoord(-4, 0), new GridCoord(5, 0));

        Assert.NotEmpty(path);
        Assert.Equal(new GridCoord(-4, 0), path[0]);
        Assert.Equal(new GridCoord(5, 0), path[^1]);
        Assert.Equal(10, path.Count); // x = -4..5 along y = 0
    }

    [Fact]
    public void FindPath_UnwalkableStartOrGoal_ReturnsEmpty()
    {
        IslandGrid grid = IslandGrid.CreateStarterMap();
        GridCoord emptyTile = new(0, 10);
        GridCoord structureTile = new(-3, 0);
        grid.SetTile(structureTile, new GridTile(TileKind.Structure, OwnerId: 1));

        Assert.Empty(GridPathfinder.FindPath(grid, emptyTile, new GridCoord(-4, 0)));
        Assert.Empty(GridPathfinder.FindPath(grid, new GridCoord(-4, 0), emptyTile));
        Assert.Empty(GridPathfinder.FindPath(grid, structureTile, new GridCoord(-4, 0)));
        Assert.Empty(GridPathfinder.FindPath(grid, new GridCoord(-4, 0), structureTile));
        Assert.Empty(GridPathfinder.FindPath(grid, emptyTile, emptyTile));
    }
}
