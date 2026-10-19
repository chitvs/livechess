"""Pure chess logic: which squares a move touches, how to recognise it, how to say it."""

from __future__ import annotations

from collections.abc import Callable

import chess


def squares_touched(board: chess.Board, move: chess.Move) -> frozenset[chess.Square]:
    """The squares whose content changes when `move` is played on `board`."""
    if board.is_castling(move):
        rank = chess.square_rank(move.from_square)
        rook_from, rook_to = (7, 5) if _is_kingside(move) else (0, 3)
        return frozenset({
            move.from_square,
            move.to_square,
            chess.square(rook_from, rank),
            chess.square(rook_to, rank),
        })
    if board.is_en_passant(move):
        captured = chess.square(chess.square_file(move.to_square), chess.square_rank(move.from_square))
        return frozenset({move.from_square, move.to_square, captured})
    return frozenset({move.from_square, move.to_square})


def find_move(board: chess.Board, visible: Callable[[frozenset[chess.Square]], bool]) -> chess.Move | None:
    """The legal move whose touched squares are `visible` on the board.

    If several match (a king move and a castling share squares), the one touching the most
    squares wins. Promotions touch the same squares whatever the new piece is, so we always
    promote to a queen.
    """
    candidates = [
        move for move in board.legal_moves
        if move.promotion in (None, chess.QUEEN) and visible(squares_touched(board, move))
    ]
    return max(candidates, key=lambda move: len(squares_touched(board, move)), default=None)


def describe_move(board: chess.Board, move: chess.Move) -> str:
    """A sentence to read out loud, e.g. "Knight from g 1 to f 3". `board` is the position before the move."""
    if board.is_castling(move):
        text = "Short castle" if _is_kingside(move) else "Long castle"
    else:
        piece = chess.piece_name(board.piece_type_at(move.from_square)).capitalize()
        verb = "takes on" if board.is_capture(move) else "to"
        text = f"{piece} from {_spoken(move.from_square)} {verb} {_spoken(move.to_square)}"
        if move.promotion:
            text += f", promotes to {chess.piece_name(move.promotion)}"

    after = board.copy(stack=False)
    after.push(move)
    if after.is_checkmate():
        text += ", checkmate"
    elif after.is_check():
        text += ", check"
    return text


def _is_kingside(move: chess.Move) -> bool:
    return chess.square_file(move.to_square) > chess.square_file(move.from_square)


def _spoken(square: chess.Square) -> str:
    """'e4' -> 'e 4': separating letter and digit helps text-to-speech."""
    name = chess.square_name(square)
    return f"{name[0]} {name[1]}"
