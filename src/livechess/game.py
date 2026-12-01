"""The core of the program: keeps the Lichess game and the physical board in sync.

Phases:
    WAITING_GAME   no game yet
    OPPONENT_TURN  waiting for the opponent's move from Lichess
    REPLICATE      the opponent's move was announced: play it on the physical board
    MY_TURN        waiting for your move on the board, then we send it
    OVER           game finished
"""

from __future__ import annotations

import logging
import time
from enum import Enum, auto

import chess
import numpy as np

from . import display
from .lichess import Event, GameOver, GameStarted, LichessClient, MovesUpdated, StreamError
from .moves import describe_move, find_move, squares_touched
from .speech import Speaker
from .vision import StableChange, move_visible, square_diffs

log = logging.getLogger(__name__)

REFRESH_AFTER_S = 3.0  # after this many quiet seconds, refresh the reference (lighting drifts)

END_REASONS = {
    "mate": "checkmate",
    "resign": "resignation",
    "outoftime": "out of time",
    "timeout": "opponent left",
    "stalemate": "stalemate",
    "draw": "draw",
    "aborted": "game aborted",
    "noStart": "game not started",
}


class Phase(Enum):
    WAITING_GAME = auto()
    OPPONENT_TURN = auto()
    REPLICATE = auto()
    MY_TURN = auto()
    OVER = auto()


WATCHING = (Phase.OPPONENT_TURN, Phase.REPLICATE, Phase.MY_TURN)


