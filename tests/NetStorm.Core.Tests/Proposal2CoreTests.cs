using NetStorm.Core;
using Xunit;

namespace NetStorm.Core.Tests;

public sealed class Proposal2CoreTests
{
    [Fact]
    public void CanBeInterceptedBySunBlocker_MatchesExpectedTurretKinds()
    {
        Assert.True(CombatSystem.CanBeInterceptedBySunBlocker(TurretKind.Cannon));
        Assert.True(CombatSystem.CanBeInterceptedBySunBlocker(TurretKind.DiscThrower));
        Assert.True(CombatSystem.CanBeInterceptedBySunBlocker(TurretKind.SunTower));
        Assert.True(CombatSystem.CanBeInterceptedBySunBlocker(TurretKind.ThunderCannon));

        Assert.False(CombatSystem.CanBeInterceptedBySunBlocker(TurretKind.RainTower));
        Assert.False(CombatSystem.CanBeInterceptedBySunBlocker(TurretKind.WindTower));
        Assert.False(CombatSystem.CanBeInterceptedBySunBlocker(TurretKind.Crossbow));
        Assert.False(CombatSystem.CanBeInterceptedBySunBlocker(TurretKind.SunBlocker));
        Assert.False(CombatSystem.CanBeInterceptedBySunBlocker(TurretKind.Whirlibase));
        Assert.False(CombatSystem.CanBeInterceptedBySunBlocker(TurretKind.SunWorkshop));
        Assert.False(CombatSystem.CanBeInterceptedBySunBlocker(TurretKind.Altar));
    }

    [Fact]
    public void FindInterceptingSunBlocker_ChecksSegmentProjectionRadiusOwnershipAndNearest()
    {
        GridCoord attacker = new(0, 0);
        GridCoord target = new(6, 0);

        TurretInstance wrongOwner = new(1, ownerId: 1, new GridCoord(2, 0), TurretKind.SunBlocker);
        TurretInstance destroyed = new(2, ownerId: 2, new GridCoord(1, 0), TurretKind.SunBlocker);
        destroyed.ApplyDamage(destroyed.MaxHp);
        TurretInstance atAttacker = new(3, ownerId: 2, attacker, TurretKind.SunBlocker);
        TurretInstance atTarget = new(4, ownerId: 2, target, TurretKind.SunBlocker);
        TurretInstance tooFarSideways = new(5, ownerId: 2, new GridCoord(3, 1), TurretKind.SunBlocker);
        TurretInstance notBlocker = new(6, ownerId: 2, new GridCoord(2, 0), TurretKind.Cannon);
        TurretInstance farBlocker = new(7, ownerId: 2, new GridCoord(5, 0), TurretKind.SunBlocker);
        TurretInstance nearBlocker = new(8, ownerId: 2, new GridCoord(3, 0), TurretKind.SunBlocker);

        List<TurretInstance> turrets =
        [
            wrongOwner,
            destroyed,
            atAttacker,
            atTarget,
            tooFarSideways,
            notBlocker,
            farBlocker,
            nearBlocker,
        ];

        // Degenerate zero-length segment returns null
        Assert.Null(CombatSystem.FindInterceptingSunBlocker(attacker, attacker, defenderOwnerId: 2, turrets));

        // Nearest valid living defender SunBlocker strictly between endpoints wins
        TurretInstance? intercepted = CombatSystem.FindInterceptingSunBlocker(attacker, target, defenderOwnerId: 2, turrets);
        Assert.NotNull(intercepted);
        Assert.Equal(8, intercepted.Id);

        // Diagonal shot where (1, 0) has perpendicular distance 1/sqrt(2) ~= 0.707 <= 0.75
        TurretInstance diagonalBlocker = new(9, ownerId: 2, new GridCoord(1, 0), TurretKind.SunBlocker);
        TurretInstance? diagonalHit = CombatSystem.FindInterceptingSunBlocker(
            new GridCoord(0, 1),
            new GridCoord(2, -1),
            defenderOwnerId: 2,
            [diagonalBlocker]);
        Assert.NotNull(diagonalHit);
        Assert.Equal(9, diagonalHit.Id);
    }

