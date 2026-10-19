"""Geometry of the straightened board and detection of changed squares.

We do not recognise pieces: we compare the current image with a reference image taken
when the position was known, and find which squares changed. The rules of chess do the
rest (see moves.find_move).
"""

from __future__ import annotations

import time

import chess
import cv2
import numpy as np

BOARD_PX = 640
SQUARE_PX = BOARD_PX // 8
_MARGIN = SQUARE_PX // 5  # square edges contain grid lines and neighbouring pieces: ignore them


def square_origin(square: chess.Square) -> tuple[int, int]:
    """Top-left corner of a square in the straightened image (a8 top left, h1 bottom right)."""
    return chess.square_file(square) * SQUARE_PX, (7 - chess.square_rank(square)) * SQUARE_PX


def square_diffs(reference: np.ndarray, current: np.ndarray) -> np.ndarray:
    """How much each square changed compared to the reference (64 values, index = square)."""
    diff = cv2.absdiff(_smooth(reference), _smooth(current)).max(axis=2)
    size = SQUARE_PX - 2 * _MARGIN
    values = np.empty(64, dtype=np.float32)
    for square in chess.SQUARES:
        x, y = square_origin(square)
        values[square] = diff[y + _MARGIN : y + _MARGIN + size, x + _MARGIN : x + _MARGIN + size].mean()
    # A lighting change (or the phone's auto exposure) raises every square at once.
    # The median captures it well, because almost all squares stay still.
    return values - np.median(values)


def changed_squares(reference: np.ndarray, current: np.ndarray, threshold: float) -> frozenset[chess.Square]:
    """The squares whose difference exceeds the threshold."""
    diffs = square_diffs(reference, current)
    return frozenset(int(square) for square in np.flatnonzero(diffs > threshold))


GAP = 2.0         # the squares of a move must change at least twice as much as any other square
MIN_CHANGE = 4.0  # ...and more than camera noise


def move_visible(diffs: np.ndarray, squares: frozenset[chess.Square], threshold: float) -> bool:
    """True if `squares` are exactly the most changed squares, clearly standing out from the rest.

    A black piece leaving a dark square changes it very little, so we cannot require every
    square of a move to pass the threshold. Instead, at least one square must pass it, and all
    the squares of the move must be the most changed ones, well above everything else.
    """
    ranked = np.argsort(diffs)[::-1]
    count = len(squares)
    if set(ranked[:count].tolist()) != squares:
        return False
    weakest = diffs[ranked[count - 1]]
    strongest_other = max(diffs[ranked[count]], 0.0)
    return diffs[ranked[0]] > threshold and weakest > MIN_CHANGE and weakest > GAP * strongest_other


def _smooth(image: np.ndarray) -> np.ndarray:
    return cv2.GaussianBlur(image, (5, 5), 0)


class StableChange:
    """Reports a set of changed squares only once it has stayed the same for `hold_seconds`.

    This ignores the hand moving over the board: while it moves, the set keeps changing.
    Each stable set is reported only once.
    """

    def __init__(self, hold_seconds: float) -> None:
        self.hold_seconds = hold_seconds
        self.reset()

    def reset(self) -> None:
        self._current: frozenset[chess.Square] | None = None
        self._since = 0.0
        self._reported = False

    def update(self, changed: frozenset[chess.Square]) -> frozenset[chess.Square] | None:
        now = time.monotonic()
        if changed != self._current:
            self._current, self._since, self._reported = changed, now, False
            return None
        if self._reported or now - self._since < self.hold_seconds:
            return None
        self._reported = True
        return changed
