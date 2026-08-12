"""Breadth-first solver. The number it returns is the ground truth everything else is
measured against.

BFS rather than a heuristic search, on purpose. If you use this count as a difficulty
rating or a par score, then an A*/IDA* run with an *inadmissible* heuristic returns a
plausible number that is silently too high — and a level whose "optimal" is one move
above the real optimum is one a player can never match. That bug does not throw, does
not log, and is invisible in review.

Use A* here only with a provably admissible heuristic, or when you want *a* solution
rather than *the shortest* one.
"""

from __future__ import annotations

from collections import deque
from enum import Enum

from .board import Board, State, state_key
from .moves import Move, apply_move, is_solved, legal_moves

# Generous for the small boards in this package, low enough that a pathological board
# cannot hang a generation run.
DEFAULT_STATE_CAP = 400_000


class Outcome(Enum):
    SOLVED = "solved"
    UNSOLVABLE = "unsolvable"
    """The full reachable state space was enumerated and contained no solution."""
    EXHAUSTED = "exhausted"
    """The state cap was hit first. Nothing is known either way."""


class Solution:
    __slots__ = ("outcome", "optimal", "path", "explored")

    def __init__(
        self,
        outcome: Outcome,
        optimal: int | None = None,
        path: tuple[Move, ...] = (),
        explored: int = 0,
    ) -> None:
        self.outcome = outcome
        self.optimal = optimal
        self.path = path
        self.explored = explored

    @property
    def solved(self) -> bool:
        return self.outcome is Outcome.SOLVED

    def __repr__(self) -> str:
        if self.solved:
            return f"<Solution solved in {self.optimal} moves, {self.explored} states>"
        return f"<Solution {self.outcome.value}, {self.explored} states>"


def solve(board: Board, start: State, state_cap: int = DEFAULT_STATE_CAP) -> Solution:
    """Fewest moves from `start` to any solved state, or proof that none exists.

    ⚠️ EXHAUSTED is not UNSOLVABLE. Collapsing them is a one-line simplification and a
    trap in both directions: it makes a generator discard good boards, and — worse — it
    lets a later caller read "we gave up" as "we proved it".
    """
    if is_solved(board, start):
        return Solution(Outcome.SOLVED, 0, (), 1)

    seen = {state_key(start)}
    frontier: deque[tuple[State, tuple[Move, ...]]] = deque([(start, ())])

    while frontier:
        if len(seen) > state_cap:
            return Solution(Outcome.EXHAUSTED, explored=len(seen))
        state, path = frontier.popleft()
        for move in legal_moves(board, state):
            child = apply_move(state, move)
            key = state_key(child)
            if key in seen:
                continue
            seen.add(key)
            if is_solved(board, child):
                return Solution(Outcome.SOLVED, len(path) + 1, path + (move,), len(seen))
            frontier.append((child, path + (move,)))

    return Solution(Outcome.UNSOLVABLE, explored=len(seen))


def true_distance(board: Board, start: State) -> int | None:
    """The optimal move count, or None if unsolved/unknown.

    Convenience for the benchmarks, which only ever want the number. Anything deciding
    whether to *ship* a board should call solve() and read the outcome, so that
    EXHAUSTED is not quietly treated as "no solution".
    """
    result = solve(board, start)
    return result.optimal if result.solved else None
