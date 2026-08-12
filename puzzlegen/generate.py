"""Three ways to generate a puzzle of a target difficulty. Two of them do not work.

The job: produce a board whose optimal solution is N moves, for an N you choose. Get
that wrong and every difficulty rating, star threshold and progression curve built on
top of it is wrong too — silently, because a mislabelled puzzle is still a playable
puzzle.

    reverse_random_walk   the obvious approach. Does not work.
    single_source_bfs     the obvious fix. Also does not work.
    multi_source_bfs      works.

Each returns candidate states. None of them is trusted: bench.py re-solves every
candidate with an independent BFS and files it by *that* number. That is the whole
discipline — the cheap part is making boards, the valuable part is throwing away the
ones that are not what they claim to be.
"""

from __future__ import annotations

import random
from collections import deque

from .board import Block, Board, State, state_key
from .moves import apply_move, is_solved, is_valid, legal_moves

# Retained candidates per depth. Keeping every qualifying state looks harmless and is
# not: on a wide board the frontier explodes and the process dies before producing a
# single usable level.
PER_DEPTH_CAP = 60


# --------------------------------------------------------------------------------------
# Building a random board that is already solved
# --------------------------------------------------------------------------------------

SHAPES = ((2, 1), (1, 2), (3, 1), (1, 3), (1, 1))


def random_solved(
    width: int, height: int, blockers: int, rng: random.Random
) -> tuple[Board, State] | None:
    """A random layout with the key already at the exit.

    Starting solved is what guarantees the board's connected component contains at
    least one win, so nothing generated here can be unsolvable. The only open question
    is how *hard* it turns out to be, which is what the three strategies disagree about.
    """
    exit_row = rng.randrange(height)
    blocks = [Block(2, 1)]
    state: list[tuple[int, int]] = [(width - 2, exit_row)]

    for _ in range(blockers):
        w, h = SHAPES[rng.randrange(len(SHAPES))]
        spots = [
            (x, y)
            for y in range(height - h + 1)
            for x in range(width - w + 1)
            if _fits(width, blocks, state, x, y, w, h)
        ]
        if not spots:
            continue
        blocks.append(Block(w, h))
        state.append(spots[rng.randrange(len(spots))])

    if len(blocks) < 2:
        return None
    board = Board(width, height, tuple(blocks), exit_row)
    frozen = tuple(state)
    # Built to be solved, but built by placement rather than by construction, so it is
    # checked rather than assumed.
    if not is_valid(board, frozen) or not is_solved(board, frozen):
        return None
    return board, frozen


def _fits(width, blocks, state, x, y, w, h) -> bool:
    for (bx, by), blk in zip(state, blocks):
        if x < bx + blk.w and bx < x + w and y < by + blk.h and by < y + h:
            return False
    return True


# --------------------------------------------------------------------------------------
# 1. Reverse random walk — does not work
# --------------------------------------------------------------------------------------

def reverse_random_walk(
    board: Board, solved: State, k: int, rng: random.Random
) -> State:
    """Walk back k random moves from a solved board and call it a k-move puzzle.

    This is the approach most people reach for first, and it is wrong because the move
    graph is **undirected**. Slide a block left, slide it back right, and you are where
    you started. The walk keeps undoing itself, so k is only an upper bound on the true
    distance — and in practice the distribution piles up hard against zero, with a large
    share of the output landing back on a solved state.

    Nothing about that failure is visible from inside the walk. It produces a board every
    time, and the board is playable. It is just not the difficulty you asked for.
    """
    state = solved
    for _ in range(k):
        moves = legal_moves(board, state)
        if not moves:
            break
        state = apply_move(state, moves[rng.randrange(len(moves))])
    return state


# --------------------------------------------------------------------------------------
# 2. Single-source BFS — also does not work
# --------------------------------------------------------------------------------------

def single_source_bfs(
    board: Board,
    solved: State,
    depth: int,
    limit: int = PER_DEPTH_CAP,
    state_cap: int = 40_000,
) -> list[State]:
    """Search outward from *the* solved state, harvest whatever sits at `depth`.

    Better than walking, and still wrong, for a reason that is easy to stare straight
    at without seeing: **a board has many solved states, not one.** The key on the exit
    with the blockers rearranged is also a win. So a state `depth` moves from the
    particular solved state you started from can be far fewer moves from a different
    one — and the player will find the shorter route every time.

    The result is a generator that systematically overstates difficulty.

    It also needs a state cap, which is easy to miss. Sweeping to depth 9 on a loose
    board reaches millions of states, so without one this does not merely give a wrong
    answer — it does not return. Measured while writing this package: the benchmark ran
    for over ten minutes on 40 boards before the cap was added, and under a minute after.
    """
    seen = {state_key(solved)}
    frontier = [solved]
    for _ in range(depth):
        nxt = []
        for state in frontier:
            for move in legal_moves(board, state):
                child = apply_move(state, move)
                key = state_key(child)
                if key in seen:
                    continue
                seen.add(key)
                nxt.append(child)
                if len(seen) > state_cap:
                    return nxt[:limit]
        frontier = nxt
        if not frontier:
            break
    return frontier[:limit]


