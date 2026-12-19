using NetStorm.Core;
using Xunit;

namespace NetStorm.Core.Tests;

public sealed class BridgePlacementTests
{
    [Fact]
    public void TryPlace_ValidConnectedPiece_MarksCellsWalkableAndDeductsPower()
    {
        IslandGrid grid = IslandGrid.CreateStarterMap();
        StormEconomy economy = new(startingPower: 100f);
        BridgePiece piece = BridgePiece.Create(BridgeShapeKind.Line4);

        // Player 1 island ends at x = -2 on y = 0, so anchor at (0, 0) puts cells at (-1,0)..(2,0)
        BridgePlacementResult result = BridgePlacementValidator.TryPlace(grid, piece, new GridCoord(0, 0), ownerId: 1, economy);

        Assert.True(result.IsValid);
        Assert.Equal(80f, economy.GetPower(1));
        foreach (GridCoord cell in result.Cells)
        {
            Assert.True(grid.IsWalkable(cell));
            Assert.True(grid.TryGetTile(cell, out GridTile? tile));
            Assert.Equal(TileKind.Bridge, tile!.Kind);
            Assert.Equal(1, tile.OwnerId);
        }
    }

    [Fact]
    public void Validate_DisconnectedPiece_IsRejected()
    {
        IslandGrid grid = IslandGrid.CreateStarterMap();
        BridgePiece piece = BridgePiece.Create(BridgeShapeKind.Square2x2);

        BridgePlacementResult result = BridgePlacementValidator.Validate(grid, piece, new GridCoord(0, 8), ownerId: 1);

        Assert.False(result.IsValid);
        Assert.Contains("connect", result.Reason, StringComparison.OrdinalIgnoreCase);
    }

    [Fact]
    public void Validate_OverlappingOccupiedTile_IsRejected()
    {
        IslandGrid grid = IslandGrid.CreateStarterMap();
        BridgePiece piece = BridgePiece.Create(BridgeShapeKind.Line4);

        BridgePlacementResult result = BridgePlacementValidator.Validate(grid, piece, new GridCoord(-2, 0), ownerId: 1);

        Assert.False(result.IsValid);
        Assert.Contains("occupied", result.Reason, StringComparison.OrdinalIgnoreCase);
    }

    [Fact]
    public void TryPlace_InsufficientStormPower_IsRejectedAndLeavesGridUnchanged()
    {
        IslandGrid grid = IslandGrid.CreateStarterMap();
        StormEconomy economy = new(startingPower: 10f);
        BridgePiece piece = BridgePiece.Create(BridgeShapeKind.LShape);

        BridgePlacementResult result = BridgePlacementValidator.TryPlace(grid, piece, new GridCoord(0, 0), ownerId: 1, economy);

        Assert.False(result.IsValid);
        Assert.Equal(10f, economy.GetPower(1));
        Assert.False(grid.IsOccupied(new GridCoord(0, 0)));
    }
}
