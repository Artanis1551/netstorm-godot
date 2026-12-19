namespace NetStorm.Core;

public enum CampaignAct
{
    Training,
    StruggleForFreedom,
    ANationRises,
    CompleteVictory,
}

public sealed record CampaignMapSetup(
    IslandGrid Grid,
    GridCoord PlayerPriestStart,
    GridCoord EnemyPriestStart,
    IReadOnlyList<(GridCoord Coord, int OwnerId, TurretKind Kind)> StartingTurrets);

public sealed record CampaignMission(
    int Id,
    string Code,
    CampaignAct Act,
    string Title,
    string Briefing,
    string ObjectiveSummary,
    AiProfile EnemyAi,
    float PlayerStartPower,
    float EnemyStartPower,
    IReadOnlyList<TurretKind> PlayerUnlockedTurrets,
    IReadOnlyList<TurretKind> EnemyAllowedTurrets,
    TurretKind? UnlockReward,
    bool RequireSunBlockerSurvival,
    int TargetStormPowerGoal,
    Func<CampaignMapSetup> BuildMap);

public static class CampaignCatalog
{
    private static readonly IReadOnlyList<CampaignMission> Missions = BuildMissions();

    public static IReadOnlyList<CampaignMission> All => Missions;

    public static CampaignMission? GetById(int id) =>
        Missions.FirstOrDefault(m => m.Id == id);

    public static CampaignMission? GetNext(int currentId)
    {
        for (int i = 0; i < Missions.Count - 1; i++)
        {
            if (Missions[i].Id == currentId)
            {
                return Missions[i + 1];
            }
        }

        return null;
    }

