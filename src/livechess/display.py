"""Window drawing: straightened board, highlighted squares, status bar.

Note: cv2.putText only supports ASCII, so on-screen text must not contain accented letters.
"""

from __future__ import annotations

import chess
import cv2
import numpy as np

from .vision import BOARD_PX, SQUARE_PX, square_origin

FONT = cv2.FONT_HERSHEY_SIMPLEX
RED = (0, 0, 255)
GREEN = (0, 200, 0)
GRID = (200, 200, 200)
BAR_PX = 50


def draw_label(image: np.ndarray, text: str, origin: tuple[int, int], scale: float = 0.7) -> None:
    """White text with a black outline, readable on any background."""
    cv2.putText(image, text, origin, FONT, scale, (0, 0, 0), 4, cv2.LINE_AA)
    cv2.putText(image, text, origin, FONT, scale, (255, 255, 255), 2, cv2.LINE_AA)


def render(
    board_image: np.ndarray,
    status: str,
    changed: frozenset[chess.Square],
    expected: frozenset[chess.Square],
    flip: bool,
) -> np.ndarray:
    """Board with grid, expected squares (green), changed squares (red) and a status bar."""
    image = board_image.copy()
    for i in range(1, 8):
        cv2.line(image, (i * SQUARE_PX, 0), (i * SQUARE_PX, BOARD_PX), GRID, 1)
        cv2.line(image, (0, i * SQUARE_PX), (BOARD_PX, i * SQUARE_PX), GRID, 1)
    for square in expected:
        _outline(image, square, GREEN, inset=8)
    for square in changed:
        _outline(image, square, RED, inset=3)
    if flip:  # playing black, you want to see the board from your side
        image = cv2.rotate(image, cv2.ROTATE_180)

    bar = np.zeros((BAR_PX, image.shape[1], 3), dtype=np.uint8)
    draw_label(bar, status, (10, 33))
    return np.vstack([image, bar])


def _outline(image: np.ndarray, square: chess.Square, color: tuple[int, int, int], inset: int) -> None:
    x, y = square_origin(square)
    cv2.rectangle(image, (x + inset, y + inset), (x + SQUARE_PX - inset, y + SQUARE_PX - inset), color, 3)
