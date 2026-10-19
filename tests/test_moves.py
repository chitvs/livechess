import chess

from livechess.moves import describe_move, find_move, squares_touched

S = chess.parse_square


def test_normal_move_touches_two_squares():
    board = chess.Board()
    assert squares_touched(board, chess.Move.from_uci("g1f3")) == {S("g1"), S("f3")}


def test_castling_touches_king_and_rook():
    board = chess.Board("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
    assert squares_touched(board, chess.Move.from_uci("e1g1")) == {S("e1"), S("g1"), S("h1"), S("f1")}
    assert squares_touched(board, chess.Move.from_uci("e1c1")) == {S("e1"), S("c1"), S("a1"), S("d1")}


def test_en_passant_touches_captured_pawn():
    board = chess.Board("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1")
    assert squares_touched(board, chess.Move.from_uci("e5d6")) == {S("e5"), S("d6"), S("d5")}


def exactly(*names):
    """A `visible` predicate that sees exactly these squares changed."""
    return lambda squares: squares == {S(name) for name in names}


def test_find_move_from_changed_squares():
    board = chess.Board()
    assert find_move(board, exactly("e2", "e4")) == chess.Move.from_uci("e2e4")
    assert find_move(board, exactly("e2", "e5")) is None
    assert find_move(board, exactly()) is None


def test_find_move_castling_and_promotion():
    board = chess.Board("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
    assert find_move(board, exactly("e1", "g1", "h1", "f1")) == chess.Move.from_uci("e1g1")
    board = chess.Board("4k3/P7/8/8/8/8/8/4K3 w - - 0 1")
    assert find_move(board, exactly("a7", "a8")) == chess.Move.from_uci("a7a8q")


def test_describe_move():
    board = chess.Board()
    assert describe_move(board, chess.Move.from_uci("g1f3")) == "Knight from g 1 to f 3"
    board = chess.Board("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
    assert describe_move(board, chess.Move.from_uci("e1c1")) == "Long castle"
    board = chess.Board("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1")
    assert describe_move(board, chess.Move.from_uci("a1a8")) == "Rook from a 1 to a 8, checkmate"
    board = chess.Board("4k3/8/8/3p4/4P3/8/8/4K3 w - - 0 1")
    assert describe_move(board, chess.Move.from_uci("e4d5")) == "Pawn from e 4 takes on d 5"
    board = chess.Board("4k3/P7/8/8/8/8/8/4K3 w - - 0 1")
    assert describe_move(board, chess.Move.from_uci("a7a8q")) == "Pawn from a 7 to a 8, promotes to queen, check"