    private static IReadOnlyList<CampaignMission> BuildMissions()
    {
        TurretKind[] trainingBasic = [TurretKind.Cannon, TurretKind.DiscThrower];
        TurretKind[] trainingRitual = [TurretKind.Cannon, TurretKind.DiscThrower, TurretKind.SunWorkshop, TurretKind.Altar];
        TurretKind[] act1Start = [TurretKind.Cannon, TurretKind.DiscThrower, TurretKind.SunWorkshop, TurretKind.Altar];
        TurretKind[] act1Crossbow = [.. act1Start, TurretKind.Crossbow];
        TurretKind[] act1Whirlibase = [.. act1Crossbow, TurretKind.Whirlibase];
        TurretKind[] act1SunTower = [.. act1Whirlibase, TurretKind.SunTower];
        TurretKind[] act2Start = [.. act1SunTower, TurretKind.RainTower];
        TurretKind[] act2Wind = [.. act2Start, TurretKind.WindTower];
        TurretKind[] act3Thunder = [.. act2Wind, TurretKind.ThunderCannon];
        TurretKind[] fullArsenal = [.. act3Thunder, TurretKind.SunBlocker];

        return Array.AsReadOnly([
            new CampaignMission(
                Id: 1,
                Code: "T1",
                Act: CampaignAct.Training,
                Title: "Bridges & Storm Power",
                Briefing: "Master bridge weaving across the clouds and consecrate dormant geysers to harvest Storm Power.",
                ObjectiveSummary: "Accumulate 400 Storm Power by bridging to neutral geysers.",
                EnemyAi: AiProfile.Passive,
                PlayerStartPower: 220f,
                EnemyStartPower: 100f,
                PlayerUnlockedTurrets: trainingBasic,
                EnemyAllowedTurrets: [TurretKind.Cannon],
                UnlockReward: null,
                RequireSunBlockerSurvival: false,
                TargetStormPowerGoal: 400,
                BuildMap: BuildT1Map),

            new CampaignMission(
                Id: 2,
                Code: "T2",
                Act: CampaignAct.Training,
                Title: "Golems & Sacrifice",
                Briefing: "Build bridges to the rival isle, stun the enemy High Priest, and perform the 5-rune Sacrifice at your Altar.",
                ObjectiveSummary: "Sacrifice the enemy High Priest on your Altar.",
                EnemyAi: AiProfile.Passive,
                PlayerStartPower: 280f,
                EnemyStartPower: 120f,
                PlayerUnlockedTurrets: trainingRitual,
                EnemyAllowedTurrets: [TurretKind.Cannon],
                UnlockReward: null,
                RequireSunBlockerSurvival: false,
                TargetStormPowerGoal: 0,
                BuildMap: BuildT2Map),

            new CampaignMission(
                Id: 3,
                Code: "C1-1",
                Act: CampaignAct.StruggleForFreedom,
                Title: "The War Begins",
                Briefing: "Fury raiders probe your borders. Seize the central geyser island before enemy skirmishers fortify it.",
                ObjectiveSummary: "Defeat the rival High Priest and claim the Crossbow schematic.",
                EnemyAi: AiProfile.Harasser,
                PlayerStartPower: 260f,
                EnemyStartPower: 220f,
                PlayerUnlockedTurrets: act1Start,
                EnemyAllowedTurrets: [TurretKind.Cannon, TurretKind.DiscThrower],
                UnlockReward: TurretKind.Crossbow,
                RequireSunBlockerSurvival: false,
                TargetStormPowerGoal: 0,
                BuildMap: BuildC1_1Map),

            new CampaignMission(
                Id: 4,
                Code: "C1-2",
                Act: CampaignAct.StruggleForFreedom,
                Title: "The Master of Whirligigs",
                Briefing: "A Whirlibase launches aerial raiders across the abyss. Sever its bridge anchor or overwhelm its island.",
                ObjectiveSummary: "Capture and sacrifice the Master of Whirligigs to unlock Whirlibase.",
                EnemyAi: AiProfile.Harasser,
                PlayerStartPower: 280f,
                EnemyStartPower: 260f,
                PlayerUnlockedTurrets: act1Crossbow,
                EnemyAllowedTurrets: [TurretKind.Cannon, TurretKind.Crossbow, TurretKind.Whirlibase],
                UnlockReward: TurretKind.Whirlibase,
                RequireSunBlockerSurvival: false,
                TargetStormPowerGoal: 0,
                BuildMap: BuildC1_2Map),

            new CampaignMission(
                Id: 5,
                Code: "C1-3",
                Act: CampaignAct.StruggleForFreedom,
                Title: "Save the Island",
                Briefing: "Heavy Sun assaults threaten our forward bastion. Hold the twin-isle span and counterattack.",
                ObjectiveSummary: "Repel the assault and sacrifice the enemy High Priest to unlock SunTower.",
                EnemyAi: AiProfile.Aggressive,
                PlayerStartPower: 320f,
                EnemyStartPower: 320f,
                PlayerUnlockedTurrets: act1Whirlibase,
                EnemyAllowedTurrets: [TurretKind.Cannon, TurretKind.DiscThrower, TurretKind.SunTower],
                UnlockReward: TurretKind.SunTower,
                RequireSunBlockerSurvival: false,
                TargetStormPowerGoal: 0,
                BuildMap: BuildC1_3Map),

            new CampaignMission(
                Id: 6,
                Code: "C1-4",
                Act: CampaignAct.StruggleForFreedom,
                Title: "Thundering Alliance",
                Briefing: "Contest a sprawling archipelago rich with dormant geysers while breaking the Rain-aligned blockade.",
                ObjectiveSummary: "Sacrifice the enemy High Priest to unlock RainTower.",
                EnemyAi: AiProfile.Aggressive,
                PlayerStartPower: 340f,
                EnemyStartPower: 350f,
                PlayerUnlockedTurrets: act1SunTower,
                EnemyAllowedTurrets: [TurretKind.Crossbow, TurretKind.SunTower, TurretKind.RainTower],
                UnlockReward: TurretKind.RainTower,
                RequireSunBlockerSurvival: false,
                TargetStormPowerGoal: 0,
                BuildMap: BuildC1_4Map),

            new CampaignMission(
                Id: 7,
                Code: "C2-1",
                Act: CampaignAct.ANationRises,
                Title: "The Noose",
                Briefing: "Advance through narrow sky-lanes flanked by Wind sentries and tighten your bridge encirclement.",
                ObjectiveSummary: "Break the chokepoint and sacrifice the enemy High Priest to unlock WindTower.",
                EnemyAi: AiProfile.Aggressive,
                PlayerStartPower: 360f,
                EnemyStartPower: 380f,
                PlayerUnlockedTurrets: act2Start,
                EnemyAllowedTurrets: [TurretKind.Crossbow, TurretKind.WindTower, TurretKind.SunTower],
                UnlockReward: TurretKind.WindTower,
                RequireSunBlockerSurvival: false,
                TargetStormPowerGoal: 0,
                BuildMap: BuildC2_1Map),

            new CampaignMission(
                Id: 8,
                Code: "C2-2",
                Act: CampaignAct.ANationRises,
                Title: "Rain vs. Rain",
                Briefing: "Dual Rain Towers regenerate the enemy citadel. Focus fire or sever the bridges feeding their flank.",
                ObjectiveSummary: "Overcome the dual Rain Tower fortress and sacrifice the enemy High Priest.",
                EnemyAi: AiProfile.Fortress,
                PlayerStartPower: 400f,
                EnemyStartPower: 420f,
                PlayerUnlockedTurrets: act2Wind,
                EnemyAllowedTurrets: [TurretKind.RainTower, TurretKind.Crossbow, TurretKind.SunBlocker],
                UnlockReward: null,
                RequireSunBlockerSurvival: false,
                TargetStormPowerGoal: 0,
                BuildMap: BuildC2_2Map),

            new CampaignMission(
                Id: 9,
                Code: "C2-3",
                Act: CampaignAct.ANationRises,
                Title: "Surrounded",
                Briefing: "Three enemy outposts encircle your central island. Sever their approach bridges and strike back.",
                ObjectiveSummary: "Survive the three-front siege and sacrifice the enemy High Priest.",
                EnemyAi: AiProfile.Aggressive,
                PlayerStartPower: 420f,
                EnemyStartPower: 460f,
                PlayerUnlockedTurrets: act2Wind,
                EnemyAllowedTurrets: [TurretKind.Cannon, TurretKind.Crossbow, TurretKind.WindTower, TurretKind.SunTower],
                UnlockReward: null,
                RequireSunBlockerSurvival: false,
                TargetStormPowerGoal: 0,
                BuildMap: BuildC2_3Map),

            new CampaignMission(
                Id: 10,
                Code: "C3-1",
                Act: CampaignAct.CompleteVictory,
                Title: "Breaking Through",
                Briefing: "Crack a heavily armored SunBlocker bastion guarding the Thunder Citadel.",
                ObjectiveSummary: "Breach the fortress wall and sacrifice the High Priest to unlock ThunderCannon.",
                EnemyAi: AiProfile.Fortress,
                PlayerStartPower: 450f,
                EnemyStartPower: 500f,
                PlayerUnlockedTurrets: act2Wind,
                EnemyAllowedTurrets: [TurretKind.SunBlocker, TurretKind.SunTower, TurretKind.RainTower, TurretKind.ThunderCannon],
                UnlockReward: TurretKind.ThunderCannon,
                RequireSunBlockerSurvival: false,
                TargetStormPowerGoal: 0,
                BuildMap: BuildC3_1Map),

            new CampaignMission(
                Id: 11,
                Code: "C3-2",
                Act: CampaignAct.CompleteVictory,
                Title: "Enemy Territory",
                Briefing: "Island-hop across contested archipelagos deep inside enemy airspace.",
                ObjectiveSummary: "Secure forward geysers and sacrifice the enemy High Priest.",
                EnemyAi: AiProfile.Aggressive,
                PlayerStartPower: 480f,
                EnemyStartPower: 540f,
                PlayerUnlockedTurrets: act3Thunder,
                EnemyAllowedTurrets: [TurretKind.Crossbow, TurretKind.WindTower, TurretKind.RainTower, TurretKind.ThunderCannon],
                UnlockReward: null,
                RequireSunBlockerSurvival: false,
                TargetStormPowerGoal: 0,
                BuildMap: BuildC3_2Map),

            new CampaignMission(
                Id: 12,
                Code: "C3-3",
                Act: CampaignAct.CompleteVictory,
                Title: "The Final Confrontation",
                Briefing: "Protect your sacred SunBlocker anchor while storming the ThunderCannon battery guarding the Supreme High Priest.",
                ObjectiveSummary: "Keep your SunBlocker intact and sacrifice the Supreme High Priest.",
                EnemyAi: AiProfile.Fortress,
                PlayerStartPower: 550f,
                EnemyStartPower: 620f,
                PlayerUnlockedTurrets: fullArsenal,
                EnemyAllowedTurrets: [TurretKind.SunTower, TurretKind.RainTower, TurretKind.WindTower, TurretKind.ThunderCannon, TurretKind.SunBlocker],
                UnlockReward: null,
                RequireSunBlockerSurvival: true,
                TargetStormPowerGoal: 0,
                BuildMap: BuildC3_3Map),
        ]);
    }

