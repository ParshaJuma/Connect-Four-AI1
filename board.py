"""Connect Four board (6 rows x 7 columns), stored as two bitboards.

Bit layout: each column uses 7 bits (6 playable + 1 empty guard bit).
Bit index = column * 7 + row, where row 0 is the BOTTOM row.
"""

ROWS = 6
COLS = 7
H1 = ROWS + 1          # bits used by one column

EMPTY = -1
PLAYER_ONE = 0         # always moves first (Red)
PLAYER_TWO = 1         # moves second (Yellow)


def bit(col, row):
    return 1 << (col * H1 + row)


def popcount(x):
    return bin(x).count("1")


def _build_windows():
    """All 69 possible lines of four cells."""
    windows = []
    for col in range(COLS):
        for row in range(ROWS):
            for dc, dr in ((1, 0), (0, 1), (1, 1), (1, -1)):
                end_col, end_row = col + 3 * dc, row + 3 * dr
                if 0 <= end_col < COLS and 0 <= end_row < ROWS:
                    windows.append(sum(bit(col + i * dc, row + i * dr)
                                       for i in range(4)))
    return windows


WINDOWS = _build_windows()


def has_four(b):
    """True if the bitboard b contains four connected discs."""
    # 1 = vertical, 7 = horizontal, 6 and 8 = the two diagonals
    for shift in (1, H1, H1 - 1, H1 + 1):
        pairs = b & (b >> shift)
        if pairs & (pairs >> (2 * shift)):
            return True
    return False


class Board:
    def __init__(self):
        self.bits = [0, 0]           # discs of each player
        self.heights = [0] * COLS    # number of discs in each column
        self.history = []            # columns played, in order

    @property
    def turn(self):
        return len(self.history) % 2

    def valid_moves(self):
        return [c for c in range(COLS) if self.heights[c] < ROWS]

    def play(self, col):
        """Drop a disc for the player to move. Returns the row it landed in."""
        if not 0 <= col < COLS or self.heights[col] >= ROWS:
            raise ValueError("Illegal move: column %s" % col)
        row = self.heights[col]
        self.bits[self.turn] |= bit(col, row)
        self.heights[col] += 1
        self.history.append(col)
        return row

    def undo(self):
        col = self.history.pop()
        self.heights[col] -= 1
        self.bits[self.turn] &= ~bit(col, self.heights[col])

    def cell(self, col, row):
        mask = bit(col, row)
        if self.bits[0] & mask:
            return PLAYER_ONE
        if self.bits[1] & mask:
            return PLAYER_TWO
        return EMPTY

    def winner(self):
        """PLAYER_ONE, PLAYER_TWO or None."""
        for player in (PLAYER_ONE, PLAYER_TWO):
            if has_four(self.bits[player]):
                return player
        return None

    def is_full(self):
        return len(self.history) == ROWS * COLS

    def is_over(self):
        return self.winner() is not None or self.is_full()

    def winning_cells(self):
        """(col, row) of the discs that form a line of four."""
        cells = set()
        for window in WINDOWS:
            for b in self.bits:
                if b & window == window:
                    cells.update((c, r) for c in range(COLS)
                                 for r in range(ROWS) if window & bit(c, r))
        return cells

    def copy(self):
        other = Board()
        other.bits = self.bits[:]
        other.heights = self.heights[:]
        other.history = self.history[:]
        return other
