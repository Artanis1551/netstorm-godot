namespace NetStorm.Core;

public sealed class BridgeHand
{
    private static readonly BridgeShapeKind[] AllShapes = Enum.GetValues<BridgeShapeKind>();

    private readonly Random _rng;
    private readonly BridgeShapeKind[] _slots;

    public BridgeHand(int seed = 1337, int slotCount = 3)
    {
        ArgumentOutOfRangeException.ThrowIfNegativeOrZero(slotCount);

        _rng = new Random(seed);
        _slots = new BridgeShapeKind[slotCount];
        for (int i = 0; i < _slots.Length; i++)
        {
            _slots[i] = DrawRandomShape();
        }
    }

    public IReadOnlyList<BridgeShapeKind> Slots => _slots;

    public int SelectedSlot { get; private set; }

    public void SelectSlot(int index)
    {
        if (index < 0 || index >= _slots.Length)
        {
            throw new ArgumentOutOfRangeException(nameof(index), $"Slot index must be between 0 and {_slots.Length - 1}.");
        }

        SelectedSlot = index;
    }

    public BridgePiece GetActivePiece(int rotationTurns = 0) =>
        BridgePiece.Create(_slots[SelectedSlot]).Rotate90(rotationTurns);

    public BridgeShapeKind ConsumeSelectedAndDraw()
    {
        BridgeShapeKind next = DrawRandomShape();
        _slots[SelectedSlot] = next;
        return next;
    }

    private BridgeShapeKind DrawRandomShape() =>
        AllShapes[_rng.Next(AllShapes.Length)];
}