class Game:
    def __init__(self, lichess: LichessClient, speaker: Speaker, threshold: float, hold_seconds: float) -> None:
        self.lichess = lichess
        self.speaker = speaker
        self.threshold = threshold
        self.tracker = StableChange(hold_seconds)

        self.phase = Phase.WAITING_GAME
        self.game_id = ""
        self.color: chess.Color = chess.WHITE
        self.board = chess.Board()     # the game on Lichess
        self.physical = chess.Board()  # the position on the table (one move behind during REPLICATE)
        self.pending: chess.Move | None = None  # opponent's move still to be played on the table

        self.reference: np.ndarray | None = None
        self.changed: frozenset[chess.Square] = frozenset()
        self.last_announcement = ""
        self._quiet_since: float | None = None

    # Lichess events

    def handle(self, event: Event) -> None:
        match event:
            case GameStarted():
                self._start(event)
            case MovesUpdated(moves=moves):
                self._sync(moves)
            case GameOver():
                self._finish(event)
            case StreamError():
                self.phase = Phase.OVER
                self._announce("Connection error with Lichess.")

    def _start(self, event: GameStarted) -> None:
        self.game_id = event.game_id
        self.color = event.color
        self.board = chess.Board(event.initial_fen)
        for uci in event.moves:
            self.board.push(self.board.parse_uci(uci))
        self.physical = self.board.copy()
        self.pending = None
        self.reference = None
        self.tracker.reset()

        self._announce(f"Game started. You play {chess.COLOR_NAMES[self.color]}.")
        # If the opponent already moved (e.g. you are black), that move is not on the table yet.
        if self.board.move_stack and self.board.turn == self.color:
            self._expect(self.physical.pop())
        else:
            self._next_turn()
            if self.phase is Phase.MY_TURN:
                self.speaker.say("Your turn")

    def _sync(self, moves: tuple[str, ...]) -> None:
        if self.phase not in WATCHING:
            return
        for uci in moves[len(self.board.move_stack):]:
            move = self.board.parse_uci(uci)
            by_opponent = self.board.turn != self.color
            self.board.push(move)
            if by_opponent:
                self._expect(move)
            # our own moves come back as confirmation: they are already on the table

    def _finish(self, event: GameOver) -> None:
        if self.phase is Phase.OVER:
            return
        self.phase = Phase.OVER
        text = f"Game over: {END_REASONS.get(event.status, event.status)}."
        if event.winner is not None:
            won = (event.winner == "white") == (self.color == chess.WHITE)
            text += " You won!" if won else " You lost."
        self._announce(text)

    # Camera frames

    def on_frame(self, board_image: np.ndarray) -> None:
        if self.phase not in WATCHING:
            self.changed = frozenset()
            return
        if self.reference is None:
            self._accept(board_image)
            return

        diffs = square_diffs(self.reference, board_image)
        self.changed = frozenset(int(square) for square in np.flatnonzero(diffs > self.threshold))
        self._refresh_if_quiet(board_image)
        if not self.tracker.update(self.changed):
            return

        def visible(squares: frozenset[chess.Square]) -> bool:
            return move_visible(diffs, squares, self.threshold)

        if self.phase is Phase.REPLICATE and visible(squares_touched(self.physical, self.pending)):
            self._replicated()
            self._accept(board_image)
        elif self.phase is Phase.MY_TURN:
            move = find_move(self.physical, visible)
            if move is not None:
                self._play(move, board_image)
            else:
                log.info("No legal move matches the changed squares: %s",
                         " ".join(chess.square_name(s) for s in sorted(self.changed)))

    def _play(self, move: chess.Move, board_image: np.ndarray) -> None:
        text = describe_move(self.physical, move)
        if not self.lichess.make_move(self.game_id, move.uci()):
            self._announce("Move rejected by Lichess. Put the pieces back and try again.")
            return
        self.speaker.say(text)
        self.physical.push(move)
        self._accept(board_image)
        self.phase = Phase.OPPONENT_TURN

    def _accept(self, board_image: np.ndarray) -> None:
        """The table now matches self.physical: this image becomes the new reference."""
        self.reference = board_image
        self.changed = frozenset()
        self.tracker.reset()
        self._quiet_since = None

    def _refresh_if_quiet(self, board_image: np.ndarray) -> None:
        if self.changed:
            self._quiet_since = None
            return
        now = time.monotonic()
        if self._quiet_since is None:
            self._quiet_since = now
        elif now - self._quiet_since >= REFRESH_AFTER_S:
            self.reference = board_image
            self._quiet_since = now

    # Keyboard commands

    def repeat(self) -> None:
        if self.last_announcement:
            self.speaker.say(self.last_announcement)

    def resync(self, board_image: np.ndarray) -> None:
        """'The table is correct now': useful if vision missed a replicated move."""
        if self.phase is Phase.REPLICATE:
            self._replicated()
        if self.phase in WATCHING:
            self._accept(board_image)

    # Drawing

    def render(self, board_image: np.ndarray) -> np.ndarray:
        expected = frozenset()
        if self.phase is Phase.REPLICATE:
            expected = squares_touched(self.physical, self.pending)
        return display.render(board_image, self.status(), self.changed, expected, flip=self.color == chess.BLACK)

    def status(self) -> str:
        match self.phase:
            case Phase.WAITING_GAME:
                return "Waiting for a game on Lichess..."
            case Phase.OPPONENT_TURN:
                return "Opponent's turn"
            case Phase.REPLICATE:
                return f"Play on the board: {self.physical.san(self.pending)}"
            case Phase.MY_TURN:
                return "Your turn"
            case Phase.OVER:
                return "Game over - press q to quit"

    # Helpers

    def _expect(self, move: chess.Move) -> None:
        self.pending = move
        self.phase = Phase.REPLICATE
        self._announce(describe_move(self.physical, move))

    def _replicated(self) -> None:
        """The opponent's move is now on the table too."""
        self.physical.push(self.pending)
        self.pending = None
        self._next_turn()
        if self.phase is Phase.MY_TURN:
            self.speaker.say("Your turn")

    def _next_turn(self) -> None:
        self.phase = Phase.MY_TURN if self.board.turn == self.color else Phase.OPPONENT_TURN

    def _announce(self, text: str) -> None:
        self.last_announcement = text
        self.speaker.say(text)