    private static CampaignMapSetup BuildT1Map()
    {
        IslandGrid grid = new();
        StampRoundedIsland(grid, new(-5, 0), ownerId: 1);
        grid.SetTile(new(-5, 0), new(TileKind.Geyser, 1, GeyserState.Active));
        grid.SetTile(new(-6, -1), new(TileKind.Temple, 1));

        // Nearby neutral geyser islands to practice bridging
        StampRectIsland(grid, new(0, -1), new(2, 1), ownerId: 0);
        grid.SetTile(new(1, 0), new(TileKind.Geyser, 0, GeyserState.Dormant));

        StampRectIsland(grid, new(0, -5), new(1, -4), ownerId: 0);
        grid.SetTile(new(0, -5), new(TileKind.Geyser, 0, GeyserState.Dormant));

        StampRoundedIsland(grid, new(7, 0), ownerId: 2);
        grid.SetTile(new(7, 0), new(TileKind.Geyser, 2, GeyserState.Active));
        grid.SetTile(new(8, 1), new(TileKind.Temple, 2));

        return new CampaignMapSetup(grid, new(-4, 0), new(6, 0), []);
    }

    private static CampaignMapSetup BuildT2Map()
    {
        IslandGrid grid = new();
        StampRoundedIsland(grid, new(-5, 0), ownerId: 1);
        grid.SetTile(new(-5, 0), new(TileKind.Geyser, 1, GeyserState.Active));
        grid.SetTile(new(-6, -1), new(TileKind.Temple, 1));

        StampRectIsland(grid, new(-1, -1), new(1, 1), ownerId: 0);
        grid.SetTile(new(0, 0), new(TileKind.Geyser, 0, GeyserState.Dormant));

        StampRoundedIsland(grid, new(5, 0), ownerId: 2);
        grid.SetTile(new(5, 0), new(TileKind.Geyser, 2, GeyserState.Active));
        grid.SetTile(new(6, 1), new(TileKind.Temple, 2));

        List<(GridCoord, int, TurretKind)> turrets =
        [
            (new(-6, 1), 1, TurretKind.Altar),
            (new(-4, -1), 1, TurretKind.SunWorkshop),
            (new(4, 1), 2, TurretKind.Cannon),
        ];

        return new CampaignMapSetup(grid, new(-4, 0), new(4, 0), turrets.AsReadOnly());
    }

