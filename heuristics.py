"""Four heuristic (evaluation) functions.

Each function scores a NON-TERMINAL board from the point of view of `me`.
Positive = good for `me`, negative = good for the opponent.
They are used at the leaves of the minimax search tree.
"""

from board import COLS, ROWS, WINDOWS, bit, popcount


# ---------------------------------------------------------------- H1
# Value of a cell = number of different lines of four passing through it.
CELL_VALUE = {}
for _c in range(COLS):
    for _r in range(ROWS):
        CELL_VALUE[bit(_c, _r)] = sum(1 for w in WINDOWS if w & bit(_c, _r))

# Cells grouped by value, so that scoring needs only a few bit operations.
VALUE_MASKS = {}
for _mask, _value in CELL_VALUE.items():
    VALUE_MASKS[_value] = VALUE_MASKS.get(_value, 0) | _mask


def positional(board, me):
    """H1 - Positional: prefer cells (mainly central) that join many lines."""
    mine, theirs = board.bits[me], board.bits[1 - me]
    return sum(value * (popcount(mine & m) - popcount(theirs & m))
               for value, m in VALUE_MASKS.items())


# ---------------------------------------------------------- H2 and H3
def _window_score(board, me, my_weights, opp_weights):
    """Score every line that only one player can still complete."""
    mine, theirs = board.bits[me], board.bits[1 - me]
    score = 0
    for window in WINDOWS:
        a = mine & window
        b = theirs & window
        if a and not b:
            score += my_weights[popcount(a)]
        elif b and not a:
            score -= opp_weights[popcount(b)]
    return score


ATTACK = (0, 1, 10, 50, 0)     # index = number of discs in the line
BLOCK = (0, 1, 25, 200, 0)


def offensive(board, me):
    """H2 - Offensive: build own lines; care little about the opponent."""
    return _window_score(board, me, ATTACK, (0, 0, 2, 10, 0))


def defensive(board, me):
    """H3 - Defensive: treat opponent's lines as more dangerous."""
    return _window_score(board, me, (0, 1, 5, 25, 0), BLOCK)


# ---------------------------------------------------------------- H4
# Rows 1, 3, 5 (counting from 1 at the bottom) have even 0-based index.
ODD_ROWS = sum(bit(c, r) for c in range(COLS) for r in (0, 2, 4))
EVEN_ROWS = sum(bit(c, r) for c in range(COLS) for r in (1, 3, 5))


def _threats(board, player):
    """Empty cells that would complete four for `player`."""
    mine, theirs = board.bits[player], board.bits[1 - player]
    cells = 0
    for window in WINDOWS:
        if not theirs & window and popcount(mine & window) == 3:
            cells |= window & ~mine
    return cells


def _playable(board):
    """Cells that can be filled by the very next disc."""
    return sum(bit(c, board.heights[c])
               for c in range(COLS) if board.heights[c] < ROWS)


def strategic(board, me):
    """H4 - Strategic: lines + centre + threat analysis (odd/even rule).

    Looks beyond the search depth: a threat high up on the board may decide
    the game many moves later. The first player benefits from threats on odd
    rows, the second player from threats on even rows.
    """
    opp = 1 - me
    score = _window_score(board, me, (0, 1, 8, 30, 0), (0, 1, 8, 30, 0))
    score += 2 * positional(board, me) // 3
    playable = _playable(board)

    for player, sign in ((me, 1), (opp, -1)):
        threats = _threats(board, player)
        good_rows = ODD_ROWS if player == 0 else EVEN_ROWS
        score += sign * 40 * popcount(threats & good_rows)
        score += sign * 15 * popcount(threats & ~good_rows)
        immediate = popcount(threats & playable)
        if immediate:
            if player == board.turn:        # wins on the next move
                score += sign * 5000
            elif immediate >= 2:            # two threats cannot both be blocked
                score += sign * 3000
    return score


HEURISTICS = {
    "H1 Positional": positional,
    "H2 Offensive": offensive,
    "H3 Defensive": defensive,
    "H4 Strategic": strategic,
}

DESCRIPTIONS = {
    "H1 Positional": "Prefers central cells that belong to many lines of four.",
    "H2 Offensive": "Builds its own 2s and 3s; mostly ignores the opponent.",
    "H3 Defensive": "Gives high priority to blocking the opponent's lines.",
    "H4 Strategic": "Lines, centre control and odd/even threat analysis.",
}
