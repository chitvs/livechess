"""A simulated game: Lichess and the speaker are fakes, the camera is a drawn image."""

import chess

from livechess.game import Game, Phase
from livechess.lichess import GameOver, GameStarted, MovesUpdated
from test_vision import LOW_CONTRAST, draw


class FakeLichess:
    def __init__(self):
        self.sent = []

    def make_move(self, game_id, uci):
        self.sent.append(uci)
        return True


class FakeSpeaker:
    def __init__(self):
        self.said = []

    def say(self, text):
        self.said.append(text)


def show(game, table, frames=3, colors=None):
    for _ in range(frames):
        game.on_frame(draw(table, colors=colors))


def test_full_exchange_as_white():
    lichess, speaker = FakeLichess(), FakeSpeaker()
    game = Game(lichess, speaker, threshold=18, hold_seconds=0)
    table = chess.Board()  # what is really on the table

    game.handle(GameStarted("abc", chess.WHITE, chess.STARTING_FEN, ()))
    show(game, table)
    assert game.phase is Phase.MY_TURN
    assert speaker.said[-1] == "Your turn"

    table.push_uci("e2e4")  # I move on the table
    show(game, table)
    assert lichess.sent == ["e2e4"]
    assert game.phase is Phase.OPPONENT_TURN

    game.handle(MovesUpdated(("e2e4",)))  # echo of my own move
    assert game.phase is Phase.OPPONENT_TURN

    game.handle(MovesUpdated(("e2e4", "e7e5")))  # the opponent replies
    assert game.phase is Phase.REPLICATE
    assert speaker.said[-1] == "Pawn from e 7 to e 5"

    table.push_uci("e7e5")  # I play it on the table
    show(game, table)
    assert game.phase is Phase.MY_TURN

    game.handle(GameOver("resign", "white"))
    assert game.phase is Phase.OVER
    assert speaker.said[-1] == "Game over: resignation. You won!"


def test_joining_as_black_after_white_moved():
    game = Game(FakeLichess(), FakeSpeaker(), threshold=18, hold_seconds=0)
    table = chess.Board()
    game.handle(GameStarted("abc", chess.BLACK, chess.STARTING_FEN, ("d2d4",)))
    assert game.phase is Phase.REPLICATE
    show(game, table)
    table.push_uci("d2d4")
    show(game, table)
    assert game.phase is Phase.MY_TURN


def test_wrong_replication_is_not_accepted():
    game = Game(FakeLichess(), FakeSpeaker(), threshold=18, hold_seconds=0)
    table = chess.Board()
    game.handle(GameStarted("abc", chess.BLACK, chess.STARTING_FEN, ("d2d4",)))
    show(game, table)
    table.push_uci("e2e4")  # wrong move on the table
    show(game, table)
    assert game.phase is Phase.REPLICATE


def test_low_contrast_replication_is_accepted():
    game = Game(FakeLichess(), FakeSpeaker(), threshold=18, hold_seconds=0)
    table = chess.Board("rnbqkbnr/pppppppp/8/8/3P4/8/PPP1PPPP/RNBQKBNR b KQkq - 0 1")
    game.handle(GameStarted("abc", chess.WHITE, table.fen(), ("g7g6",)))
    show(game, table, colors=LOW_CONTRAST)
    table.push_uci("g7g6")
    show(game, table, colors=LOW_CONTRAST)
    assert game.phase is Phase.MY_TURN
