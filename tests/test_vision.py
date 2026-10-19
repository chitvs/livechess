import chess
import cv2
import numpy as np

from livechess.vision import BOARD_PX, SQUARE_PX, StableChange, changed_squares, square_origin

S = chess.parse_square


LOW_CONTRAST = {"light": (225, 225, 225), "dark": (40, 40, 40), "white": (235, 235, 240), "black": (25, 25, 25)}


def draw(board: chess.Board, brightness: int = 0, colors: dict | None = None) -> np.ndarray:
    """A fake, already straightened board: light/dark squares and pieces drawn as discs."""
    colors = colors or {"light": (200, 220, 230), "dark": (80, 120, 150), "white": (245, 245, 245), "black": (25, 25, 25)}
    image = np.zeros((BOARD_PX, BOARD_PX, 3), dtype=np.uint8)
    for square in chess.SQUARES:
        x, y = square_origin(square)
        light = (chess.square_file(square) + chess.square_rank(square)) % 2 == 1
        image[y : y + SQUARE_PX, x : x + SQUARE_PX] = colors["light"] if light else colors["dark"]
        piece = board.piece_at(square)
        if piece:
            color = colors["white"] if piece.color == chess.WHITE else colors["black"]
            center = (x + SQUARE_PX // 2, y + SQUARE_PX // 2)
            cv2.circle(image, center, SQUARE_PX // 3, color, -1)
            cv2.circle(image, (center[0] - 6, center[1] - 6), 4, (90, 90, 90), -1)  # a highlight
    return cv2.add(image, np.full_like(image, brightness))


def test_detects_moved_piece():
    board = chess.Board()
    before = draw(board)
    board.push_uci("e2e4")
    assert changed_squares(before, draw(board), threshold=18) == {S("e2"), S("e4")}


def test_detects_capture_of_opposite_color():
    board = chess.Board("4k3/8/8/3p4/4P3/8/8/4K3 w - - 0 1")
    before = draw(board)
    board.push_uci("e4d5")
    assert changed_squares(before, draw(board), threshold=18) == {S("e4"), S("d5")}


def test_ignores_global_lighting_change():
    board = chess.Board()
    assert changed_squares(draw(board), draw(board, brightness=20), threshold=18) == frozenset()


def test_stable_change_reports_once_after_hold():
    tracker = StableChange(hold_seconds=0)
    changed = frozenset({S("e2"), S("e4")})
    assert tracker.update(changed) is None      # just seen
    assert tracker.update(changed) == changed   # stable
    assert tracker.update(changed) is None      # already reported


def test_low_contrast_move_is_visible():
    """A black pawn leaving a dark square barely changes it, but the move still stands out."""
    from livechess.vision import move_visible, square_diffs

    board = chess.Board("rnbqkbnr/pppppppp/8/8/3P4/8/PPP1PPPP/RNBQKBNR b KQkq - 0 1")
    before = draw(board, colors=LOW_CONTRAST)
    board.push_uci("g7g6")
    diffs = square_diffs(before, draw(board, colors=LOW_CONTRAST))
    assert diffs[S("g7")] < 18  # too weak for the threshold alone
    assert move_visible(diffs, frozenset({S("g7"), S("g6")}), threshold=18)
    assert not move_visible(diffs, frozenset({S("g7"), S("g5")}), threshold=18)
