"""Communication with Lichess through the Board API.

Lichess streams are blocking, so they run in a background thread and push events
into a queue that the main loop drains on every frame.
"""

from __future__ import annotations

import logging
import queue
import threading
from dataclasses import dataclass

import berserk
import chess

log = logging.getLogger(__name__)

ACTIVE_STATUSES = {"created", "started"}


@dataclass(frozen=True)
class GameStarted:
    game_id: str
    color: chess.Color
    initial_fen: str
    moves: tuple[str, ...]


@dataclass(frozen=True)
class MovesUpdated:
    moves: tuple[str, ...]  # every move of the game so far, in UCI


@dataclass(frozen=True)
class GameOver:
    status: str
    winner: str | None  # "white", "black" or None


@dataclass(frozen=True)
class StreamError:
    message: str


Event = GameStarted | MovesUpdated | GameOver | StreamError


class LichessClient:
    def __init__(self, token: str) -> None:
        self._client = berserk.Client(berserk.TokenSession(token))
        self.username: str = self._client.account.get()["id"]
        self.events: queue.Queue[Event] = queue.Queue()

    def start(self, game_id: str | None = None) -> None:
        """Follow `game_id`, or wait for the first playable game that starts."""
        threading.Thread(target=self._run, args=(game_id,), daemon=True).start()

    def make_move(self, game_id: str, uci: str) -> bool:
        try:
            self._client.board.make_move(game_id, uci)
        except berserk.exceptions.BerserkError as exc:
            log.warning("Lichess rejected move %s: %s", uci, exc)
            return False
        return True

    def _run(self, game_id: str | None) -> None:
        try:
            self._follow(game_id or self._wait_for_game())
        except Exception as exc:  # the network can drop at any time
            log.exception("Lichess stream failed")
            self.events.put(StreamError(str(exc)))

    def _wait_for_game(self) -> str:
        for event in self._client.board.stream_incoming_events():
            game = event.get("game", {})
            if event.get("type") == "gameStart" and _is_playable(game):
                return game["gameId"]
        raise RuntimeError("Lichess closed the event stream")

    def _follow(self, game_id: str) -> None:
        for event in self._client.board.stream_game_state(game_id):
            kind = event.get("type")
            if kind == "gameFull":
                state = event["state"]
                self.events.put(GameStarted(
                    game_id=game_id,
                    color=chess.WHITE if event["white"].get("id") == self.username else chess.BLACK,
                    initial_fen=_fen(event.get("initialFen")),
                    moves=tuple(state["moves"].split()),
                ))
            elif kind == "gameState":
                state = event
                self.events.put(MovesUpdated(tuple(state["moves"].split())))
            else:  # chat lines, opponent gone, ...
                continue

            if state["status"] not in ACTIVE_STATUSES:
                self.events.put(GameOver(state["status"], state.get("winner")))
                return


def _is_playable(game: dict) -> bool:
    """Standard chess only, and no correspondence games (those stay 'ongoing' for days)."""
    return game.get("variant", {}).get("key", "standard") == "standard" and game.get("speed") != "correspondence"


def _fen(initial_fen: str | None) -> str:
    return chess.STARTING_FEN if initial_fen in (None, "startpos") else initial_fen