# --------------------------------------------------------------------------------------
# 3. Multi-source BFS — works
# --------------------------------------------------------------------------------------

def multi_source_bfs(
    board: Board,
    solved: State,
    lo: int,
    hi: int,
    state_cap: int = 40_000,
) -> list[State]:
    """Measure distance against the whole goal *set*, not one arbitrary member of it.

    Three steps:

    1. Sweep outward from the layout, bounded, collecting every state that is solved.
    2. Seed a queue with all of those at distance zero.
    3. Breadth-first search outward from all of them at once.

    The depth at which a state is first reached is then its exact distance to the
    *nearest* win, which is the number the player actually experiences.

    Step 3 relies on moves being reversible, which makes the graph undirected and lets
    one backward sweep stand in for a forward solve from every state at once. That is
    also why it is fast: one sweep per board instead of one full search per candidate.

    Candidates are sampled round-robin across depths rather than taken in discovery
    order. Shallow depths are found first and are far more populous, so a plain
    first-N pool comes out entirely at `lo`.
    """
    goals = _collect_goals(board, solved, state_cap=state_cap)
    if not goals:  # None = component too large, [] = no goals found. Skip either way.
        return []

    distance = {state_key(g): 0 for g in goals}
    by_depth: dict[int, list[State]] = {}
    wave = goals
    depth = 0

    while wave and depth < hi:
        depth += 1
        nxt: list[State] = []
        for state in wave:
            for move in legal_moves(board, state):
                child = apply_move(state, move)
                key = state_key(child)
                if key in distance:
                    continue
                distance[key] = depth
                nxt.append(child)
                if lo <= depth <= hi:
                    bucket = by_depth.setdefault(depth, [])
                    if len(bucket) < PER_DEPTH_CAP:
                        bucket.append(child)
        wave = nxt
        if len(distance) > state_cap:
            break

    out: list[State] = []
    depths = sorted(by_depth)
    for i in range(PER_DEPTH_CAP):
        added = False
        for d in depths:
            if i < len(by_depth[d]):
                out.append(by_depth[d][i])
                added = True
        if not added:
            break
    return out


def _collect_goals(board: Board, solved: State, state_cap: int) -> list[State] | None:
    """*Every* solved state in the board's component, or None if the board is too big.

    ⚠️ This sweep must be **complete**, not bounded by a horizon. An incomplete goal set
    reintroduces exactly the bug that makes single-source BFS wrong: a candidate one move
    from an uncollected goal gets labelled with its distance to a collected one instead.
    Measured while writing this — with a horizon-bounded sweep, asking for a 4-to-9 band
    returned states whose true distance was 1, 2 and 3.

    Completeness is affordable only because the cap lets the sweep give up.

    ⚠️ The goal set is large, and that is not a bug in this function — it is the whole
    reason single-source BFS fails. `is_solved` constrains only the key, so *every*
    arrangement of the other blocks with the key at the exit is a goal. On a loose 6x6
    that is hundreds of thousands of states.

    Which means the sweep has to be able to give up. A board whose component explodes is
    too mobile to make an interesting puzzle anyway — everything on it is a couple of
    moves from a win — so exceeding the cap returns None and the caller skips the layout
    rather than spending minutes proving it is boring.

    Measured while writing this: on a 6x6 with 8 blockers, goal counts ranged from 204 to
    174,700 across six random layouts, and the sweep took 18 seconds. Denser boards have
    small components and are the ones worth keeping.
    """
    seen = {state_key(solved)}
    goals = [solved]
    frontier = deque([solved])
    while frontier:
        state = frontier.popleft()
        for move in legal_moves(board, state):
            child = apply_move(state, move)
            key = state_key(child)
            if key in seen:
                continue
            seen.add(key)
            if len(seen) > state_cap:
                return None
            if is_solved(board, child):
                goals.append(child)
            frontier.append(child)
    return goals
