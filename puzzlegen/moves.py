"""Board rules: what occupies which cell, which slides are legal, and when it is solved.

Every function here is a pure function of (board, state). Nothing is cached between
calls, which is what lets the solver treat move generation as a cheap expansion step.
"""

from __future__ import annotations

from .board import Board, State

# A move is a whole drag: (block index, dx, dy). Sliding three cells left is ONE move
# of distance 3, not three moves of distance 1.
#
# This matters more than it looks. Difficulty is counted in these units, so if a
# generator counts drags and a UI counts cells, every difficulty number is wrong by a
# factor that varies per board.
Move = tuple[int, int, int]


def occupancy(board: Board, state: State) -> list[int]:
    """Cell -> occupying block index + 1, with 0 meaning empty.

    The +1 offset avoids a -1 sentinel and keeps the grid a flat list of small ints,
    which matters because the solver builds one of these per expanded state.
    """
    grid = [0] * (board.width * board.height)
    for i, ((x0, y0), blk) in enumerate(zip(state, board.blocks)):
        for y in range(y0, y0 + blk.h):
            row = y * board.width
            for x in range(x0, x0 + blk.w):
                grid[row + x] = i + 1
    return grid


def _free(grid: list[int], board: Board, x: int, y: int, self_index: int) -> bool:
    cell = grid[y * board.width + x]
    return cell == 0 or cell == self_index + 1


def legal_moves(board: Board, state: State) -> list[Move]:
    """Every legal slide from this state.

    Both the one-cell and the three-cell slide are generated for the same block,
    because stopping short is a legitimate and frequently necessary choice.
    """
    grid = occupancy(board, state)
    moves: list[Move] = []

    for i, ((x0, y0), blk) in enumerate(zip(state, board.blocks)):
        if blk.horizontal:
            for d in range(1, board.width):
                x = x0 - d
                if x < 0 or not all(_free(grid, board, x, y0 + dy, i) for dy in range(blk.h)):
                    break
                moves.append((i, -d, 0))
            for d in range(1, board.width):
                x = x0 + blk.w - 1 + d
                if x >= board.width or not all(
                    _free(grid, board, x, y0 + dy, i) for dy in range(blk.h)
                ):
                    break
                moves.append((i, d, 0))

        if blk.vertical:
            for d in range(1, board.height):
                y = y0 - d
                if y < 0 or not all(_free(grid, board, x0 + dx, y, i) for dx in range(blk.w)):
                    break
                moves.append((i, 0, -d))
            for d in range(1, board.height):
                y = y0 + blk.h - 1 + d
                if y >= board.height or not all(
                    _free(grid, board, x0 + dx, y, i) for dx in range(blk.w)
                ):
                    break
                moves.append((i, 0, d))

    return moves


def apply_move(state: State, move: Move) -> State:
    """The state reached by playing `move`. Assumes it came from legal_moves."""
    i, dx, dy = move
    x, y = state[i]
    return state[:i] + ((x + dx, y + dy),) + state[i + 1 :]


def is_solved(board: Board, state: State) -> bool:
    """The key's right edge is against the right wall, on the exit row.

    Note what this does NOT constrain: where any other block sits. That is deliberate
    and it is the crux of the whole package — a single board has *many* solved states,
    so "distance from the solved state" is not a well-defined quantity.
    """
    (x, y) = state[Board.KEY]
    key = board.blocks[Board.KEY]
    return y == board.exit_row and x + key.w == board.width


def is_valid(board: Board, state: State) -> bool:
    """No block off-grid, no two blocks overlapping. Used to check generated layouts."""
    seen: set[int] = set()
    for (x0, y0), blk in zip(state, board.blocks):
        if x0 < 0 or y0 < 0 or x0 + blk.w > board.width or y0 + blk.h > board.height:
            return False
        for y in range(y0, y0 + blk.h):
            for x in range(x0, x0 + blk.w):
                cell = y * board.width + x
                if cell in seen:
                    return False
                seen.add(cell)
    return True
