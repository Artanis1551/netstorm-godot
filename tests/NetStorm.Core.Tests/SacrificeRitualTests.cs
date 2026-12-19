using NetStorm.Core;
using Xunit;

namespace NetStorm.Core.Tests;

public sealed class SacrificeRitualTests
{
    [Fact]
    public void HighPriestLifecycle_DamageStunCarryAltarAndFiveRuneSacrifice_Succeeds()
    {
        IslandGrid grid = IslandGrid.CreateStarterMap();
        HighPriestUnit enemyPriest = new(id: 2, ownerId: 2, startPosition: new GridCoord(5, 1));
        GridCoord altarCoord = new(-3, 1);

        Assert.Equal(120f, enemyPriest.MaxHp);
        Assert.Equal(120f, enemyPriest.CurrentHp);
        Assert.Equal(PriestState.Active, enemyPriest.State);
        Assert.Null(enemyPriest.CarriedByUnitId);

        // Partial damage leaves priest active
        enemyPriest.ApplyDamage(70f);
        Assert.Equal(50f, enemyPriest.CurrentHp);
        Assert.Equal(PriestState.Active, enemyPriest.State);

        // Fatal damage stuns priest and prevents consecration
        enemyPriest.ApplyDamage(100f);
        Assert.Equal(0f, enemyPriest.CurrentHp);
        Assert.Equal(PriestState.Stunned, enemyPriest.State);
        enemyPriest.Position = new GridCoord(0, -3);
        Assert.False(enemyPriest.TryConsecrateAtCurrentTile(grid));

        // Golem carries priest to Player 1's Altar
        enemyPriest.BeginCarry(carrierUnitId: 42);
        Assert.Equal(PriestState.Carried, enemyPriest.State);
        Assert.Equal(42, enemyPriest.CarriedByUnitId);

        enemyPriest.PlaceOnAltar(altarCoord);
        Assert.Equal(PriestState.OnAltar, enemyPriest.State);
        Assert.Equal(altarCoord, enemyPriest.Position);
        Assert.Null(enemyPriest.CarriedByUnitId);

        // 5-Rune Sacrifice Ritual
        SacrificeRitual ritual = new(enemyPriest, initiatorOwnerId: 1, altarCoord, secondsPerRune: 1.0f);
        Assert.Equal(["Sun", "Wind", "Rain", "Thunder", "Storm"], SacrificeRitual.SacrificeRuneNames);
        Assert.Equal(0, ritual.LitRunes);
        Assert.Equal("Sun", ritual.CurrentRuneName);
        Assert.False(ritual.IsComplete);

        Assert.False(ritual.Tick(0.5f));
        Assert.Equal(0, ritual.LitRunes);
        Assert.Equal(0.5f, ritual.RuneProgress, 3);
        Assert.Equal(0.1f, ritual.OverallProgress, 3);

        Assert.False(ritual.Tick(0.5f)); // Rune 1 ("Sun") lit -> now on "Wind"
        Assert.Equal(1, ritual.LitRunes);
        Assert.Equal("Wind", ritual.CurrentRuneName);

        Assert.False(ritual.Tick(1.0f)); // Rune 2 ("Wind") lit -> now on "Rain"
        Assert.Equal(2, ritual.LitRunes);
        Assert.Equal("Rain", ritual.CurrentRuneName);

        Assert.False(ritual.Tick(1.0f)); // Rune 3 ("Rain") lit -> now on "Thunder"
        Assert.Equal(3, ritual.LitRunes);
        Assert.Equal("Thunder", ritual.CurrentRuneName);

        Assert.False(ritual.Tick(1.0f)); // Rune 4 ("Thunder") lit -> now on "Storm"
        Assert.Equal(4, ritual.LitRunes);
        Assert.Equal("Storm", ritual.CurrentRuneName);

        // Final tick completes 5th rune ("Storm") and sacrifices priest
        Assert.True(ritual.Tick(1.0f));
        Assert.Equal(5, ritual.LitRunes);
        Assert.True(ritual.IsComplete);
        Assert.Equal(1f, ritual.OverallProgress, 3);
        Assert.Equal(PriestState.Sacrificed, enemyPriest.State);

        // Subsequent ticks return false
        Assert.False(ritual.Tick(1.0f));
    }
}