    [Fact]
    public void TryRepairBridge_ValidatesOwnershipHpEconomyAndClampsToDefaultHp()
    {
        IslandGrid grid = IslandGrid.CreateStarterMap();
        GridCoord bridgeCoord = new(-1, 0);
        grid.SetTile(bridgeCoord, new GridTile(TileKind.Bridge, OwnerId: 1));
        Dictionary<GridCoord, float> bridgeHpMap = new();
        StormEconomy economy = new(startingPower: 15f);

        // Cannot repair undamaged bridge (absent from map -> DefaultBridgeHp)
        Assert.False(CombatSystem.TryRepairBridge(grid, bridgeHpMap, bridgeCoord, ownerId: 1, economy));
        Assert.Equal(15f, economy.GetPower(1));

        // Cannot repair non-bridge tile or enemy bridge
        Assert.False(CombatSystem.TryRepairBridge(grid, bridgeHpMap, new GridCoord(-2, 0), ownerId: 1, economy));
        Assert.False(CombatSystem.TryRepairBridge(grid, bridgeHpMap, bridgeCoord, ownerId: 2, economy));

        bridgeHpMap[bridgeCoord] = 40f;

        // Insufficient Storm Power fails without mutating HP
        Assert.False(CombatSystem.TryRepairBridge(grid, bridgeHpMap, bridgeCoord, ownerId: 1, economy, cost: 20, healAmount: 30f));
        Assert.Equal(40f, bridgeHpMap[bridgeCoord]);
        Assert.Equal(15f, economy.GetPower(1));

        // Valid repair spends cost and clamps HP to DefaultBridgeHp (60)
        Assert.True(CombatSystem.TryRepairBridge(grid, bridgeHpMap, bridgeCoord, ownerId: 1, economy, cost: 10, healAmount: 30f));
        Assert.Equal(CombatSystem.DefaultBridgeHp, bridgeHpMap[bridgeCoord]);
        Assert.Equal(5f, economy.GetPower(1));

        // Now at full HP -> cannot repair again
        Assert.False(CombatSystem.TryRepairBridge(grid, bridgeHpMap, bridgeCoord, ownerId: 1, economy, cost: 5, healAmount: 10f));
        Assert.Equal(5f, economy.GetPower(1));
    }

    [Fact]
    public void FindHighestValueBridgeTarget_PicksHighestCascadeWithoutMutatingGrid()
    {
        IslandGrid grid = IslandGrid.CreateStarterMap();

        // Enemy (owner 2) island left edge is at x = 3.
        // Build a primary bridge chain extending left: (2,0) -> (1,0) -> (0,0)
        GridCoord root = new(2, 0);
        GridCoord mid = new(1, 0);
        GridCoord tip = new(0, 0);
        grid.SetTile(root, new GridTile(TileKind.Bridge, OwnerId: 2));
        grid.SetTile(mid, new GridTile(TileKind.Bridge, OwnerId: 2));
        grid.SetTile(tip, new GridTile(TileKind.Bridge, OwnerId: 2));

        // And a secondary stub bridge at (2, 1) with no downstream chain
        GridCoord stub = new(2, 1);
        grid.SetTile(stub, new GridTile(TileKind.Bridge, OwnerId: 2));

        TurretInstance midTurret = new(1, ownerId: 2, mid, TurretKind.Cannon);
        TurretInstance tipTurret = new(2, ownerId: 2, tip, TurretKind.DiscThrower);
        TurretInstance deadTipTurret = new(3, ownerId: 2, tip, TurretKind.Crossbow);
        deadTipTurret.ApplyDamage(deadTipTurret.MaxHp);
        List<TurretInstance> turrets = [midTurret, tipTurret, deadTipTurret];

        int tileCountBefore = grid.Tiles.Count;

        // Attacker at (-2, 0) with range 5 covers all enemy bridge coords (dist <= 4.12)
        GridCoord? best = CombatSystem.FindHighestValueBridgeTarget(
            grid,
            turrets,
            attackerCoord: new GridCoord(-2, 0),
            rangeTiles: 5f,
            targetOwnerId: 2);

        // Root (2,0) collapses mid + tip + 2 living turrets = 4, beating mid (2), tip (1), stub (0)
        Assert.Equal(root, best);

        // Non-mutating check
        Assert.Equal(tileCountBefore, grid.Tiles.Count);
        Assert.True(grid.IsOccupied(root));
        Assert.True(grid.IsOccupied(mid));
        Assert.True(grid.IsOccupied(tip));
        Assert.False(midTurret.IsDestroyed);
        Assert.False(tipTurret.IsDestroyed);

        // Out of range returns null
        Assert.Null(CombatSystem.FindHighestValueBridgeTarget(
            grid,
            turrets,
            attackerCoord: new GridCoord(-10, 0),
            rangeTiles: 3f,
            targetOwnerId: 2));
    }

