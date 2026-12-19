namespace NetStorm.Core;

public sealed record SkirmishConfig(
    FuryAlignment PlayerFury,
    AiDifficulty Difficulty,
    int IslandCount,
    int Seed);

public static class SkirmishGenerator
{
    public static CampaignMission BuildMission(SkirmishConfig config)
    {
        ArgumentNullException.ThrowIfNull(config);

        int clampedIslands = Math.Clamp(config.IslandCount, 3, 6);
        AiProfile enemyAi = config.Difficulty switch
        {
            AiDifficulty.Novice => AiProfile.Harasser,
            AiDifficulty.HighPriest => AiProfile.Aggressive,
            AiDifficulty.StormLord => AiProfile.Fortress,
            _ => throw new ArgumentOutOfRangeException(nameof(config), config.Difficulty, "Unknown AI difficulty."),
        };

        IReadOnlyList<TurretKind> playerUnlockedTurrets = GetFuryUnlockedTurrets(config.PlayerFury);
        IReadOnlyList<TurretKind> enemyAllowedTurrets = GetEnemyAllowedTurrets(config.Difficulty);
        float playerStartPower = 320f;
        float enemyStartPower = MathF.Round(320f * config.Difficulty.GetIncomeMultiplier());

        return new CampaignMission(
            Id: 99,
            Code: "SKR",
            Act: CampaignAct.ANationRises,
            Title: $"Skirmish: {config.PlayerFury} Fury ({clampedIslands} Isles)",
            Briefing: $"Procedural {clampedIslands}-island archipelago against a {config.Difficulty} rival High Priest. Consecrate dormant geysers and claim victory.",
            ObjectiveSummary: "Consecrate neutral geysers, shatter rival spans, and sacrifice the enemy High Priest on your Altar.",
            EnemyAi: enemyAi,
            PlayerStartPower: playerStartPower,
            EnemyStartPower: enemyStartPower,
            PlayerUnlockedTurrets: playerUnlockedTurrets,
            EnemyAllowedTurrets: enemyAllowedTurrets,
            UnlockReward: null,
            RequireSunBlockerSurvival: false,
            TargetStormPowerGoal: 0,
            BuildMap: () => BuildSkirmishMap(config, clampedIslands));
    }

    private static IReadOnlyList<TurretKind> GetFuryUnlockedTurrets(FuryAlignment fury) => fury switch
    {
        FuryAlignment.Sun => Array.AsReadOnly(
        [
            TurretKind.Cannon,
            TurretKind.DiscThrower,
            TurretKind.SunTower,
            TurretKind.SunBlocker,
            TurretKind.SunWorkshop,
            TurretKind.Altar,
        ]),
        FuryAlignment.Wind => Array.AsReadOnly(
        [
            TurretKind.WindTower,
            TurretKind.Crossbow,
            TurretKind.Whirlibase,
            TurretKind.SunWorkshop,
            TurretKind.Altar,
        ]),
        FuryAlignment.Rain => Array.AsReadOnly(
        [
            TurretKind.RainTower,
            TurretKind.Cannon,
            TurretKind.Crossbow,
            TurretKind.SunWorkshop,
            TurretKind.Altar,
        ]),
        FuryAlignment.Thunder => Array.AsReadOnly(
        [
            TurretKind.ThunderCannon,
            TurretKind.Cannon,
            TurretKind.SunBlocker,
            TurretKind.SunWorkshop,
            TurretKind.Altar,
        ]),
        _ => throw new ArgumentOutOfRangeException(nameof(fury), fury, "Unknown Fury alignment."),
    };

    private static IReadOnlyList<TurretKind> GetEnemyAllowedTurrets(AiDifficulty difficulty) => difficulty switch
    {
        AiDifficulty.Novice => Array.AsReadOnly([TurretKind.Cannon, TurretKind.Crossbow]),
        AiDifficulty.HighPriest => Array.AsReadOnly([TurretKind.Cannon, TurretKind.DiscThrower, TurretKind.Crossbow, TurretKind.WindTower]),
        AiDifficulty.StormLord => Array.AsReadOnly(
        [
            TurretKind.Cannon,
            TurretKind.DiscThrower,
            TurretKind.SunTower,
            TurretKind.RainTower,
            TurretKind.WindTower,
            TurretKind.ThunderCannon,
            TurretKind.SunBlocker,
        ]),
        _ => throw new ArgumentOutOfRangeException(nameof(difficulty), difficulty, "Unknown AI difficulty."),
    };

