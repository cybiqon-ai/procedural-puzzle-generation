"""The three failure modes, asserted rather than described.

If a change makes `reverse_random_walk` or `single_source_bfs` start working, these
tests fail — which is correct. They are here to pin down *why* those approaches are
wrong, and a demo whose broken examples quietly stopped being broken would teach the
opposite of what it claims.
"""

from __future__ import annotations

import random

from puzzlegen import (
    Block,
    Board,
    Outcome,
    apply_move,
    is_solved,
    legal_moves,
    multi_source_bfs,
    random_solved,
    reverse_random_walk,
    single_source_bfs,
    solve,
    true_distance,
)
from puzzlegen.generate import _collect_goals

BAND = (4, 9)
CONFIG = dict(width=6, height=6, blockers=13)


def _layouts(n: int, seed: int):
    rng = random.Random(seed)
    out = []
    while len(out) < n:
        made = random_solved(rng=rng, **CONFIG)
        if made:
            out.append((made[0], made[1], rng))
    return out


# ── the model ────────────────────────────────────────────────────────────────────────

def test_moves_are_reversible():
    """The property the whole package depends on. If this breaks, so does everything."""
    board, solved, rng = _layouts(1, 1)[0]
    for move in legal_moves(board, solved)[:20]:
        i, dx, dy = move
        there = apply_move(solved, move)
        back = apply_move(there, (i, -dx, -dy))
        assert back == solved


def test_a_board_has_many_solved_states():
    """The reason single-source BFS is wrong. Not an edge case — the normal case."""
    board, solved, _ = _layouts(1, 2)[0]
    goals = _collect_goals(board, solved, state_cap=40_000)
    assert goals is None or len(goals) > 1, "expected more than one winning arrangement"


# ── 1. reverse random walk ───────────────────────────────────────────────────────────

def test_random_walk_does_not_produce_the_requested_difficulty():
    """Walk back N moves and the result is almost never N moves from solved."""
    asked = 9
    got = []
    for board, solved, rng in _layouts(6, 3):
        for _ in range(5):
            got.append(true_distance(board, reverse_random_walk(board, solved, asked, rng)))

    exact = sum(1 for d in got if d == asked)
    assert exact / len(got) < 0.15, f"walk hit the target too often: {exact}/{len(got)}"

    # And a meaningful share land back on a solved board — the walk undid itself entirely.
    assert any(d == 0 for d in got), "expected some walks to return to a solved state"


# ── 2. single-source BFS ─────────────────────────────────────────────────────────────

def test_single_source_bfs_overstates_difficulty():
    """Depth from one goal is not distance to the nearest goal."""
    depth = 9
    overstated = total = 0
    for board, solved, _ in _layouts(6, 4):
        for state in single_source_bfs(board, solved, depth)[:8]:
            d = true_distance(board, state)
            if d is None:
                continue
            total += 1
            if d < depth:
                overstated += 1
    assert total, "no candidates produced"
    assert overstated / total > 0.5, (
        f"expected most candidates to be closer than claimed, got {overstated}/{total}"
    )


# ── 3. multi-source BFS ──────────────────────────────────────────────────────────────

def test_multi_source_bfs_lands_in_band():
    """The one that works. Every candidate's true distance must be inside the band."""
    lo, hi = BAND
    checked = 0
    for board, solved, _ in _layouts(10, 5):
        for state in multi_source_bfs(board, solved, lo, hi)[:8]:
            d = true_distance(board, state)
            assert d is not None, "candidate was not solvable"
            assert lo <= d <= hi, f"candidate at true distance {d}, band is {lo}-{hi}"
            checked += 1
    assert checked, "no candidates produced at all"


def test_multi_source_never_returns_a_solved_board():
    lo, hi = BAND
    for board, solved, _ in _layouts(8, 6):
        for state in multi_source_bfs(board, solved, lo, hi):
            assert not is_solved(board, state)


# ── the solver ───────────────────────────────────────────────────────────────────────

def test_exhausted_is_not_unsolvable():
    """A cap that is hit proves nothing, and must not be reported as a proof.

    The start comes from multi_source_bfs rather than a random walk, because the search
    has to be *deep* for a cap to bite. Two earlier versions of this test used a walk and
    asserted nothing: the boards it produced were solvable in one move and three states,
    so the cap was never reached and the solver returned SOLVED both times.
    """
    lo, hi = BAND
    deep = None
    # Seed pinned: only ~1 layout in 6 survives the state cap (see the benchmark), so
    # searching from an arbitrary seed finds nothing and the test asserts nothing.
    for board, solved, _ in _layouts(14, 11):
        found = multi_source_bfs(board, solved, lo, hi)
        if found:
            deep = (board, found[0])
            break
    assert deep, "no deep board produced"
    board, state = deep
    assert not is_solved(board, state)

    result = solve(board, state, state_cap=10)
    assert result.outcome is Outcome.EXHAUSTED
    assert result.optimal is None
    assert not result.solved

    # Same board, no cap: it is in fact solvable. So EXHAUSTED above meant "we gave up",
    # and reporting it as UNSOLVABLE would have been a false claim about the board.
    assert solve(board, state).solved


def test_solver_path_actually_solves():
    """The returned move sequence is replayed and must reach a solved state."""
    lo, hi = BAND
    replayed = 0
    for board, solved, _ in _layouts(6, 8):
        for state in multi_source_bfs(board, solved, lo, hi)[:4]:
            result = solve(board, state)
            assert result.solved
            cur = state
            for move in result.path:
                cur = apply_move(cur, move)
            assert is_solved(board, cur)
            assert len(result.path) == result.optimal
            replayed += 1
    assert replayed, "nothing was replayed"


def test_unsolvable_board_is_proven_not_guessed():
    """A key walled in by immovable geometry: fully enumerated, no solution."""
    board = Board(
        width=4,
        height=2,
        blocks=(Block(2, 1), Block(1, 2), Block(1, 2)),
        exit_row=0,
    )
    state = ((0, 0), (2, 0), (3, 0))
    result = solve(board, state)
    assert result.outcome is Outcome.UNSOLVABLE
