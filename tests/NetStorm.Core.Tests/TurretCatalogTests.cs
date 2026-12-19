using NetStorm.Core;
using Xunit;

namespace NetStorm.Core.Tests;

public sealed class TurretCatalogTests
{
    [Theory]
    [InlineData(TurretKind.Cannon, 40, 5.5f, 0.55f, 1.1f, 20f)]
    [InlineData(TurretKind.DiscThrower, 55, 6.5f, 0.45f, 0.85f, 16f)]
    [InlineData(TurretKind.SunTower, 75, 7.5f, 0.85f, 1.5f, 38f)]
    [InlineData(TurretKind.RainTower, 70, 6.0f, 0.65f, 1.2f, 26f)]
    [InlineData(TurretKind.WindTower, 60, 6.0f, 0.50f, 0.95f, 18f)]
    public void GetSpec_ReturnsExpectedSpecForAllTurretKinds(
        TurretKind kind,
        int expectedCost,
        float expectedRange,
        float expectedCharge,
        float expectedCooldown,
        float expectedDamage)
    {
        TurretSpec spec = TurretCatalog.GetSpec(kind);

        Assert.Equal(kind, spec.Kind);
        Assert.Equal(expectedCost, spec.StormPowerCost);
        Assert.Equal(expectedRange, spec.RangeTiles);
        Assert.Equal(expectedCharge, spec.ChargeSeconds);
        Assert.Equal(expectedCooldown, spec.CooldownSeconds);
        Assert.Equal(expectedDamage, spec.Damage);

        TurretInstance instance = new(id: 1, ownerId: 1, new GridCoord(-3, 0), kind);
        Assert.Equal(spec, instance.Spec);
        Assert.Equal(expectedCharge, instance.StateMachine.ChargeDuration);
        Assert.Equal(expectedCooldown, instance.StateMachine.CooldownDuration);
    }

    [Fact]
    public void TryPlace_ValidOwnedIslandAndBridge_SucceedsAndDeductsStormPower()
    {
        IslandGrid grid = IslandGrid.CreateStarterMap();
        StormEconomy economy = new(startingPower: 150f);
        List<GridCoord> existing = [];

        // Place bridge connected to Player 1 island
        BridgePlacementResult bridge = BridgePlacementValidator.TryPlace(
            grid,
            BridgePiece.Create(BridgeShapeKind.Line4),
            new GridCoord(0, 0),
            ownerId: 1);
        Assert.True(bridge.IsValid);

        // Place Cannon (40) on owned Island tile
        TurretPlacementResult onIsland = TurretPlacementValidator.TryPlace(
            grid,
            new GridCoord(-3, 0),
            ownerId: 1,
            TurretKind.Cannon,
            existing,
            economy);
        Assert.True(onIsland.IsValid);
        Assert.Equal(110f, economy.GetPower(1));
        existing.Add(new GridCoord(-3, 0));

        // Place DiscThrower (55) on owned Bridge tile
        TurretPlacementResult onBridge = TurretPlacementValidator.TryPlace(
            grid,
            new GridCoord(0, 0),
            ownerId: 1,
            TurretKind.DiscThrower,
            existing,
            economy);
        Assert.True(onBridge.IsValid);
        Assert.Equal(55f, economy.GetPower(1));
    }

    [Fact]
    public void Validate_RejectsInvalidTilesAndDuplicateCoordinates()
    {
        IslandGrid grid = IslandGrid.CreateStarterMap();
        GridCoord occupied = new(-3, 0);
        GridCoord[] existing = [occupied];

        // Empty tile
        Assert.False(TurretPlacementValidator.Validate(grid, new GridCoord(0, 10), ownerId: 1, existing).IsValid);

        // Enemy island tile
        Assert.False(TurretPlacementValidator.Validate(grid, new GridCoord(4, 0), ownerId: 1, existing).IsValid);

        // Owned geyser tile
        Assert.False(TurretPlacementValidator.Validate(grid, new GridCoord(-4, 0), ownerId: 1, existing).IsValid);

        // Owned temple tile
        Assert.False(TurretPlacementValidator.Validate(grid, new GridCoord(-5, -1), ownerId: 1, existing).IsValid);

        // Duplicate turret coordinate
        Assert.False(TurretPlacementValidator.Validate(grid, occupied, ownerId: 1, existing).IsValid);
    }

    [Fact]
    public void TryPlace_InsufficientFunds_IsRejectedWithoutSpending()
    {
        IslandGrid grid = IslandGrid.CreateStarterMap();
        StormEconomy economy = new(startingPower: 50f);

        TurretPlacementResult result = TurretPlacementValidator.TryPlace(
            grid,
            new GridCoord(-3, 0),
            ownerId: 1,
            TurretKind.SunTower, // costs 75
            Array.Empty<GridCoord>(),
            economy);

        Assert.False(result.IsValid);
        Assert.Contains("Insufficient", result.Reason, StringComparison.OrdinalIgnoreCase);
        Assert.Equal(50f, economy.GetPower(1));
    }
}
