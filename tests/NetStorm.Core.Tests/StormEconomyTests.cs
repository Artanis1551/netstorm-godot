using NetStorm.Core;
using Xunit;

namespace NetStorm.Core.Tests;

public sealed class StormEconomyTests
{
    [Fact]
    public void Tick_AccruesOnlyForActiveOwnedGeysers()
    {
        IslandGrid grid = new();
        grid.SetTile(new GridCoord(0, 0), new GridTile(TileKind.Geyser, OwnerId: 1, GeyserState.Active));
        grid.SetTile(new GridCoord(1, 0), new GridTile(TileKind.Geyser, OwnerId: 1, GeyserState.Dormant));
        grid.SetTile(new GridCoord(2, 0), new GridTile(TileKind.Geyser, OwnerId: 0, GeyserState.Active));
        grid.SetTile(new GridCoord(3, 0), new GridTile(TileKind.Geyser, OwnerId: 2, GeyserState.Depleted));

        StormEconomy economy = new(startingPower: 100f, powerPerGeyserPerSecond: 10f);
        economy.Tick(grid, deltaSeconds: 2.5f);

        Assert.Equal(125f, economy.GetPower(1));
        Assert.Equal(100f, economy.GetPower(2));
        Assert.Equal(100f, economy.GetPower(0));
    }
}
