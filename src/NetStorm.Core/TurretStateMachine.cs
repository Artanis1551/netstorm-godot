namespace NetStorm.Core;

public enum TurretKind
{
    Cannon,
    DiscThrower,
    SunTower,
    RainTower,
    WindTower,
    Crossbow,
    SunBlocker,
    ThunderCannon,
    Whirlibase,
    SunWorkshop,
    Altar,
}

public enum TurretState
{
    Idle,
    AcquiringTarget,
    Charging,
    Firing,
    Cooldown,
    Destroyed,
}

public readonly record struct TurretTickResult(TurretState State, bool DidFire);

public sealed class TurretStateMachine
{
    private float _timer;

    public TurretStateMachine(
        TurretKind kind,
        float chargeDuration = 0.6f,
        float cooldownDuration = 1.2f)
    {
        ArgumentOutOfRangeException.ThrowIfNegative(chargeDuration);
        ArgumentOutOfRangeException.ThrowIfNegative(cooldownDuration);

        Kind = kind;
        ChargeDuration = chargeDuration;
        CooldownDuration = cooldownDuration;
        State = TurretState.Idle;
    }

    public TurretKind Kind { get; }

    public float ChargeDuration { get; }

    public float CooldownDuration { get; }

    public TurretState State { get; private set; }

    public void Destroy()
    {
        State = TurretState.Destroyed;
        _timer = 0f;
    }

    public TurretTickResult Tick(float deltaSeconds, bool hasTargetInRange)
    {
        if (State == TurretState.Destroyed)
        {
            return new TurretTickResult(State, false);
        }

        float dt = MathF.Max(0f, deltaSeconds);

        switch (State)
        {
            case TurretState.Idle:
                if (hasTargetInRange)
                {
                    State = TurretState.AcquiringTarget;
                }
                return new TurretTickResult(State, false);

            case TurretState.AcquiringTarget:
                if (!hasTargetInRange)
                {
                    State = TurretState.Idle;
                    return new TurretTickResult(State, false);
                }

                State = TurretState.Charging;
                _timer = ChargeDuration;
                return new TurretTickResult(State, false);

            case TurretState.Charging:
                if (!hasTargetInRange)
                {
                    State = TurretState.Idle;
                    _timer = 0f;
                    return new TurretTickResult(State, false);
                }

                _timer -= dt;
                if (_timer <= 0f)
                {
                    State = TurretState.Firing;
                    return new TurretTickResult(State, true);
                }

                return new TurretTickResult(State, false);

            case TurretState.Firing:
                State = TurretState.Cooldown;
                _timer = CooldownDuration;
                return new TurretTickResult(State, false);

            case TurretState.Cooldown:
                _timer -= dt;
                if (_timer <= 0f)
                {
                    State = hasTargetInRange ? TurretState.AcquiringTarget : TurretState.Idle;
                    _timer = 0f;
                }
                return new TurretTickResult(State, false);

            default:
                return new TurretTickResult(State, false);
        }
    }
}