    [Fact]
    public void FindHighestValueBridgeTarget_TieBreaksByDistanceThenXThenY()
    {
        IslandGrid grid = new();
        grid.SetTile(new GridCoord(0, 0), new GridTile(TileKind.Island, OwnerId: 2));

        // Four equally leveraged 1-tile stubs around (0,0), all score 0
        GridCoord west = new(-1, 0);
        GridCoord north = new(0, -1);
        GridCoord south = new(0, 1);
        GridCoord east = new(1, 0);
        grid.SetTile(west, new GridTile(TileKind.Bridge, OwnerId: 2));
        grid.SetTile(north, new GridTile(TileKind.Bridge, OwnerId: 2));
        grid.SetTile(south, new GridTile(TileKind.Bridge, OwnerId: 2));
        grid.SetTile(east, new GridTile(TileKind.Bridge, OwnerId: 2));

        // Attacker at (0, 0): all 4 are distance 1.0; lowest X is (-1, 0)
        GridCoord? pickWest = CombatSystem.FindHighestValueBridgeTarget(
            grid,
            [],
            attackerCoord: new GridCoord(0, 0),
            rangeTiles: 2f,
            targetOwnerId: 2);
        Assert.Equal(west, pickWest);

        // Remove west: north (0, -1) and south (0, 1) tie on distance 1 and X=0; lowest Y wins -> (0, -1)
        grid.RemoveTile(west);
        GridCoord? pickNorth = CombatSystem.FindHighestValueBridgeTarget(
            grid,
            [],
            attackerCoord: new GridCoord(0, 0),
            rangeTiles: 2f,
            targetOwnerId: 2);
        Assert.Equal(north, pickNorth);
    }

    [Fact]
    public void TurretCatalog_WorkshopEconomyAndGolemCostDiscount_WorkAsExpected()
    {
        Assert.Equal(2.5f, TurretCatalog.WorkshopPowerPerSecond);

        Assert.Equal(65, TurretCatalog.GetGolemCost(-2));
        Assert.Equal(65, TurretCatalog.GetGolemCost(0));
        Assert.Equal(50, TurretCatalog.GetGolemCost(1));
        Assert.Equal(40, TurretCatalog.GetGolemCost(2));
        Assert.Equal(40, TurretCatalog.GetGolemCost(5));
    }

