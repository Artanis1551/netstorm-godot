using NetStorm.Core;
using Xunit;

namespace NetStorm.Core.Tests;

public sealed class CombatAndSeveringTests
{
    [Fact]
    public void TurretInstance_DamageAndHeal_RespectBoundsAndDestroyedState()
    {
        TurretInstance turret = new(id: 1, ownerId: 1, new GridCoord(-3, 0), TurretKind.ThunderCannon);

        Assert.Equal(210f, turret.MaxHp);
        Assert.Equal(210f, turret.CurrentHp);
        Assert.Equal(FuryAlignment.Thunder, turret.Spec.Fury);
        Assert.False(turret.IsDestroyed);

        turret.ApplyDamage(60f);
        Assert.Equal(150f, turret.CurrentHp);
        Assert.False(turret.IsDestroyed);

        turret.Heal(100f);
        Assert.Equal(210f, turret.CurrentHp);

        turret.ApplyDamage(500f);
        Assert.Equal(0f, turret.CurrentHp);
        Assert.True(turret.IsDestroyed);
        Assert.Equal(TurretState.Destroyed, turret.StateMachine.State);

        // Healing a destroyed turret is a no-op
        turret.Heal(50f);
        Assert.Equal(0f, turret.CurrentHp);
        Assert.True(turret.IsDestroyed);
    }

    [Fact]
    public void DamageBridge_SeveringRootBridge_CollapsesDisconnectedChainAndOrphanedTurrets()
    {
        IslandGrid grid = IslandGrid.CreateStarterMap();
        Dictionary<GridCoord, float> bridgeHpMap = new();

        // Player 1 island right edge is at x = -2. Build a 3-tile bridge chain at (-1,0), (0,0), (1,0).
        GridCoord root = new(-1, 0);
        GridCoord mid = new(0, 0);
        GridCoord tip = new(1, 0);
        grid.SetTile(root, new GridTile(TileKind.Bridge, OwnerId: 1));
        grid.SetTile(mid, new GridTile(TileKind.Bridge, OwnerId: 1));
        grid.SetTile(tip, new GridTile(TileKind.Bridge, OwnerId: 1));
        bridgeHpMap[mid] = 45f;
        bridgeHpMap[tip] = 50f;

        TurretInstance midTurret = new(id: 10, ownerId: 1, mid, TurretKind.Cannon);
        TurretInstance tipTurret = new(id: 11, ownerId: 1, tip, TurretKind.DiscThrower);
        TurretInstance islandTurret = new(id: 12, ownerId: 1, new GridCoord(-3, 0), TurretKind.SunTower);
        List<TurretInstance> turrets = [midTurret, tipTurret, islandTurret];

        // Partial damage initializes missing bridge HP to DefaultBridgeHp (60) and does not destroy it
        bool destroyedFirstHit = CombatSystem.DamageBridge(grid, bridgeHpMap, root, 25f, turrets, out CollapseResult firstResult);
        Assert.False(destroyedFirstHit);
        Assert.Equal(CombatSystem.DefaultBridgeHp - 25f, bridgeHpMap[root]);
        Assert.Empty(firstResult.CollapsedBridges);
        Assert.Empty(firstResult.DestroyedTurretIds);

        // Lethal damage severs root and cascades collapse to mid + tip
        bool destroyedSecondHit = CombatSystem.DamageBridge(grid, bridgeHpMap, root, 40f, turrets, out CollapseResult collapse);
        Assert.True(destroyedSecondHit);

        Assert.False(grid.IsOccupied(root));
        Assert.False(grid.IsOccupied(mid));
        Assert.False(grid.IsOccupied(tip));
        Assert.False(bridgeHpMap.ContainsKey(root));
        Assert.False(bridgeHpMap.ContainsKey(mid));
        Assert.False(bridgeHpMap.ContainsKey(tip));

        Assert.Equal([mid, tip], collapse.CollapsedBridges);
        Assert.Contains(10, collapse.DestroyedTurretIds);
        Assert.Contains(11, collapse.DestroyedTurretIds);
        Assert.DoesNotContain(12, collapse.DestroyedTurretIds);

        Assert.True(midTurret.IsDestroyed);
        Assert.True(tipTurret.IsDestroyed);
        Assert.False(islandTurret.IsDestroyed);
    }

    [Fact]
    public void DamageBridge_DoubleAnchoredSpan_KeepsBothAnchoredHalvesIntact()
    {
        IslandGrid grid = IslandGrid.CreateStarterMap();
        Dictionary<GridCoord, float> bridgeHpMap = new();

        // Span from Player 1 right edge (-2, 0) to Player 2 left edge (3, 0): (-1,0), (0,0), (1,0), (2,0)
        for (int x = -1; x <= 2; x++)
        {
            grid.SetTile(new GridCoord(x, 0), new GridTile(TileKind.Bridge, OwnerId: 1));
        }

        TurretInstance leftTurret = new(id: 1, ownerId: 1, new GridCoord(-1, 0), TurretKind.Crossbow);
        TurretInstance rightTurret = new(id: 2, ownerId: 1, new GridCoord(2, 0), TurretKind.Cannon);
        TurretInstance doomedTurret = new(id: 3, ownerId: 1, new GridCoord(0, 0), TurretKind.DiscThrower);
        List<TurretInstance> turrets = [leftTurret, rightTurret, doomedTurret];

        // Severing (0, 0) leaves (-1,0) anchored to P1 island and (1,0)+(2,0) anchored to P2 island
        bool destroyed = CombatSystem.DamageBridge(grid, bridgeHpMap, new GridCoord(0, 0), 100f, turrets, out CollapseResult collapse);

        Assert.True(destroyed);
        Assert.Empty(collapse.CollapsedBridges);
        Assert.Equal([3], collapse.DestroyedTurretIds);

        Assert.True(grid.IsOccupied(new GridCoord(-1, 0)));
        Assert.False(grid.IsOccupied(new GridCoord(0, 0)));
        Assert.True(grid.IsOccupied(new GridCoord(1, 0)));
        Assert.True(grid.IsOccupied(new GridCoord(2, 0)));

        Assert.False(leftTurret.IsDestroyed);
        Assert.False(rightTurret.IsDestroyed);
        Assert.True(doomedTurret.IsDestroyed);
    }

    [Fact]
    public void AllElevenTurretKinds_HaveExpectedExtendedSpecs()
    {
        TurretSpec crossbow = TurretCatalog.GetSpec(TurretKind.Crossbow);
        Assert.Equal(50, crossbow.StormPowerCost);
        Assert.Equal(100f, crossbow.MaxHp);
        Assert.Equal(FuryAlignment.Wind, crossbow.Fury);
        Assert.True(crossbow.CanAttack);

        TurretSpec sunBlocker = TurretCatalog.GetSpec(TurretKind.SunBlocker);
        Assert.Equal(25, sunBlocker.StormPowerCost);
        Assert.Equal(240f, sunBlocker.MaxHp);
        Assert.False(sunBlocker.CanAttack);
        Assert.True(sunBlocker.IsStructureUtility);

        TurretSpec rainTower = TurretCatalog.GetSpec(TurretKind.RainTower);
        Assert.Equal(FuryAlignment.Rain, rainTower.Fury);
        Assert.Equal(6f, rainTower.RegenPerSecond);

        TurretSpec altar = TurretCatalog.GetSpec(TurretKind.Altar);
        Assert.Equal(80, altar.StormPowerCost);
        Assert.Equal(220f, altar.MaxHp);
        Assert.False(altar.CanAttack);
        Assert.True(altar.IsStructureUtility);
    }
}