    private static CampaignMapSetup BuildC1_1Map()
    {
        IslandGrid grid = new();
        StampRoundedIsland(grid, new(-6, 1), ownerId: 1);
        grid.SetTile(new(-6, 1), new(TileKind.Geyser, 1, GeyserState.Active));
        grid.SetTile(new(-7, 0), new(TileKind.Temple, 1));

        StampCrossIsland(grid, new(0, 0), ownerId: 0);
        grid.SetTile(new(0, 0), new(TileKind.Geyser, 0, GeyserState.Dormant));

        StampRoundedIsland(grid, new(6, -1), ownerId: 2);
        grid.SetTile(new(6, -1), new(TileKind.Geyser, 2, GeyserState.Active));
        grid.SetTile(new(7, 0), new(TileKind.Temple, 2));

        List<(GridCoord, int, TurretKind)> turrets =
        [
            (new(-4, 1), 1, TurretKind.Cannon),
            (new(4, -1), 2, TurretKind.Cannon),
            (new(5, -2), 2, TurretKind.DiscThrower),
        ];

        return new CampaignMapSetup(grid, new(-5, 1), new(5, -1), turrets.AsReadOnly());
    }

    private static CampaignMapSetup BuildC1_2Map()
    {
        IslandGrid grid = new();
        StampRoundedIsland(grid, new(-6, 0), ownerId: 1);
        grid.SetTile(new(-6, 0), new(TileKind.Geyser, 1, GeyserState.Active));
        grid.SetTile(new(-7, -1), new(TileKind.Temple, 1));

        StampRectIsland(grid, new(-1, -4), new(1, -2), ownerId: 0);
        grid.SetTile(new(0, -3), new(TileKind.Geyser, 0, GeyserState.Dormant));

        StampRectIsland(grid, new(-1, 2), new(1, 4), ownerId: 0);
        grid.SetTile(new(0, 3), new(TileKind.Geyser, 0, GeyserState.Dormant));

        StampRoundedIsland(grid, new(6, 0), ownerId: 2);
        grid.SetTile(new(6, 0), new(TileKind.Geyser, 2, GeyserState.Active));
        grid.SetTile(new(7, 1), new(TileKind.Temple, 2));

        List<(GridCoord, int, TurretKind)> turrets =
        [
            (new(-4, 0), 1, TurretKind.Cannon),
            (new(5, -1), 2, TurretKind.Whirlibase),
            (new(4, 1), 2, TurretKind.Crossbow),
        ];

        return new CampaignMapSetup(grid, new(-5, 0), new(5, 0), turrets.AsReadOnly());
    }

