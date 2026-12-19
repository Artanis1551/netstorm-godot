using NetStorm.Core;
using Xunit;

namespace NetStorm.Core.Tests;

public sealed class EnemyAiTests
{
    [Fact]
    public void BridgeHand_IsDeterministicAndDrawsPerConsumedSlot()
    {
        BridgeHand handA = new(seed: 2026);
        BridgeHand handB = new(seed: 2026);

        Assert.Equal(3, handA.Slots.Count);
        Assert.Equal(handA.Slots, handB.Slots);
        Assert.Equal(0, handA.SelectedSlot);

        handA.SelectSlot(1);
        handB.SelectSlot(1);
        Assert.Equal(1, handA.SelectedSlot);

        BridgePiece rotatedA = handA.GetActivePiece(rotationTurns: 1);
        BridgePiece rotatedB = handB.GetActivePiece(rotationTurns: 1);
        Assert.Equal(rotatedA.Kind, rotatedB.Kind);
        Assert.Equal(rotatedA.Offsets, rotatedB.Offsets);

        BridgeShapeKind slot0Before = handA.Slots[0];
        BridgeShapeKind slot2Before = handA.Slots[2];

        handA.ConsumeSelectedAndDraw();
        handB.ConsumeSelectedAndDraw();

        Assert.Equal(slot0Before, handA.Slots[0]);
        Assert.Equal(slot2Before, handA.Slots[2]);
        Assert.Equal(handA.Slots, handB.Slots);

        Assert.Throws<ArgumentOutOfRangeException>(() => handA.SelectSlot(3));
        Assert.Throws<ArgumentOutOfRangeException>(() => handA.SelectSlot(-1));
    }

    [Fact]
    public void PassiveAi_DoesNothingOverMultipleTicks()
    {
        IslandGrid grid = IslandGrid.CreateStarterMap();
        StormEconomy economy = new(startingPower: 500f);
        List<TurretInstance> turrets = [];
        EnemyAiController ai = new(AiProfile.Passive, seed: 42, actionIntervalSeconds: 1.0f);

        int initialTileCount = grid.Tiles.Count;
        float initialPower = economy.GetPower(2);

        for (int i = 0; i < 10; i++)
        {
            AiActionResult action = ai.Tick(1.0f, grid, economy, turrets, aiOwnerId: 2, playerOwnerId: 1, [TurretKind.Cannon]);
            Assert.False(action.PlacedBridge);
            Assert.False(action.PlacedTurret);
            Assert.Null(action.Anchor);
        }

        Assert.Equal(initialTileCount, grid.Tiles.Count);
        Assert.Equal(initialPower, economy.GetPower(2));
        Assert.Empty(turrets);
    }

    [Fact]
    public void AggressiveAi_DeterministicallyBuildsBridgesAndTurrets()
    {
        (IslandGrid grid1, StormEconomy eco1, List<TurretInstance> turrets1, List<AiActionResult> log1) = RunAggressiveSimulation(seed: 777);
        (IslandGrid grid2, StormEconomy eco2, List<TurretInstance> turrets2, List<AiActionResult> log2) = RunAggressiveSimulation(seed: 777);

        Assert.Equal(log1, log2);
        Assert.Equal(eco1.GetPower(2), eco2.GetPower(2));
        Assert.Equal(grid1.Tiles.Count, grid2.Tiles.Count);
        Assert.Equal(turrets1.Select(t => (t.Coord, t.Spec.Kind)), turrets2.Select(t => (t.Coord, t.Spec.Kind)));

        Assert.Contains(log1, a => a.PlacedBridge);
        Assert.Contains(log1, a => a.PlacedTurret);
        Assert.NotEmpty(turrets1);
        Assert.All(turrets1, t => Assert.Equal(2, t.OwnerId));
    }

    private static (IslandGrid Grid, StormEconomy Economy, List<TurretInstance> Turrets, List<AiActionResult> Log)
        RunAggressiveSimulation(int seed)
    {
        IslandGrid grid = IslandGrid.CreateStarterMap();
        StormEconomy economy = new(startingPower: 400f);
        List<TurretInstance> turrets = [];
        List<AiActionResult> log = [];
        EnemyAiController ai = new(AiProfile.Aggressive, seed: seed, actionIntervalSeconds: 2.0f);
        TurretKind[] allowed = [TurretKind.Cannon, TurretKind.DiscThrower, TurretKind.Crossbow];

        for (int i = 0; i < 6; i++)
        {
            log.Add(ai.Tick(2.0f, grid, economy, turrets, aiOwnerId: 2, playerOwnerId: 1, allowed));
        }

        return (grid, economy, turrets, log);
    }
}
