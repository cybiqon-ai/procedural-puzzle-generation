"""The smallest sliding-block model that still shows the interesting failures.

A board is a rectangular grid holding axis-aligned blocks. Block 0 is the *key*, a
2x1 horizontal domino. The puzzle is solved when the key's right edge touches the
right wall on the exit row.

Two properties of this model are load-bearing, and everything in generate.py depends
on them:

1. **Moves are reversible.** Slide a block left, slide it back right, and the board is
   exactly as it was. That makes the state graph undirected, which is why a reverse
   random walk fails to produce a puzzle of known difficulty.

2. **There are many solved states, not one.** The key on the exit with the blockers
   arranged differently is still solved. That is why breadth-first search from a single
   goal measures the wrong distance.

Both fall out of the model for free. You do not need special block types, and this
package deliberately has none.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Block:
    """A rectangle. Its shape decides which way it may slide."""

    w: int
    h: int

    @property
    def horizontal(self) -> bool:
        # Wider than tall slides left/right; taller than wide slides up/down; a square
        # slides both ways. Shape-implies-axis is the genre convention, and it means a
        # player can tell what a block does by looking at it.
        return self.w >= self.h

    @property
    def vertical(self) -> bool:
        return self.h >= self.w


@dataclass(frozen=True)
class Board:
    """Everything that does not change while the puzzle is being solved."""

    width: int
    height: int
    blocks: tuple[Block, ...]
    exit_row: int

    KEY = 0  # block 0 is always the key

    def __post_init__(self) -> None:
        if not self.blocks:
            raise ValueError("a board needs at least the key")
        key = self.blocks[self.KEY]
        if (key.w, key.h) != (2, 1):
            raise ValueError(f"block 0 must be the 2x1 key, got {key.w}x{key.h}")
        if not 0 <= self.exit_row < self.height:
            raise ValueError(f"exit_row {self.exit_row} outside 0..{self.height - 1}")


# A position is (x, y) of a block's top-left cell. A State is one per block.
State = tuple[tuple[int, int], ...]


def state_key(state: State) -> bytes:
    """Hashable identity for a visited set.

    Coordinates are small non-negative integers, so packing them into bytes gives a
    cheap key with correct equality and no custom hash. Kept as a named function
    because the moment a model grows a field that is part of a state's identity — a
    one-use block that has been used, say — it must be added *here*, and leaving such
    a field out is the classic way to make a solver report an optimal it cannot reach.
    """
    return bytes(v for xy in state for v in xy)
