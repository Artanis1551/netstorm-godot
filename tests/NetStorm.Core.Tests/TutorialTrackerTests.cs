using NetStorm.Core;
using Xunit;

namespace NetStorm.Core.Tests;

public sealed class TutorialTrackerTests
{
    [Fact]
    public void Mission1_ProgressesSequentiallyThroughAllSixSteps()
    {
        TutorialTracker tracker = TutorialTracker.CreateForMission(1);

        Assert.True(tracker.IsActive);
        Assert.False(tracker.IsCompleted);
        Assert.False(tracker.IsSkipped);
        Assert.Equal(6, tracker.TotalCount);
        Assert.Equal(0, tracker.CompletedCount);
        Assert.Equal(0, tracker.CurrentStepIndex);
        Assert.Equal("Survey Nimbus", tracker.CurrentStep?.Title);

        TutorialEvent[] expectedOrder =
        [
            TutorialEvent.CameraMovedOrCentered,
            TutorialEvent.BridgeRotated,
            TutorialEvent.BridgePlaced,
            TutorialEvent.GeyserConsecrated,
            TutorialEvent.TurretBuilt,
            TutorialEvent.StormPowerGoalReached,
        ];

        for (int i = 0; i < expectedOrder.Length; i++)
        {
            Assert.Equal(i, tracker.CurrentStep?.Index);
            Assert.Equal(expectedOrder[i], tracker.CurrentStep?.RequiredEvent);

            bool advanced = tracker.RecordEvent(expectedOrder[i]);

            Assert.True(advanced);
            Assert.Equal(i + 1, tracker.CurrentStepIndex);
            Assert.Equal(i + 1, tracker.CompletedCount);
        }

        Assert.True(tracker.IsCompleted);
        Assert.False(tracker.IsActive);
        Assert.Null(tracker.CurrentStep);
        Assert.False(tracker.RecordEvent(TutorialEvent.CameraMovedOrCentered));
    }

    [Fact]
    public void Mission2_ProgressesSequentiallyThroughAllFiveSteps()
    {
        TutorialTracker tracker = TutorialTracker.CreateForMission(2);

        Assert.True(tracker.IsActive);
        Assert.False(tracker.IsCompleted);
        Assert.Equal(5, tracker.TotalCount);
        Assert.Equal(0, tracker.CompletedCount);
        Assert.Equal("Summon a Stone Golem", tracker.CurrentStep?.Title);

        TutorialEvent[] expectedOrder =
        [
            TutorialEvent.GolemSummoned,
            TutorialEvent.AltarBuilt,
            TutorialEvent.BridgePlaced,
            TutorialEvent.EnemyPriestStunned,
            TutorialEvent.SacrificeCompleted,
        ];

        for (int i = 0; i < expectedOrder.Length; i++)
        {
            Assert.Equal(i, tracker.CurrentStep?.Index);
            Assert.Equal(expectedOrder[i], tracker.CurrentStep?.RequiredEvent);

            bool advanced = tracker.RecordEvent(expectedOrder[i]);

            Assert.True(advanced);
            Assert.Equal(i + 1, tracker.CurrentStepIndex);
            Assert.Equal(i + 1, tracker.CompletedCount);
        }

        Assert.True(tracker.IsCompleted);
        Assert.False(tracker.IsActive);
        Assert.Null(tracker.CurrentStep);
    }

    [Fact]
    public void OutOfOrderEarlyAction_AutoAdvancesPastCompletedSteps()
    {
        TutorialTracker tracker = TutorialTracker.CreateForMission(1);

        Assert.True(tracker.RecordEvent(TutorialEvent.CameraMovedOrCentered));
        Assert.Equal(1, tracker.CurrentStepIndex);
        Assert.Equal(TutorialEvent.BridgeRotated, tracker.CurrentStep?.RequiredEvent);

        // Place bridge before rotating: does not advance yet
        Assert.False(tracker.RecordEvent(TutorialEvent.BridgePlaced));
        Assert.Equal(1, tracker.CurrentStepIndex);

        // Rotating now satisfies step 1 and auto-advances past already-observed step 2
        Assert.True(tracker.RecordEvent(TutorialEvent.BridgeRotated));
        Assert.Equal(3, tracker.CurrentStepIndex);
        Assert.Equal(3, tracker.CompletedCount);
        Assert.Equal(TutorialEvent.GeyserConsecrated, tracker.CurrentStep?.RequiredEvent);
    }

    [Fact]
    public void Skip_DeactivatesTrackerAndIgnoresSubsequentEvents()
    {
        TutorialTracker tracker = TutorialTracker.CreateForMission(1);
        Assert.True(tracker.IsActive);

        tracker.Skip();

        Assert.True(tracker.IsSkipped);
        Assert.False(tracker.IsActive);
        Assert.False(tracker.IsCompleted);
        Assert.Null(tracker.CurrentStep);
        Assert.Equal(0, tracker.CurrentStepIndex);

        Assert.False(tracker.RecordEvent(TutorialEvent.CameraMovedOrCentered));
        Assert.Equal(0, tracker.CurrentStepIndex);
        Assert.False(tracker.IsActive);
    }

    [Theory]
    [InlineData(0)]
    [InlineData(3)]
    [InlineData(99)]
    public void NonTutorialMission_ReturnsInactiveEmptyTracker(int missionId)
    {
        TutorialTracker tracker = TutorialTracker.CreateForMission(missionId);

        Assert.False(tracker.IsActive);
        Assert.False(tracker.IsCompleted);
        Assert.False(tracker.IsSkipped);
        Assert.Equal(0, tracker.TotalCount);
        Assert.Equal(0, tracker.CompletedCount);
        Assert.Null(tracker.CurrentStep);
        Assert.False(tracker.RecordEvent(TutorialEvent.CameraMovedOrCentered));
    }
}
