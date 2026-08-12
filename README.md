# Procedural puzzle generation with a difficulty you can trust

Three ways to generate a sliding-block puzzle whose solution is a known number of moves.
Two of them look right, produce playable puzzles, never raise an error, and are wrong.

The interesting part is not the algorithm that works. It is *how convincingly* the other
two fail.

```
$ python3 bench.py

6x6, 13 blockers, target band 4-9 moves, 40 layouts, seed 20260812

  reverse random walk      240 candidates | already solved  90.4% | below band   9.6% | IN BAND   0.0%
  single-source BFS        198 candidates | already solved  52.0% | below band  48.0% | IN BAND   0.0%
  multi-source BFS          36 candidates | already solved   0.0% | below band   0.0% | IN BAND 100.0%
```

No dependencies. Python 3.10+. Clone it and run that.

## The problem

You want a puzzle that takes exactly N moves to solve, because you are going to show the
player a par score, or build a difficulty curve, or award three stars for matching the
optimum. If N is wrong, all of that is wrong — quietly, because a mislabelled puzzle is
still a perfectly playable puzzle. Nothing crashes. Nobody reports it.

## 1. Reverse random walk — the obvious approach

Take a solved board, make N random moves backwards, ship it as an N-move puzzle.

It fails because **the move graph is undirected**. Slide a block left, slide it back
right, and you are exactly where you started. The walk keeps undoing itself, so N is only
an upper bound on the true distance.

In the run above, asking for a 9-move puzzle 240 times produced this distribution of
actual distances:

```
distance 0 : 217     ← the walk wandered back onto a solved board
distance 1 :  19
distance 2 :   4
```

Not one puzzle at the requested difficulty. **90% of them were already solved.**

## 2. Single-source BFS — the obvious fix

Stop walking, start searching: breadth-first from the solved state, harvest whatever sits
at depth N. Depth is a measurement rather than a hope, so this must be right.

It is not, and the reason is easy to look straight at without seeing.

**A board has many solved states, not one.** The key on the exit with the other blocks
rearranged is also a win. So "9 moves from *the* solved state" is not "9 moves from
victory" — it is 9 moves from one arbitrary member of a set that can contain hundreds of
thousands of states.

Above, 52% of what it produced was *already solved*: nine moves of shuffling blockers
while the key sat on the exit, arriving at a different win.

It also needs a state cap, which is easy to miss. Sweeping to depth 9 on a loose board
reaches millions of states, and without a cap the benchmark did not finish. Ten minutes
before the cap, under one after.

## 3. Multi-source BFS — what works

Measure distance against the whole goal *set*.

1. Enumerate the board's reachable states and collect **every** one that is solved.
2. Seed a queue with all of them at distance zero.
3. Breadth-first search outward from all of them at once.

The depth at which a state is first reached is now its exact distance to the *nearest*
win, which is the number the player experiences. 100% in band, and it is fast — one
backward sweep per board replaces one forward solve per candidate.

Two details that are not optional:

**The goal sweep must be complete, not horizon-bounded.** An incomplete goal set
reintroduces exactly the bug that makes single-source wrong: a candidate one move from an
uncollected goal gets labelled with its distance to a collected one. Bounding the sweep by
horizon while developing this returned "4-to-9 move" puzzles whose true distance was 1.

**Sample round-robin across depths.** Shallow depths are found first and are far more
populous, so taking the first N states gives you a pool entirely at the shallow end of
your band.

## The honest cost

Multi-source skipped **34 of 40** layouts, because their state space exceeded the cap.

That is the correct answer rather than a limitation. A board loose enough to have a
million reachable states has everything within a couple of moves of a win — there is no
9-move puzzle in it to find. Skipping is what the other two strategies fail to do: they
happily return a candidate from those boards and label it 9.

The strategy that is right is also the one that sometimes returns nothing.

## Verify it yourself

Nothing here trusts a generator's opinion of its own output. Every candidate in the
benchmark is re-solved by an independent BFS and filed under *that* number.

```bash
python3 bench.py                      # the table above
python3 bench.py --layouts 80 --hi 12 # bigger, slower, same shape
python3 -m pytest tests/              # the three failure modes, asserted
```

The tests assert that the two broken strategies are still broken. If a change makes them
start working, the suite fails — which is correct, because a demo whose broken examples
quietly stopped being broken teaches the opposite of what it claims.

## Layout

```
puzzlegen/board.py     the model: grid, rectangular blocks, one key, one exit
puzzlegen/moves.py     legal_moves / apply_move / is_solved
puzzlegen/solve.py     BFS solver — solved / unsolvable / exhausted
puzzlegen/generate.py  the three strategies
bench.py               runs all three on the same boards
```

`solve.py` distinguishes **unsolvable** from **exhausted** — proven to have no solution,
versus we gave up. Collapsing them is a one-line simplification and a trap in both
directions: it makes a generator discard good boards, and it lets a later caller read "we
gave up" as "we proved it".

## About this repository

This is a clean-room demonstration written to accompany
[an article about a level generator that shipped](https://cybiqon.in/lab/puzzle-generator-random-walk-doesnt-work),
where these same three approaches were tried in that order on a commercial puzzle game.

⚠️ **The percentages here are this demo's own, not that game's.** Different board model,
different numbers. What reproduces is the *shape* of each failure, which is the part that
transfers. The production numbers, the difficulty tuning and the quality filters that sit
on top of this are in the article; none of that game's code is in this repository.

MIT licensed. Issues and corrections welcome — particularly if you have measured
difficulty a different way, or found a case where the multi-source approach breaks down.
