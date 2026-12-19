namespace NetStorm.Core;

public enum TutorialEvent
{
    CameraMovedOrCentered,
    BridgeRotated,
    BridgePlaced,
    GeyserConsecrated,
    TurretBuilt,
    StormPowerGoalReached,
    GolemSummoned,
    AltarBuilt,
    EnemyPriestStunned,
    SacrificeCompleted,
}

public sealed record TutorialStep(
    int Index,
    string Title,
    string Instruction,
    string HintKey,
    TutorialEvent RequiredEvent);

/// <summary>
/// Tracks sequential interactive tutorial progression for Nimbian War College missions.
/// </summary>
public sealed class TutorialTracker
{
    private readonly HashSet<TutorialEvent> _observed = [];

    private TutorialTracker(IReadOnlyList<TutorialStep> steps)
    {
        Steps = steps;
    }

    public IReadOnlyList<TutorialStep> Steps { get; }

    public int CurrentStepIndex { get; private set; }

    public bool IsActive => !IsSkipped && !IsCompleted && Steps.Count > 0;

    public bool IsCompleted => Steps.Count > 0 && CurrentStepIndex >= Steps.Count;

    public bool IsSkipped { get; private set; }

    public TutorialStep? CurrentStep => IsActive ? Steps[CurrentStepIndex] : null;

    public int CompletedCount => Math.Min(CurrentStepIndex, Steps.Count);

    public int TotalCount => Steps.Count;

    public static TutorialTracker CreateForMission(int missionId) => missionId switch
    {
        1 => new TutorialTracker(CreateMission1Steps()),
        2 => new TutorialTracker(CreateMission2Steps()),
        _ => new TutorialTracker([]),
    };

    public bool RecordEvent(TutorialEvent ev)
    {
        _observed.Add(ev);
        if (!IsActive)
        {
            return false;
        }

        int previousStep = CurrentStepIndex;
        while (CurrentStepIndex < Steps.Count && _observed.Contains(Steps[CurrentStepIndex].RequiredEvent))
        {
            CurrentStepIndex++;
        }

        return CurrentStepIndex > previousStep;
    }

    public void Skip()
    {
        IsSkipped = true;
    }

    private static TutorialStep[] CreateMission1Steps() =>
    [
        new TutorialStep(
            Index: 0,
            Title: "Survey Nimbus",
            Instruction: "Pan across your floating sanctuary with WASD/Arrow keys, or press F4 to snap back to your Temple.",
            HintKey: "WASD / F4",
            RequiredEvent: TutorialEvent.CameraMovedOrCentered),
        new TutorialStep(
            Index: 1,
            Title: "Rotate Your Bridge",
            Instruction: "Press R or Right-Click to rotate your active Tetris bridge segment 90°.",
            HintKey: "R / RMB",
            RequiredEvent: TutorialEvent.BridgeRotated),
        new TutorialStep(
            Index: 2,
            Title: "Bridge the Gap",
            Instruction: "Align the green ghost to your island edge and Left-Click to weave a bridge toward the central geyser.",
            HintKey: "B + LMB",
            RequiredEvent: TutorialEvent.BridgePlaced),
        new TutorialStep(
            Index: 3,
            Title: "Consecrate a Geyser",
            Instruction: "Press P to command your High Priest, then Left-Click a connected dormant geyser to awaken its Storm Power.",
            HintKey: "P + LMB",
            RequiredEvent: TutorialEvent.GeyserConsecrated),
        new TutorialStep(
            Index: 4,
            Title: "Raise a Defense",
            Instruction: "Press T for Build mode, choose a Cannon or Disc Thrower, and Left-Click an open friendly tile.",
            HintKey: "T + LMB",
            RequiredEvent: TutorialEvent.TurretBuilt),
        new TutorialStep(
            Index: 5,
            Title: "Harvest 400 Storm Power",
            Instruction: "Let your Golem and awakened geyser fill your coffers to 400 Storm Power to graduate Lesson 1.",
            HintKey: "400 SP",
            RequiredEvent: TutorialEvent.StormPowerGoalReached),
    ];

    private static TutorialStep[] CreateMission2Steps() =>
    [
        new TutorialStep(
            Index: 0,
            Title: "Summon a Stone Golem",
            Instruction: "Press G (35 SP) to summon a Golem to harvest Storm Power and carry stunned Priests.",
            HintKey: "G",
            RequiredEvent: TutorialEvent.GolemSummoned),
        new TutorialStep(
            Index: 1,
            Title: "Build a Sacrificial Altar",
            Instruction: "Press T, select Altar (80 SP), and place it on your island to channel the Furies.",
            HintKey: "T -> Altar",
            RequiredEvent: TutorialEvent.AltarBuilt),
        new TutorialStep(
            Index: 2,
            Title: "Bridge Toward the Rival",
            Instruction: "Weave bridges across the abyss to bring the rival island within turret firing range.",
            HintKey: "B + LMB",
            RequiredEvent: TutorialEvent.BridgePlaced),
        new TutorialStep(
            Index: 3,
            Title: "Stun the Rival High Priest",
            Instruction: "Deploy turrets near the enemy island to stun their High Priest; your Golem will march out to capture them.",
            HintKey: "T + Combat",
            RequiredEvent: TutorialEvent.EnemyPriestStunned),
        new TutorialStep(
            Index: 4,
            Title: "Complete the 5-Rune Sacrifice",
            Instruction: "Watch all 5 Fury runes (Sun, Wind, Rain, Thunder, Storm) ignite to claim victory and graduate Lesson 2.",
            HintKey: "Altar Ritual",
            RequiredEvent: TutorialEvent.SacrificeCompleted),
    ];
}