    private static CampaignMapSetup BuildC1_3Map()
    {
        IslandGrid grid = new();
        // Twin player stronghold connected by a starting bridge
        StampRoundedIsland(grid, new(-7, 0), ownerId: 1);
        grid.SetTile(new(-7, 0), new(TileKind.Geyser, 1, GeyserState.Active));
        grid.SetTile(new(-8, -1), new(TileKind.Temple, 1));

        StampRectIsland(grid, new(-3, -1), new(-2, 1), ownerId: 1);
        StampBridgeSegment(grid, new(-4, 0), new(-4, 0), ownerId: 1);

        // Twin stepping-stone geysers
        StampRectIsland(grid, new(1, -3), new(2, -2), ownerId: 0);
        grid.SetTile(new(1, -3), new(TileKind.Geyser, 0, GeyserState.Dormant));
        StampRectIsland(grid, new(1, 2), new(2, 3), ownerId: 0);
        grid.SetTile(new(2, 3), new(TileKind.Geyser, 0, GeyserState.Dormant));

        StampRoundedIsland(grid, new(7, 0), ownerId: 2);
        grid.SetTile(new(7, 0), new(TileKind.Geyser, 2, GeyserState.Active));
        grid.SetTile(new(8, 1), new(TileKind.Temple, 2));

        List<(GridCoord, int, TurretKind)> turrets =
        [
            (new(-2, 0), 1, TurretKind.SunBlocker),
            (new(-3, 1), 1, TurretKind.Cannon),
            (new(5, 0), 2, TurretKind.SunTower),
            (new(6, -1), 2, TurretKind.Crossbow),
        ];

        return new CampaignMapSetup(grid, new(-6, 0), new(6, 0), turrets.AsReadOnly());
    }

    private static CampaignMapSetup BuildC1_4Map()
    {
        IslandGrid grid = new();
        StampRoundedIsland(grid, new(-7, -2), ownerId: 1);
        grid.SetTile(new(-7, -2), new(TileKind.Geyser, 1, GeyserState.Active));
        grid.SetTile(new(-8, -3), new(TileKind.Temple, 1));

        // Rich central archipelago
        StampRectIsland(grid, new(-2, -1), new(0, 1), ownerId: 0);
        grid.SetTile(new(-1, 0), new(TileKind.Geyser, 0, GeyserState.Dormant));

        StampRectIsland(grid, new(1, -5), new(3, -3), ownerId: 0);
        grid.SetTile(new(2, -4), new(TileKind.Geyser, 0, GeyserState.Dormant));

        StampRectIsland(grid, new(-2, 3), new(0, 5), ownerId: 0);
        grid.SetTile(new(-1, 4), new(TileKind.Geyser, 0, GeyserState.Dormant));

        StampRoundedIsland(grid, new(7, 2), ownerId: 2);
        grid.SetTile(new(7, 2), new(TileKind.Geyser, 2, GeyserState.Active));
        grid.SetTile(new(8, 3), new(TileKind.Temple, 2));

        List<(GridCoord, int, TurretKind)> turrets =
        [
            (new(-5, -2), 1, TurretKind.Crossbow),
            (new(5, 2), 2, TurretKind.RainTower),
            (new(6, 1), 2, TurretKind.SunTower),
        ];

        return new CampaignMapSetup(grid, new(-6, -2), new(6, 2), turrets.AsReadOnly());
    }

