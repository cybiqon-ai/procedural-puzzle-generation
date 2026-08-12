"""Procedural generation of sliding-block puzzles with a known, verified difficulty."""

from .board import Block, Board, State
from .generate import multi_source_bfs, random_solved, reverse_random_walk, single_source_bfs
from .moves import apply_move, is_solved, legal_moves
from .solve import Outcome, solve, true_distance

__all__ = [
    "Block", "Board", "State",
    "legal_moves", "apply_move", "is_solved",
    "Outcome", "solve", "true_distance",
    "random_solved", "reverse_random_walk", "single_source_bfs", "multi_source_bfs",
]
