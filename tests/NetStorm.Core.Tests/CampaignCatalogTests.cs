using NetStorm.Core;
using Xunit;

namespace NetStorm.Core.Tests;

public sealed class CampaignCatalogTests
{
    [Fact]
    public void Catalog_HasTwelveUniqueMissionsWithValidLookupAndProgression()
    {
        Assert.Equal(12, CampaignCatalog.All.Count);

        HashSet<int> ids = [];
        HashSet<string> codes = [];

        foreach (CampaignMission mission in CampaignCatalog.All)
        {
            Assert.True(ids.Add(mission.Id));
            Assert.True(codes.Add(mission.Code));
            Assert.False(string.IsNullOrWhiteSpace(mission.Title));
            Assert.False(string.IsNullOrWhiteSpace(mission.Briefing));
            Assert.False(string.IsNullOrWhiteSpace(mission.ObjectiveSummary));
            Assert.Same(mission, CampaignCatalog.GetById(mission.Id));
        }

        for (int i = 1; i < 12; i++)
        {
            CampaignMission? next = CampaignCatalog.GetNext(i);
            Assert.NotNull(next);
            Assert.Equal(i + 1, next.Id);
        }

        Assert.Null(CampaignCatalog.GetNext(12));
        Assert.Null(CampaignCatalog.GetById(999));
    }

    [Fact]
    public void AllMissions_BuildValidWalkableMapsTemplesAndNonOverlappingTurrets()
    {
        foreach (CampaignMission mission in CampaignCatalog.All)
        {
            CampaignMapSetup setup = mission.BuildMap();

            Assert.True(setup.Grid.TryGetTile(setup.PlayerPriestStart, out GridTile? playerStartTile));
            Assert.NotNull(playerStartTile);
            Assert.Equal(1, playerStartTile.OwnerId);
            Assert.True(playerStartTile.IsWalkable);

            Assert.True(setup.Grid.TryGetTile(setup.EnemyPriestStart, out GridTile? enemyStartTile));
            Assert.NotNull(enemyStartTile);
            Assert.Equal(2, enemyStartTile.OwnerId);
            Assert.True(enemyStartTile.IsWalkable);

            bool hasPlayerTemple = setup.Grid.FindTiles((_, t) => t.Kind == TileKind.Temple && t.OwnerId == 1).Any();
            bool hasEnemyTemple = setup.Grid.FindTiles((_, t) => t.Kind == TileKind.Temple && t.OwnerId == 2).Any();
            Assert.True(hasPlayerTemple, $"Mission {mission.Code} missing Player Temple.");
            Assert.True(hasEnemyTemple, $"Mission {mission.Code} missing Enemy Temple.");

            HashSet<GridCoord> placedTurretCoords = [];
            foreach ((GridCoord coord, int ownerId, TurretKind _) in setup.StartingTurrets)
            {
                Assert.NotEqual(setup.PlayerPriestStart, coord);
                Assert.NotEqual(setup.EnemyPriestStart, coord);

                TurretPlacementResult validation = TurretPlacementValidator.Validate(
                    setup.Grid,
                    coord,
                    ownerId,
                    placedTurretCoords);

                Assert.True(validation.IsValid, $"Mission {mission.Code} invalid turret at {coord} (owner {ownerId}): {validation.Reason}");
                Assert.True(placedTurretCoords.Add(coord));
            }
        }
    }

    [Fact]
    public void KeyCampaignMissions_MatchCanonicalSignatureRules()
    {
        CampaignMission t1 = CampaignCatalog.GetById(1)!;
        Assert.Equal("T1", t1.Code);
        Assert.Equal(CampaignAct.Training, t1.Act);
        Assert.Equal(AiProfile.Passive, t1.EnemyAi);
        Assert.Equal(400, t1.TargetStormPowerGoal);

        CampaignMission t2 = CampaignCatalog.GetById(2)!;
        Assert.Equal("T2", t2.Code);
        CampaignMapSetup t2Map = t2.BuildMap();
        Assert.Contains(t2Map.StartingTurrets, t => t.OwnerId == 1 && t.Kind == TurretKind.Altar);
        Assert.Contains(t2Map.StartingTurrets, t => t.OwnerId == 1 && t.Kind == TurretKind.SunWorkshop);

        CampaignMission c1_2 = CampaignCatalog.GetById(4)!;
        Assert.Equal("C1-2", c1_2.Code);
        Assert.Equal(TurretKind.Whirlibase, c1_2.UnlockReward);
        Assert.Contains(c1_2.BuildMap().StartingTurrets, t => t.OwnerId == 2 && t.Kind == TurretKind.Whirlibase);

        CampaignMission c2_2 = CampaignCatalog.GetById(8)!;
        Assert.Equal("C2-2", c2_2.Code);
        Assert.Equal(AiProfile.Fortress, c2_2.EnemyAi);
        Assert.Equal(2, c2_2.BuildMap().StartingTurrets.Count(t => t.OwnerId == 2 && t.Kind == TurretKind.RainTower));

        CampaignMission c3_3 = CampaignCatalog.GetById(12)!;
        Assert.Equal("C3-3", c3_3.Code);
        Assert.Equal(CampaignAct.CompleteVictory, c3_3.Act);
        Assert.True(c3_3.RequireSunBlockerSurvival);
        CampaignMapSetup c3_3Map = c3_3.BuildMap();
        Assert.Contains(c3_3Map.StartingTurrets, t => t.OwnerId == 1 && t.Kind == TurretKind.SunBlocker);
        Assert.Contains(c3_3Map.StartingTurrets, t => t.OwnerId == 2 && t.Kind == TurretKind.ThunderCannon);
    }
}
