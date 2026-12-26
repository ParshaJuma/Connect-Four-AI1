"""Adversarial search: depth-limited Minimax with Alpha-Beta pruning."""

import random
import time

from board import COLS, has_four
from heuristics import HEURISTICS

WIN_SCORE = 1_000_000
INF = 10 * WIN_SCORE
MOVE_ORDER = (3, 2, 4, 1, 5, 0, 6)   # centre first gives better pruning


class MinimaxAI:
    def __init__(self, heuristic_name, depth=5, rng=None):
        self.name = heuristic_name
        self.evaluate = HEURISTICS[heuristic_name]
        self.depth = depth
        self.rng = rng or random.Random()
        self.nodes = 0
        self.last_time = 0.0
        self.last_scores = {}

    def choose_move(self, board, exact_scores=False):
        """Return the best column for the player to move.

        exact_scores=True searches every column with a full window so that the
        interface can show the true value of each column (a little slower).
        """
        start = time.perf_counter()
        board = board.copy()
        me = board.turn
        self.nodes = 0
        self.last_scores = {}
        best_score, best_moves = -INF, []

        for col in MOVE_ORDER:
            if col not in board.valid_moves():
                continue
            # alpha = best - 1 keeps moves that tie with the best one exact
            alpha = -INF if exact_scores or not best_moves else best_score - 1
            board.play(col)
            score = self._minimax(board, self.depth - 1, alpha, INF, False, me)
            board.undo()
            self.last_scores[col] = score
            if score > best_score:
                best_score, best_moves = score, [col]
            elif score == best_score:
                best_moves.append(col)

        self.last_time = time.perf_counter() - start
        return self.rng.choice(best_moves)

    def _minimax(self, board, depth, alpha, beta, maximizing, me):
        self.nodes += 1
        previous = 1 - board.turn                 # player who just moved
        if has_four(board.bits[previous]):
            # "+ depth" makes the AI win quickly and lose slowly
            score = WIN_SCORE + depth
            return score if previous == me else -score
        if board.is_full():
            return 0
        if depth == 0:
            return self.evaluate(board, me)

        best = -INF if maximizing else INF
        for col in MOVE_ORDER:
            if board.heights[col] >= 6:
                continue
            board.play(col)
            score = self._minimax(board, depth - 1, alpha, beta,
                                  not maximizing, me)
            board.undo()
            if maximizing:
                best = max(best, score)
                alpha = max(alpha, best)
            else:
                best = min(best, score)
                beta = min(beta, best)
            if alpha >= beta:                     # prune
                break
        return best