    [Fact]
    public void FrostSlow_AppliesClampsAndTicksDownOnTurretsAndUnits()
    {
        TurretInstance turret = new(1, 1, new GridCoord(0, 0), TurretKind.Cannon);
        Assert.Equal(0f, turret.FrostSlowSeconds);
        Assert.Equal(1.0f, turret.EffectiveTickScale);

        turret.ApplyFrostSlow(-2f);
        Assert.Equal(0f, turret.FrostSlowSeconds);
        Assert.Equal(1.0f, turret.EffectiveTickScale);

        turret.ApplyFrostSlow(3.0f);
        Assert.Equal(3.0f, turret.FrostSlowSeconds);
        Assert.Equal(0.65f, turret.EffectiveTickScale);

        // Shorter duration does not shorten active slow
        turret.ApplyFrostSlow(1.0f);
        Assert.Equal(3.0f, turret.FrostSlowSeconds);

        turret.TickStatusEffects(1.25f);
        Assert.Equal(1.75f, turret.FrostSlowSeconds, precision: 4);
        Assert.Equal(0.65f, turret.EffectiveTickScale);

        turret.TickStatusEffects(5.0f);
        Assert.Equal(0f, turret.FrostSlowSeconds);
        Assert.Equal(1.0f, turret.EffectiveTickScale);

        // Destroyed turret ignores new FrostSlow
        turret.ApplyDamage(turret.MaxHp);
        turret.ApplyFrostSlow(3.0f);
        Assert.Equal(0f, turret.FrostSlowSeconds);

        HarvesterUnit harvester = new(2, 1, new GridCoord(0, 0));
        HighPriestUnit priest = new(3, 1, new GridCoord(1, 0));

        Assert.Equal(1.0f, harvester.MoveSpeedMultiplier);
        Assert.Equal(1.0f, priest.MoveSpeedMultiplier);

        harvester.ApplyFrostSlow(3.0f);
        priest.ApplyFrostSlow(2.5f);
        Assert.Equal(0.55f, harvester.MoveSpeedMultiplier);
        Assert.Equal(0.55f, priest.MoveSpeedMultiplier);

        harvester.ApplyFrostSlow(1.0f);
        Assert.Equal(3.0f, harvester.FrostSlowSeconds);

        harvester.TickStatusEffects(3.0f);
        priest.TickStatusEffects(1.0f);
        Assert.Equal(0f, harvester.FrostSlowSeconds);
        Assert.Equal(1.0f, harvester.MoveSpeedMultiplier);
        Assert.Equal(1.5f, priest.FrostSlowSeconds, precision: 4);
        Assert.Equal(0.55f, priest.MoveSpeedMultiplier);
    }

    [Fact]
    public void AiDifficulty_ScalesCadenceIncomeAndControllerInterval()
    {
        Assert.Equal(1.35f, AiDifficulty.Novice.GetCadenceMultiplier());
        Assert.Equal(1.0f, AiDifficulty.HighPriest.GetCadenceMultiplier());
        Assert.Equal(0.72f, AiDifficulty.StormLord.GetCadenceMultiplier());

        Assert.Equal(0.80f, AiDifficulty.Novice.GetIncomeMultiplier());
        Assert.Equal(1.0f, AiDifficulty.HighPriest.GetIncomeMultiplier());
        Assert.Equal(1.25f, AiDifficulty.StormLord.GetIncomeMultiplier());

        EnemyAiController defaultAi = new(AiProfile.Aggressive, seed: 10, actionIntervalSeconds: 2.0f);
        Assert.Equal(AiDifficulty.HighPriest, defaultAi.Difficulty);
        Assert.Equal(2.0f, defaultAi.ActionIntervalSeconds, precision: 4);

        EnemyAiController noviceAi = new(AiProfile.Harasser, seed: 10, actionIntervalSeconds: 2.0f, AiDifficulty.Novice);
        Assert.Equal(AiDifficulty.Novice, noviceAi.Difficulty);
        Assert.Equal(2.7f, noviceAi.ActionIntervalSeconds, precision: 4);

        EnemyAiController stormLordAi = new(AiProfile.Fortress, seed: 10, actionIntervalSeconds: 2.0f, AiDifficulty.StormLord);
        Assert.Equal(AiDifficulty.StormLord, stormLordAi.Difficulty);
        Assert.Equal(1.44f, stormLordAi.ActionIntervalSeconds, precision: 4);
    }

