namespace NetStorm.Core;

public enum TileKind
{
    Empty,
    Island,
    Bridge,
    Geyser,
    Structure,
    Temple,
}

public enum GeyserState
{
    None,
    Dormant,
    Active,
    Depleted,
}

public sealed record GridTile(
    TileKind Kind,
    int OwnerId = 0,
    GeyserState Geyser = GeyserState.None)
{
    public bool IsWalkable => Kind is TileKind.Island or TileKind.Bridge or TileKind.Geyser or TileKind.Temple;
}
