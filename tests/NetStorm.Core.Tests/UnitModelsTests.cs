using NetStorm.Core;
using Xunit;

namespace NetStorm.Core.Tests;

public sealed class UnitModelsTests
{
    [Fact]
    public void Harvester_FullCycle_HarvestsAndDepositsAtOwnedTemple()
    {
        IslandGrid grid = IslandGrid.CreateStarterMap();
        StormEconomy economy = new(startingPower: 100f);
        HarvesterUnit harvester = new(
            id: 1,
            ownerId: 1,
            startPosition: new GridCoord(-5, -1),
            maxCarryPower: 40f,
            harvestRate: 20f);

        Assert.Equal(HarvesterState.Idle, harvester.State);

        // Idle -> MovingToGeyser (nearest owned active geyser is (-4, 0))
        float deposited = harvester.AdvanceWork(0.1f, atTarget: false, grid, economy);
        Assert.Equal(0f, deposited);
        Assert.Equal(HarvesterState.MovingToGeyser, harvester.State);
        Assert.Equal(new GridCoord(-4, 0), harvester.TargetCoord);

        // Arrive at geyser -> Harvesting
        harvester.Position = new GridCoord(-4, 0);
        deposited = harvester.AdvanceWork(0.1f, atTarget: true, grid, economy);
        Assert.Equal(0f, deposited);
        Assert.Equal(HarvesterState.Harvesting, harvester.State);

        // Partial harvest (1.0s * 20 = 20)
        deposited = harvester.AdvanceWork(1.0f, atTarget: true, grid, economy);
        Assert.Equal(0f, deposited);
        Assert.Equal(20f, harvester.CarriedPower);
        Assert.Equal(HarvesterState.Harvesting, harvester.State);

        // Complete harvest (1.5s * 20 = +30 clamped to 40) -> ReturningToTemple ((-5, -1))
        deposited = harvester.AdvanceWork(1.5f, atTarget: true, grid, economy);
        Assert.Equal(0f, deposited);
        Assert.Equal(40f, harvester.CarriedPower);
        Assert.Equal(HarvesterState.ReturningToTemple, harvester.State);
        Assert.Equal(new GridCoord(-5, -1), harvester.TargetCoord);

        // Moving back (not at target yet)
        deposited = harvester.AdvanceWork(0.5f, atTarget: false, grid, economy);
        Assert.Equal(0f, deposited);
        Assert.Equal(HarvesterState.ReturningToTemple, harvester.State);

        // Arrive at temple -> deposit immediately and return to Idle
        harvester.Position = new GridCoord(-5, -1);
        deposited = harvester.AdvanceWork(0.1f, atTarget: true, grid, economy);
        Assert.Equal(40f, deposited);
        Assert.Equal(140f, economy.GetPower(1));
        Assert.Equal(0f, harvester.CarriedPower);
        Assert.Null(harvester.TargetCoord);
        Assert.Equal(HarvesterState.Idle, harvester.State);
    }

    [Fact]
    public void Harvester_MovingToGeyser_ResetsToIdleWhenGeyserLost()
    {
        IslandGrid grid = IslandGrid.CreateStarterMap();
        StormEconomy economy = new();
        HarvesterUnit harvester = new(id: 2, ownerId: 1, startPosition: new GridCoord(-5, -1));

        harvester.AdvanceWork(0.1f, atTarget: false, grid, economy);
        Assert.Equal(HarvesterState.MovingToGeyser, harvester.State);

        // Deactivate the targeted geyser
        grid.SetTile(new GridCoord(-4, 0), new GridTile(TileKind.Geyser, OwnerId: 0, GeyserState.Depleted));

        float deposited = harvester.AdvanceWork(0.1f, atTarget: false, grid, economy);
        Assert.Equal(0f, deposited);
        Assert.Equal(HarvesterState.Idle, harvester.State);
        Assert.Null(harvester.TargetCoord);
    }

    [Fact]
    public void HighPriest_ConsecratesDormantGeyser_AndRefusesActiveOrEmptyTiles()
    {
        IslandGrid grid = IslandGrid.CreateStarterMap();
        HighPriestUnit priest = new(id: 10, ownerId: 1, startPosition: new GridCoord(0, -3));

        // Dormant geyser at (0, -3) succeeds
        Assert.True(priest.TryConsecrateAtCurrentTile(grid));
        Assert.True(grid.TryGetTile(new GridCoord(0, -3), out GridTile? consecrated));
        Assert.Equal(TileKind.Geyser, consecrated!.Kind);
        Assert.Equal(GeyserState.Active, consecrated.Geyser);
        Assert.Equal(1, consecrated.OwnerId);

        // Already active geyser fails
        Assert.False(priest.TryConsecrateAtCurrentTile(grid));

        // Player 1 active geyser fails
        priest.Position = new GridCoord(-4, 0);
        Assert.False(priest.TryConsecrateAtCurrentTile(grid));

        // Plain island tile fails
        priest.Position = new GridCoord(-3, 0);
        Assert.False(priest.TryConsecrateAtCurrentTile(grid));

        // Empty abyss tile fails
        priest.Position = new GridCoord(0, 10);
        Assert.False(priest.TryConsecrateAtCurrentTile(grid));
    }

    [Fact]
    public void Harvester_SkipsUnreachableGeyser_AndTargetsItOnceBridged()
    {
        IslandGrid grid = new();
        grid.SetTile(new GridCoord(0, 0), new GridTile(TileKind.Temple, OwnerId: 1));
        grid.SetTile(new GridCoord(2, 0), new GridTile(TileKind.Geyser, OwnerId: 1, GeyserState.Active));

        StormEconomy economy = new();
        HarvesterUnit harvester = new(id: 3, ownerId: 1, startPosition: new GridCoord(0, 0));

        // Disconnected across gap at (1, 0) -> stays Idle
        harvester.AdvanceWork(0.1f, atTarget: false, grid, economy);
        Assert.Equal(HarvesterState.Idle, harvester.State);
        Assert.Null(harvester.TargetCoord);

        // Bridge connects the island -> targets (2, 0)
        grid.SetTile(new GridCoord(1, 0), new GridTile(TileKind.Bridge, OwnerId: 1));
        harvester.AdvanceWork(0.1f, atTarget: false, grid, economy);
        Assert.Equal(HarvesterState.MovingToGeyser, harvester.State);
        Assert.Equal(new GridCoord(2, 0), harvester.TargetCoord);
    }
}
