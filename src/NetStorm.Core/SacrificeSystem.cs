namespace NetStorm.Core;

public enum PriestState
{
    Active,
    Stunned,
    Carried,
    OnAltar,
    Sacrificed,
}

public sealed class SacrificeRitual
{
    public static readonly string[] SacrificeRuneNames = ["Sun", "Wind", "Rain", "Thunder", "Storm"];

    private float _runeElapsed;

    public SacrificeRitual(
        HighPriestUnit targetPriest,
        int initiatorOwnerId,
        GridCoord altarCoord,
        float secondsPerRune = 1.2f)
    {
        ArgumentNullException.ThrowIfNull(targetPriest);
        ArgumentOutOfRangeException.ThrowIfNegativeOrZero(secondsPerRune);

        TargetPriest = targetPriest;
        InitiatorOwnerId = initiatorOwnerId;
        AltarCoord = altarCoord;
        SecondsPerRune = secondsPerRune;
    }

    public HighPriestUnit TargetPriest { get; }

    public int InitiatorOwnerId { get; }

    public GridCoord AltarCoord { get; }

    public float SecondsPerRune { get; }

    public int LitRunes { get; private set; }

    public float RuneProgress { get; private set; }

    public float OverallProgress => IsComplete
        ? 1f
        : Math.Clamp((LitRunes + RuneProgress) / SacrificeRuneNames.Length, 0f, 1f);

    public bool IsComplete { get; private set; }

    public string CurrentRuneName => LitRunes < SacrificeRuneNames.Length
        ? SacrificeRuneNames[LitRunes]
        : SacrificeRuneNames[^1];

    public bool Tick(float deltaSeconds)
    {
        if (IsComplete)
        {
            return false;
        }

        float dt = MathF.Max(0f, deltaSeconds);
        _runeElapsed += dt;

        while (_runeElapsed >= SecondsPerRune && LitRunes < SacrificeRuneNames.Length)
        {
            _runeElapsed -= SecondsPerRune;
            LitRunes++;
        }

        if (LitRunes >= SacrificeRuneNames.Length)
        {
            LitRunes = SacrificeRuneNames.Length;
            RuneProgress = 1f;
            IsComplete = true;
            TargetPriest.CompleteSacrifice();
            return true;
        }

        RuneProgress = Math.Clamp(_runeElapsed / SecondsPerRune, 0f, 1f);
        return false;
    }
}
