"""Entry point: `livechess --camera /dev/video9`."""

from __future__ import annotations

import argparse
import logging
import os
import queue
import sys
from collections.abc import Iterator

import cv2
import numpy as np
from dotenv import find_dotenv, load_dotenv

from .calibration import load_corners, pick_corners, save_corners, warp, warp_matrix
from .camera import Camera
from .game import Game
from .lichess import Event, LichessClient
from .speech import Speaker

WINDOW = "livechess"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="livechess", description="Play on Lichess with a physical chessboard.")
    parser.add_argument("--camera", default="0",
                        help="webcam index (0, 1, ...), device (/dev/video9) or stream URL")
    parser.add_argument("--game", help="a specific game ID (default: the first game that starts)")
    parser.add_argument("--recalibrate", action="store_true", help="click the board corners again")
    parser.add_argument("--threshold", type=float, default=18.0,
                        help="sensitivity: lower sees more changes (default 18)")
    parser.add_argument("--hold", type=float, default=1.0,
                        help="seconds the image must stay still before a move is accepted (default 1)")
    parser.add_argument("--rate", type=int, default=160, help="speech speed in words per minute (default 160)")
    return parser.parse_args(argv)

def _configure_qt() -> None:
    """Point OpenCV's bundled Qt at XWayland and the system fonts.

    Must run after `import cv2` (which sets its own QT_QPA_FONTDIR) and before the first window.
    """
    os.environ["QT_QPA_PLATFORM"] = "xcb"
    os.environ["QT_QPA_FONTDIR"] = "/usr/share/fonts/TTF"

def main(argv: list[str] | None = None) -> int:
    load_dotenv(find_dotenv(usecwd=True))
    args = parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    token = os.environ.get("LICHESS_TOKEN")
    if not token:
        sys.exit("Missing token: export LICHESS_TOKEN=lip_... (see README)")

    speaker = Speaker(args.rate)
    camera = Camera(args.camera)
    _configure_qt()
    cv2.namedWindow(WINDOW, cv2.WINDOW_AUTOSIZE)
    try:
        corners = None if args.recalibrate else load_corners()
        if corners is None:
            corners = pick_corners(camera, WINDOW)
            save_corners(corners)

        try:
            lichess = LichessClient(token)
        except Exception as exc:
            sys.exit(f"Cannot connect to Lichess: {exc}")
        speaker.say(f"Connected as {lichess.username}. Waiting for a game.")
        lichess.start(args.game)

        run(camera, warp_matrix(corners), lichess, Game(lichess, speaker, args.threshold, args.hold))
    except KeyboardInterrupt:
        pass
    finally:
        camera.close()
        cv2.destroyAllWindows()
    return 0


def run(camera: Camera, matrix: np.ndarray, lichess: LichessClient, game: Game) -> None:
    """Main loop: Lichess events, camera frames, keyboard."""
    while True:
        for event in _drain(lichess.events):
            game.handle(event)

        board_image = warp(camera.read(), matrix)
        game.on_frame(board_image)
        cv2.imshow(WINDOW, game.render(board_image))

        key = cv2.waitKey(30) & 0xFF
        if key == ord("q") or cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
            return
        if key == ord("r"):
            game.repeat()
        elif key == ord(" "):
            game.resync(board_image)


def _drain(events: queue.Queue[Event]) -> Iterator[Event]:
    while True:
        try:
            yield events.get_nowait()
        except queue.Empty:
            return


if __name__ == "__main__":
    sys.exit(main())