    private static CampaignMapSetup BuildC2_1Map()
    {
        IslandGrid grid = new();
        StampRoundedIsland(grid, new(-7, 0), ownerId: 1);
        grid.SetTile(new(-7, 0), new(TileKind.Geyser, 1, GeyserState.Active));
        grid.SetTile(new(-8, -1), new(TileKind.Temple, 1));

        // Curved northern and southern chokepoints
        StampRectIsland(grid, new(-2, -4), new(0, -3), ownerId: 0);
        grid.SetTile(new(-1, -4), new(TileKind.Geyser, 0, GeyserState.Dormant));

        StampRectIsland(grid, new(1, 3), new(3, 4), ownerId: 0);
        grid.SetTile(new(2, 4), new(TileKind.Geyser, 0, GeyserState.Dormant));

        StampRectIsland(grid, new(4, -1), new(5, 1), ownerId: 2);
        StampRoundedIsland(grid, new(9, 0), ownerId: 2);
        grid.SetTile(new(9, 0), new(TileKind.Geyser, 2, GeyserState.Active));
        grid.SetTile(new(10, 1), new(TileKind.Temple, 2));
        StampBridgeSegment(grid, new(6, 0), new(6, 0), ownerId: 2);

        List<(GridCoord, int, TurretKind)> turrets =
        [
            (new(-5, 0), 1, TurretKind.SunTower),
            (new(4, 0), 2, TurretKind.WindTower),
            (new(4, -1), 2, TurretKind.Crossbow),
            (new(8, 1), 2, TurretKind.SunTower),
        ];

        return new CampaignMapSetup(grid, new(-6, 0), new(8, 0), turrets.AsReadOnly());
    }

    private static CampaignMapSetup BuildC2_2Map()
    {
        IslandGrid grid = new();
        StampRoundedIsland(grid, new(-7, 0), ownerId: 1);
        grid.SetTile(new(-7, 0), new(TileKind.Geyser, 1, GeyserState.Active));
        grid.SetTile(new(-8, -1), new(TileKind.Temple, 1));

        StampCrossIsland(grid, new(0, -3), ownerId: 0);
        grid.SetTile(new(0, -3), new(TileKind.Geyser, 0, GeyserState.Dormant));
        StampCrossIsland(grid, new(0, 3), ownerId: 0);
        grid.SetTile(new(0, 3), new(TileKind.Geyser, 0, GeyserState.Dormant));

        StampRoundedIsland(grid, new(7, 0), ownerId: 2);
        grid.SetTile(new(7, 0), new(TileKind.Geyser, 2, GeyserState.Active));
        grid.SetTile(new(8, 1), new(TileKind.Temple, 2));

        List<(GridCoord, int, TurretKind)> turrets =
        [
            (new(-5, -1), 1, TurretKind.RainTower),
            (new(5, -1), 2, TurretKind.RainTower),
            (new(5, 1), 2, TurretKind.RainTower),
            (new(6, -1), 2, TurretKind.SunBlocker),
        ];

        return new CampaignMapSetup(grid, new(-6, 0), new(6, 0), turrets.AsReadOnly());
    }

