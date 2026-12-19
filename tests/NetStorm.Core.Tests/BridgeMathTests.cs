using NetStorm.Core;
using Xunit;

namespace NetStorm.Core.Tests;

public sealed class BridgeMathTests
{
    [Fact]
    public void Rotate90_MatchesNetStormQuarterTurnFormula()
    {
        GridCoord coord = new(2, 1);

        Assert.Equal(new GridCoord(-1, 2), coord.Rotate90());
        Assert.Equal(new GridCoord(-2, -1), coord.Rotate90(2));
        Assert.Equal(new GridCoord(1, -2), coord.Rotate90(3));
        Assert.Equal(coord, coord.Rotate90(4));
        Assert.Equal(new GridCoord(1, -2), coord.Rotate90(-1));
    }

    [Fact]
    public void BridgePiece_Rotate90_TransformsEveryOffsetAndReturnsAfterFourTurns()
    {
        BridgePiece lShape = BridgePiece.Create(BridgeShapeKind.LShape);

        BridgePiece rotatedOnce = lShape.Rotate90();
        GridCoord[] expectedOnce = [new(0, -1), new(0, 0), new(0, 1), new(-1, 1)];
        Assert.Equal(expectedOnce, rotatedOnce.Offsets);

        BridgePiece rotatedFour = lShape.Rotate90(4);
        Assert.Equal(lShape.Offsets, rotatedFour.Offsets);
    }

    [Fact]
    public void BridgePiece_GetWorldCells_OffsetsByAnchor()
    {
        BridgePiece tShape = BridgePiece.Create(BridgeShapeKind.TShape);
        IReadOnlyList<GridCoord> cells = tShape.GetWorldCells(new GridCoord(3, -2));

        Assert.Equal(
            [new GridCoord(2, -2), new GridCoord(3, -2), new GridCoord(4, -2), new GridCoord(3, -1)],
            cells);
    }
}
