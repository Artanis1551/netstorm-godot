using NetStorm.Core;
using Xunit;

namespace NetStorm.Core.Tests;

public sealed class TurretStateMachineTests
{
    [Fact]
    public void Tick_FullCycle_AcquiresChargesFiresAndCoolsDown()
    {
        TurretStateMachine turret = new(TurretKind.Cannon, chargeDuration: 0.5f, cooldownDuration: 1.0f);

        Assert.Equal(TurretState.Idle, turret.State);
        Assert.Equal(new TurretTickResult(TurretState.AcquiringTarget, false), turret.Tick(0.1f, hasTargetInRange: true));
        Assert.Equal(new TurretTickResult(TurretState.Charging, false), turret.Tick(0.1f, hasTargetInRange: true));
        Assert.Equal(new TurretTickResult(TurretState.Charging, false), turret.Tick(0.2f, hasTargetInRange: true));
        Assert.Equal(new TurretTickResult(TurretState.Firing, true), turret.Tick(0.3f, hasTargetInRange: true));
        Assert.Equal(new TurretTickResult(TurretState.Cooldown, false), turret.Tick(0.1f, hasTargetInRange: true));
        Assert.Equal(new TurretTickResult(TurretState.Idle, false), turret.Tick(1.0f, hasTargetInRange: false));
    }

    [Fact]
    public void Tick_TargetLostWhileCharging_ReturnsToIdle()
    {
        TurretStateMachine turret = new(TurretKind.DiscThrower, chargeDuration: 1.0f, cooldownDuration: 1.0f);

        turret.Tick(0.1f, hasTargetInRange: true);
        turret.Tick(0.1f, hasTargetInRange: true);
        Assert.Equal(TurretState.Charging, turret.State);

        TurretTickResult result = turret.Tick(0.1f, hasTargetInRange: false);
        Assert.Equal(TurretState.Idle, result.State);
        Assert.False(result.DidFire);
    }

    [Fact]
    public void Destroy_LocksStateInDestroyed()
    {
        TurretStateMachine turret = new(TurretKind.SunTower);
        turret.Destroy();

        TurretTickResult result = turret.Tick(5.0f, hasTargetInRange: true);
        Assert.Equal(TurretState.Destroyed, result.State);
        Assert.False(result.DidFire);
    }
}