    private static CampaignMapSetup BuildSkirmishMap(SkirmishConfig config, int clampedIslands)
    {
        Random rng = new(config.Seed);
        IslandGrid grid = new();

        GridCoord playerCenter = new(-9, 0);
        StampRoundedIsland(grid, playerCenter, ownerId: 1);
        grid.SetTile(playerCenter, new GridTile(TileKind.Geyser, OwnerId: 1, GeyserState.Active));
        grid.SetTile(new GridCoord(-10, -1), new GridTile(TileKind.Temple, OwnerId: 1));
        GridCoord playerPriestStart = new(-8, 0);

        GridCoord enemyCenter = new(9, 0);
        StampRoundedIsland(grid, enemyCenter, ownerId: 2);
        grid.SetTile(enemyCenter, new GridTile(TileKind.Geyser, OwnerId: 2, GeyserState.Active));
        grid.SetTile(new GridCoord(10, 1), new GridTile(TileKind.Temple, OwnerId: 2));
        GridCoord enemyPriestStart = new(8, 0);

        int neutralCount = clampedIslands - 2;
        foreach (GridCoord center in PickNeutralCenters(neutralCount, rng))
        {
            StampNeutralIslet(grid, center);
        }

        List<(GridCoord Coord, int OwnerId, TurretKind Kind)> startingTurrets =
        [
            (new GridCoord(-10, 1), 1, TurretKind.Altar),
            (new GridCoord(-8, -1), 1, TurretKind.SunWorkshop),
        ];

        switch (config.PlayerFury)
        {
            case FuryAlignment.Sun:
                startingTurrets.Add((new GridCoord(-7, 0), 1, TurretKind.Cannon));
                startingTurrets.Add((new GridCoord(-7, 1), 1, TurretKind.SunBlocker));
                break;
            case FuryAlignment.Wind:
                startingTurrets.Add((new GridCoord(-7, 0), 1, TurretKind.WindTower));
                startingTurrets.Add((new GridCoord(-7, -1), 1, TurretKind.Crossbow));
                break;
            case FuryAlignment.Rain:
                startingTurrets.Add((new GridCoord(-7, 0), 1, TurretKind.RainTower));
                startingTurrets.Add((new GridCoord(-7, -1), 1, TurretKind.Cannon));
                break;
            case FuryAlignment.Thunder:
                startingTurrets.Add((new GridCoord(-7, 0), 1, TurretKind.Cannon));
                startingTurrets.Add((new GridCoord(-7, 1), 1, TurretKind.SunBlocker));
                break;
        }

        startingTurrets.Add((new GridCoord(10, -1), 2, TurretKind.Altar));
        startingTurrets.Add((new GridCoord(8, 1), 2, TurretKind.SunWorkshop));

        switch (config.Difficulty)
        {
            case AiDifficulty.Novice:
                startingTurrets.Add((new GridCoord(7, 0), 2, TurretKind.Cannon));
                break;
            case AiDifficulty.HighPriest:
                startingTurrets.Add((new GridCoord(7, 0), 2, TurretKind.DiscThrower));
                startingTurrets.Add((new GridCoord(7, -1), 2, TurretKind.Crossbow));
                break;
            case AiDifficulty.StormLord:
                startingTurrets.Add((new GridCoord(7, 0), 2, TurretKind.SunTower));
                startingTurrets.Add((new GridCoord(7, 1), 2, TurretKind.RainTower));
                startingTurrets.Add((new GridCoord(7, -1), 2, TurretKind.SunBlocker));
                break;
        }

        return new CampaignMapSetup(
            grid,
            playerPriestStart,
            enemyPriestStart,
            startingTurrets.AsReadOnly());
    }

    private static List<GridCoord> PickNeutralCenters(int neutralCount, Random rng)
    {
        return neutralCount switch
        {
            1 => [new GridCoord(rng.Next(-1, 2), rng.Next(-2, 3))],
            2 =>
            [
                new GridCoord(rng.Next(-2, 3), -4 - rng.Next(0, 2)),
                new GridCoord(rng.Next(-2, 3), 4 + rng.Next(0, 2)),
            ],
            3 =>
            [
                new GridCoord(rng.Next(-1, 2), 0),
                new GridCoord(rng.Next(-2, 3), -4 - rng.Next(0, 2)),
                new GridCoord(rng.Next(-2, 3), 4 + rng.Next(0, 2)),
            ],
            _ =>
            [
                new GridCoord(-3 + rng.Next(0, 2), -4 + rng.Next(-1, 2)),
                new GridCoord(3 - rng.Next(0, 2), -4 + rng.Next(-1, 2)),
                new GridCoord(-3 + rng.Next(0, 2), 4 + rng.Next(-1, 2)),
                new GridCoord(3 - rng.Next(0, 2), 4 + rng.Next(-1, 2)),
            ],
        };
    }

    private static void StampRoundedIsland(IslandGrid grid, GridCoord center, int ownerId)
    {
        for (int dx = -2; dx <= 2; dx++)
        {
            for (int dy = -2; dy <= 2; dy++)
            {
                if (Math.Abs(dx) == 2 && Math.Abs(dy) == 2)
                {
                    continue;
                }

                grid.SetTile(center + new GridCoord(dx, dy), new GridTile(TileKind.Island, ownerId));
            }
        }
    }

    private static void StampNeutralIslet(IslandGrid grid, GridCoord center)
    {
        for (int dx = -1; dx <= 1; dx++)
        {
            for (int dy = -1; dy <= 1; dy++)
            {
                grid.SetTile(center + new GridCoord(dx, dy), new GridTile(TileKind.Island, OwnerId: 0));
            }
        }

        grid.SetTile(center, new GridTile(TileKind.Geyser, OwnerId: 0, GeyserState.Dormant));
    }
}
