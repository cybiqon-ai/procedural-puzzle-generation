#!/usr/bin/env python3
"""Run all three strategies on the same boards and print what they actually produced.

Every candidate is re-solved by an independent BFS. No strategy is believed about its
own output — which is the point, because two of the three are confidently wrong.

    python3 bench.py                 # default: 6x6, 13 blockers, band 4-9
    python3 bench.py --layouts 60    # more boards, slower, tighter numbers
"""

from __future__ import annotations

import argparse
import random
import time
from collections import Counter

from puzzlegen import (
    Outcome,
    multi_source_bfs,
    random_solved,
    reverse_random_walk,
    single_source_bfs,
    solve,
)


def band_report(name: str, distances: list[int | None], lo: int, hi: int) -> str:
    total = len(distances)
    if total == 0:
        return f"  {name:<22} no candidates produced"
    solved_already = sum(1 for d in distances if d == 0)
    below = sum(1 for d in distances if d is not None and 0 < d < lo)
    inside = sum(1 for d in distances if d is not None and lo <= d <= hi)
    unknown = sum(1 for d in distances if d is None)
    pct = lambda n: f"{100 * n / total:5.1f}%"
    return (
        f"  {name:<22} {total:>5} candidates | "
        f"already solved {pct(solved_already)} | "
        f"below band {pct(below)} | "
        f"IN BAND {pct(inside)} | "
        f"unknown {pct(unknown)}"
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--layouts", type=int, default=40)
    ap.add_argument("--width", type=int, default=6)
    ap.add_argument("--height", type=int, default=6)
    ap.add_argument("--blockers", type=int, default=13)
    ap.add_argument("--lo", type=int, default=4)
    ap.add_argument("--hi", type=int, default=9)
    ap.add_argument("--seed", type=int, default=20260812)
    args = ap.parse_args()

    lo, hi = args.lo, args.hi
    rng = random.Random(args.seed)

    walk: list[int | None] = []
    single: list[int | None] = []
    multi: list[int | None] = []
    skipped = 0
    layouts = 0

    started = time.time()
    for _ in range(args.layouts):
        made = random_solved(args.width, args.height, args.blockers, rng)
        if made is None:
            continue
        board, solved = made
        layouts += 1

        # 1. Walk back `hi` moves and call the result an `hi`-move puzzle.
        for _ in range(6):
            state = reverse_random_walk(board, solved, hi, rng)
            walk.append(_distance(board, state))

        # 2. Harvest at depth `hi` measured from the one solved state we happen to hold.
        for state in single_source_bfs(board, solved, hi)[:6]:
            single.append(_distance(board, state))

        # 3. Harvest from the whole goal set.
        found = multi_source_bfs(board, solved, lo, hi)
        if not found:
            skipped += 1
        for state in found[:6]:
            multi.append(_distance(board, state))

    elapsed = time.time() - started

    print(
        f"\n{args.width}x{args.height}, {args.blockers} blockers, "
        f"target band {lo}-{hi} moves, {layouts} layouts, seed {args.seed}\n"
    )
    print(band_report("reverse random walk", walk, lo, hi))
    print(band_report("single-source BFS", single, lo, hi))
    print(band_report("multi-source BFS", multi, lo, hi))
    print(
        f"\n  multi-source skipped {skipped}/{layouts} layouts whose state space exceeded"
        f" the cap.\n  Those boards are too mobile to hold a {lo}-move puzzle; skipping"
        f" them is the correct answer,\n  and it is why the strategy that is right is also"
        f" the one that returns nothing sometimes."
    )
    print(f"\n  {elapsed:.1f}s total.\n")

    shape = Counter(d for d in walk if d is not None)
    if shape:
        top = ", ".join(f"{d}:{n}" for d, n in sorted(shape.items())[:8])
        print(f"  Where the random walk actually landed (distance:count) — {top}\n")


def _distance(board, state) -> int | None:
    result = solve(board, state)
    # EXHAUSTED is reported as unknown rather than folded into "not solvable". The two
    # are different claims and only one of them is a proof.
    return result.optimal if result.outcome is Outcome.SOLVED else None


if __name__ == "__main__":
    main()