    [Fact]
    public void MatchStats_TracksAndResetsAllCounters()
    {
        MatchStats stats = new()
        {
            ElapsedSeconds = 123.5f,
            StormPowerHarvested = 840f,
            BridgesPlaced = 12,
            BridgesSevered = 4,
            CascadesCollapsed = 9,
            TurretsBuilt = 7,
            TurretsDestroyed = 5,
            ShotsBlockedBySunBlocker = 11,
            GolemsSummoned = 3,
            PriestsSacrificed = 1,
        };

        Assert.Equal(123.5f, stats.ElapsedSeconds);
        Assert.Equal(840f, stats.StormPowerHarvested);
        Assert.Equal(12, stats.BridgesPlaced);
        Assert.Equal(4, stats.BridgesSevered);
        Assert.Equal(9, stats.CascadesCollapsed);
        Assert.Equal(7, stats.TurretsBuilt);
        Assert.Equal(5, stats.TurretsDestroyed);
        Assert.Equal(11, stats.ShotsBlockedBySunBlocker);
        Assert.Equal(3, stats.GolemsSummoned);
        Assert.Equal(1, stats.PriestsSacrificed);

        stats.Reset();

        Assert.Equal(0f, stats.ElapsedSeconds);
        Assert.Equal(0f, stats.StormPowerHarvested);
        Assert.Equal(0, stats.BridgesPlaced);
        Assert.Equal(0, stats.BridgesSevered);
        Assert.Equal(0, stats.CascadesCollapsed);
        Assert.Equal(0, stats.TurretsBuilt);
        Assert.Equal(0, stats.TurretsDestroyed);
        Assert.Equal(0, stats.ShotsBlockedBySunBlocker);
        Assert.Equal(0, stats.GolemsSummoned);
        Assert.Equal(0, stats.PriestsSacrificed);
    }

    [Fact]
    public void CampaignCatalog_GetRivalDialogue_CoversAllTwelveMissionsAndFallback()
    {
        HashSet<string> priestNames = [];
        for (int id = 1; id <= 12; id++)
        {
            RivalDialogue dialogue = CampaignCatalog.GetRivalDialogue(id);
            Assert.False(string.IsNullOrWhiteSpace(dialogue.PriestName));
            Assert.False(string.IsNullOrWhiteSpace(dialogue.Title));
            Assert.False(string.IsNullOrWhiteSpace(dialogue.Taunt));
            Assert.False(string.IsNullOrWhiteSpace(dialogue.DefeatLine));
            Assert.True(priestNames.Add(dialogue.PriestName), $"Duplicate PriestName on mission {id}");
        }

        RivalDialogue skirmishDialogue = CampaignCatalog.GetRivalDialogue(99);
        Assert.False(string.IsNullOrWhiteSpace(skirmishDialogue.PriestName));
        Assert.False(string.IsNullOrWhiteSpace(skirmishDialogue.Title));
        Assert.False(string.IsNullOrWhiteSpace(skirmishDialogue.Taunt));
        Assert.False(string.IsNullOrWhiteSpace(skirmishDialogue.DefeatLine));
        Assert.Equal(skirmishDialogue, CampaignCatalog.GetRivalDialogue(12345));
    }

