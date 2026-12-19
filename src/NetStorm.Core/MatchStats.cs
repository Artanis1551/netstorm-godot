namespace NetStorm.Core;

public sealed class MatchStats
{
    public float ElapsedSeconds { get; set; }

    public float StormPowerHarvested { get; set; }

    public int BridgesPlaced { get; set; }

    public int BridgesSevered { get; set; }

    public int CascadesCollapsed { get; set; }

    public int TurretsBuilt { get; set; }

    public int TurretsDestroyed { get; set; }

    public int ShotsBlockedBySunBlocker { get; set; }

    public int GolemsSummoned { get; set; }

    public int PriestsSacrificed { get; set; }

    public void Reset()
    {
        ElapsedSeconds = 0f;
        StormPowerHarvested = 0f;
        BridgesPlaced = 0;
        BridgesSevered = 0;
        CascadesCollapsed = 0;
        TurretsBuilt = 0;
        TurretsDestroyed = 0;
        ShotsBlockedBySunBlocker = 0;
        GolemsSummoned = 0;
        PriestsSacrificed = 0;
    }
}