    private static CampaignMapSetup BuildC2_3Map()
    {
        IslandGrid grid = new();
        // Central player island
        StampRoundedIsland(grid, new(0, 0), ownerId: 1);
        grid.SetTile(new(0, 0), new(TileKind.Geyser, 1, GeyserState.Active));
        grid.SetTile(new(-1, -1), new(TileKind.Temple, 1));

        // 3 surrounding enemy outposts (North, East, South-West)
        StampRectIsland(grid, new(-1, -7), new(1, -5), ownerId: 2);
        grid.SetTile(new(0, -6), new(TileKind.Geyser, 2, GeyserState.Active));

        StampRectIsland(grid, new(6, -1), new(8, 1), ownerId: 2);
        grid.SetTile(new(7, 0), new(TileKind.Geyser, 2, GeyserState.Active));
        grid.SetTile(new(8, 1), new(TileKind.Temple, 2));

        StampRectIsland(grid, new(-7, 5), new(-5, 7), ownerId: 2);
        grid.SetTile(new(-6, 6), new(TileKind.Geyser, 2, GeyserState.Active));

        List<(GridCoord, int, TurretKind)> turrets =
        [
            (new(0, -5), 2, TurretKind.Crossbow),
            (new(6, 0), 2, TurretKind.SunTower),
            (new(-5, 6), 2, TurretKind.WindTower),
        ];

        return new CampaignMapSetup(grid, new(1, 0), new(7, -1), turrets.AsReadOnly());
    }

    private static CampaignMapSetup BuildC3_1Map()
    {
        IslandGrid grid = new();
        StampRoundedIsland(grid, new(-8, 0), ownerId: 1);
        grid.SetTile(new(-8, 0), new(TileKind.Geyser, 1, GeyserState.Active));
        grid.SetTile(new(-9, -1), new(TileKind.Temple, 1));

        StampRectIsland(grid, new(-2, -2), new(0, 2), ownerId: 0);
        grid.SetTile(new(-1, 0), new(TileKind.Geyser, 0, GeyserState.Dormant));

        // Enemy fortress wall + main citadel
        StampRectIsland(grid, new(4, -3), new(5, 3), ownerId: 2);
        StampRoundedIsland(grid, new(9, 0), ownerId: 2);
        grid.SetTile(new(9, 0), new(TileKind.Geyser, 2, GeyserState.Active));
        grid.SetTile(new(10, 1), new(TileKind.Temple, 2));
        StampBridgeSegment(grid, new(6, 0), new(6, 0), ownerId: 2);

        List<(GridCoord, int, TurretKind)> turrets =
        [
            (new(4, -2), 2, TurretKind.SunBlocker),
            (new(4, 0), 2, TurretKind.SunBlocker),
            (new(4, 2), 2, TurretKind.SunBlocker),
            (new(5, -1), 2, TurretKind.SunTower),
            (new(5, 1), 2, TurretKind.RainTower),
            (new(8, -1), 2, TurretKind.ThunderCannon),
        ];

        return new CampaignMapSetup(grid, new(-7, 0), new(8, 0), turrets.AsReadOnly());
    }

    private static CampaignMapSetup BuildC3_2Map()
    {
        IslandGrid grid = new();
        StampRoundedIsland(grid, new(-8, -3), ownerId: 1);
        grid.SetTile(new(-8, -3), new(TileKind.Geyser, 1, GeyserState.Active));
        grid.SetTile(new(-9, -4), new(TileKind.Temple, 1));

        // Deep contested archipelago (4 neutral islands + forward enemy outpost)
        StampRectIsland(grid, new(-3, -3), new(-2, -2), ownerId: 0);
        grid.SetTile(new(-3, -3), new(TileKind.Geyser, 0, GeyserState.Dormant));

        StampRectIsland(grid, new(-3, 2), new(-1, 3), ownerId: 0);
        grid.SetTile(new(-2, 2), new(TileKind.Geyser, 0, GeyserState.Dormant));

        StampRectIsland(grid, new(1, -1), new(3, 1), ownerId: 0);
        grid.SetTile(new(2, 0), new(TileKind.Geyser, 0, GeyserState.Dormant));

        StampRectIsland(grid, new(2, -5), new(4, -4), ownerId: 2);
        StampRoundedIsland(grid, new(8, 3), ownerId: 2);
        grid.SetTile(new(8, 3), new(TileKind.Geyser, 2, GeyserState.Active));
        grid.SetTile(new(9, 4), new(TileKind.Temple, 2));

        List<(GridCoord, int, TurretKind)> turrets =
        [
            (new(3, -5), 2, TurretKind.WindTower),
            (new(6, 3), 2, TurretKind.RainTower),
            (new(7, 2), 2, TurretKind.ThunderCannon),
        ];

        return new CampaignMapSetup(grid, new(-7, -3), new(7, 3), turrets.AsReadOnly());
    }

