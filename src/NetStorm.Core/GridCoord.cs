namespace NetStorm.Core;

public readonly record struct GridCoord(int X, int Y)
{
    public GridCoord Rotate90() => new(-Y, X);

    public GridCoord Rotate90(int quarterTurns)
    {
        int turns = ((quarterTurns % 4) + 4) % 4;
        return turns switch
        {
            0 => this,
            1 => new(-Y, X),
            2 => new(-X, -Y),
            _ => new(Y, -X),
        };
    }

    public IEnumerable<GridCoord> Neighbors4()
    {
        yield return new GridCoord(X + 1, Y);
        yield return new GridCoord(X - 1, Y);
        yield return new GridCoord(X, Y + 1);
        yield return new GridCoord(X, Y - 1);
    }

    public static GridCoord operator +(GridCoord a, GridCoord b) => new(a.X + b.X, a.Y + b.Y);

    public static GridCoord operator -(GridCoord a, GridCoord b) => new(a.X - b.X, a.Y - b.Y);

    public override string ToString() => $"({X}, {Y})";
}