    [Theory]
    [InlineData(FuryAlignment.Sun, AiDifficulty.Novice, 1, 3)]
    [InlineData(FuryAlignment.Wind, AiDifficulty.HighPriest, 4, 4)]
    [InlineData(FuryAlignment.Rain, AiDifficulty.StormLord, 5, 5)]
    [InlineData(FuryAlignment.Thunder, AiDifficulty.StormLord, 9, 6)]
    public void SkirmishGenerator_BuildMission_ProducesValidDeterministicArchipelagos(
        FuryAlignment fury,
        AiDifficulty difficulty,
        int requestedIslands,
        int expectedIslands)
    {
        SkirmishConfig config = new(fury, difficulty, requestedIslands, Seed: 4242);
        CampaignMission missionA = SkirmishGenerator.BuildMission(config);
        CampaignMission missionB = SkirmishGenerator.BuildMission(config);

        Assert.Equal(99, missionA.Id);
        Assert.Equal("SKR", missionA.Code);
        Assert.Equal(CampaignAct.ANationRises, missionA.Act);
        Assert.Equal(
            difficulty switch
            {
                AiDifficulty.Novice => AiProfile.Harasser,
                AiDifficulty.HighPriest => AiProfile.Aggressive,
                AiDifficulty.StormLord => AiProfile.Fortress,
                _ => throw new ArgumentOutOfRangeException(nameof(difficulty)),
            },
            missionA.EnemyAi);

        Assert.Contains(TurretKind.Altar, missionA.PlayerUnlockedTurrets);
        Assert.Contains(TurretKind.SunWorkshop, missionA.PlayerUnlockedTurrets);

        CampaignMapSetup mapA = missionA.BuildMap();
        CampaignMapSetup mapB = missionB.BuildMap();

        Assert.Equal(mapA.PlayerPriestStart, mapB.PlayerPriestStart);
        Assert.Equal(mapA.EnemyPriestStart, mapB.EnemyPriestStart);
        Assert.Equal(mapA.StartingTurrets, mapB.StartingTurrets);
        Assert.Equal(mapA.Grid.Tiles.Keys.OrderBy(c => c.X).ThenBy(c => c.Y), mapB.Grid.Tiles.Keys.OrderBy(c => c.X).ThenBy(c => c.Y));

        // Verify connected island component count equals clamped island count and no islands touch
        int componentCount = CountConnectedComponents(mapA.Grid);
        Assert.Equal(expectedIslands, componentCount);

        // Verify home temples, active geysers, and dormant neutral geysers
        Assert.Single(mapA.Grid.FindTiles((_, t) => t.Kind == TileKind.Temple && t.OwnerId == 1));
        Assert.Single(mapA.Grid.FindTiles((_, t) => t.Kind == TileKind.Temple && t.OwnerId == 2));
        Assert.Single(mapA.Grid.FindTiles((_, t) => t.Kind == TileKind.Geyser && t.OwnerId == 1 && t.Geyser == GeyserState.Active));
        Assert.Single(mapA.Grid.FindTiles((_, t) => t.Kind == TileKind.Geyser && t.OwnerId == 2 && t.Geyser == GeyserState.Active));
        Assert.Equal(expectedIslands - 2, mapA.Grid.FindTiles((_, t) => t.Kind == TileKind.Geyser && t.OwnerId == 0 && t.Geyser == GeyserState.Dormant).Count());

        // Verify priest starts & turret placements are valid and non-overlapping
        Assert.True(mapA.Grid.TryGetTile(mapA.PlayerPriestStart, out GridTile? pStart) && pStart is { OwnerId: 1, IsWalkable: true });
        Assert.True(mapA.Grid.TryGetTile(mapA.EnemyPriestStart, out GridTile? eStart) && eStart is { OwnerId: 2, IsWalkable: true });

        HashSet<GridCoord> placedTurretCoords = [];
        foreach ((GridCoord coord, int ownerId, TurretKind _) in mapA.StartingTurrets)
        {
            Assert.NotEqual(mapA.PlayerPriestStart, coord);
            Assert.NotEqual(mapA.EnemyPriestStart, coord);
            TurretPlacementResult valid = TurretPlacementValidator.Validate(mapA.Grid, coord, ownerId, placedTurretCoords);
            Assert.True(valid.IsValid, valid.Reason);
            Assert.True(placedTurretCoords.Add(coord));
        }

        Assert.Contains(mapA.StartingTurrets, t => t.OwnerId == 1 && t.Kind == TurretKind.Altar);
        Assert.Contains(mapA.StartingTurrets, t => t.OwnerId == 1 && t.Kind == TurretKind.SunWorkshop);
    }

    private static int CountConnectedComponents(IslandGrid grid)
    {
        HashSet<GridCoord> visited = [];
        int count = 0;

        foreach (GridCoord start in grid.Tiles.Keys)
        {
            if (!visited.Add(start))
            {
                continue;
            }

            count++;
            Queue<GridCoord> queue = new();
            queue.Enqueue(start);
            while (queue.Count > 0)
            {
                GridCoord current = queue.Dequeue();
                foreach (GridCoord neighbor in current.Neighbors4())
                {
                    if (grid.IsOccupied(neighbor) && visited.Add(neighbor))
                    {
                        queue.Enqueue(neighbor);
                    }
                }
            }
        }

        return count;
    }
}