    private static CampaignMapSetup BuildC3_3Map()
    {
        IslandGrid grid = new();
        StampRoundedIsland(grid, new(-9, 0), ownerId: 1);
        grid.SetTile(new(-9, 0), new(TileKind.Geyser, 1, GeyserState.Active));
        grid.SetTile(new(-10, -1), new(TileKind.Temple, 1));

        // Central bridgeheads
        StampCrossIsland(grid, new(-2, -3), ownerId: 0);
        grid.SetTile(new(-2, -3), new(TileKind.Geyser, 0, GeyserState.Dormant));
        StampCrossIsland(grid, new(-2, 3), ownerId: 0);
        grid.SetTile(new(-2, 3), new(TileKind.Geyser, 0, GeyserState.Dormant));

        // Enemy outer battery lane + Supreme Citadel
        StampRectIsland(grid, new(4, -2), new(5, 2), ownerId: 2);
        StampRoundedIsland(grid, new(9, 0), ownerId: 2);
        grid.SetTile(new(9, 0), new(TileKind.Geyser, 2, GeyserState.Active));
        grid.SetTile(new(10, 1), new(TileKind.Temple, 2));
        StampBridgeSegment(grid, new(6, 0), new(6, 0), ownerId: 2);

        List<(GridCoord, int, TurretKind)> turrets =
        [
            // Player must protect this SunBlocker
            (new(-7, 0), 1, TurretKind.SunBlocker),
            (new(-8, 1), 1, TurretKind.Altar),
            // Enemy ThunderCannon battery guarding main lane
            (new(4, -1), 2, TurretKind.ThunderCannon),
            (new(4, 1), 2, TurretKind.ThunderCannon),
            (new(5, 0), 2, TurretKind.RainTower),
            (new(7, -1), 2, TurretKind.SunTower),
            (new(7, 1), 2, TurretKind.WindTower),
        ];

        return new CampaignMapSetup(grid, new(-8, 0), new(8, 0), turrets.AsReadOnly());
    }

    private static void StampRoundedIsland(IslandGrid grid, GridCoord center, int ownerId)
    {
        for (int dx = -2; dx <= 2; dx++)
        {
            for (int dy = -2; dy <= 2; dy++)
            {
                bool isCorner = Math.Abs(dx) == 2 && Math.Abs(dy) == 2;
                if (isCorner)
                {
                    continue;
                }

                grid.SetTile(center + new GridCoord(dx, dy), new GridTile(TileKind.Island, ownerId));
            }
        }
    }

    private static void StampRectIsland(IslandGrid grid, GridCoord min, GridCoord max, int ownerId)
    {
        for (int x = min.X; x <= max.X; x++)
        {
            for (int y = min.Y; y <= max.Y; y++)
            {
                grid.SetTile(new GridCoord(x, y), new GridTile(TileKind.Island, ownerId));
            }
        }
    }

    private static void StampCrossIsland(IslandGrid grid, GridCoord center, int ownerId)
    {
        for (int dx = -1; dx <= 1; dx++)
        {
            for (int dy = -1; dy <= 1; dy++)
            {
                grid.SetTile(center + new GridCoord(dx, dy), new GridTile(TileKind.Island, ownerId));
            }
        }

        grid.SetTile(center + new GridCoord(2, 0), new GridTile(TileKind.Island, ownerId));
        grid.SetTile(center + new GridCoord(-2, 0), new GridTile(TileKind.Island, ownerId));
        grid.SetTile(center + new GridCoord(0, 2), new GridTile(TileKind.Island, ownerId));
        grid.SetTile(center + new GridCoord(0, -2), new GridTile(TileKind.Island, ownerId));
    }

    private static void StampBridgeSegment(IslandGrid grid, GridCoord from, GridCoord to, int ownerId)
    {
        int stepX = Math.Sign(to.X - from.X);
        int stepY = Math.Sign(to.Y - from.Y);
        GridCoord current = from;
        while (true)
        {
            grid.SetTile(current, new GridTile(TileKind.Bridge, ownerId));
            if (current == to)
            {
                break;
            }

            current = new GridCoord(current.X + stepX, current.Y + stepY);
        }
    }
}
