namespace NetStorm.Core;

public sealed class StormEconomy
{
    public const float DefaultStartingPower = 250f;
    public const float DefaultPowerPerGeyserPerSecond = 12f;

    private readonly Dictionary<int, float> _powerByOwner = new();

    public StormEconomy(
        float startingPower = DefaultStartingPower,
        float powerPerGeyserPerSecond = DefaultPowerPerGeyserPerSecond)
    {
        StartingPower = startingPower;
        PowerPerGeyserPerSecond = powerPerGeyserPerSecond;
    }

    public float StartingPower { get; }

    public float PowerPerGeyserPerSecond { get; }

    public float GetPower(int ownerId) =>
        _powerByOwner.TryGetValue(ownerId, out float power) ? power : StartingPower;

    public void AddPower(int ownerId, float amount)
    {
        if (amount < 0f)
        {
            throw new ArgumentOutOfRangeException(nameof(amount), "Amount cannot be negative.");
        }

        _powerByOwner[ownerId] = GetPower(ownerId) + amount;
    }

    public bool CanAfford(int ownerId, int cost) => GetPower(ownerId) >= cost;

    public bool TrySpend(int ownerId, int cost)
    {
        if (cost < 0)
        {
            throw new ArgumentOutOfRangeException(nameof(cost), "Cost cannot be negative.");
        }

        float current = GetPower(ownerId);
        if (current < cost)
        {
            return false;
        }

        _powerByOwner[ownerId] = current - cost;
        return true;
    }

    public void Tick(IslandGrid grid, float deltaSeconds)
    {
        ArgumentNullException.ThrowIfNull(grid);
        if (deltaSeconds <= 0f)
        {
            return;
        }

        foreach (GridTile tile in grid.Tiles.Values)
        {
            if (tile.Kind == TileKind.Geyser &&
                tile.Geyser == GeyserState.Active &&
                tile.OwnerId > 0)
            {
                AddPower(tile.OwnerId, PowerPerGeyserPerSecond * deltaSeconds);
            }
        }
    }
}
