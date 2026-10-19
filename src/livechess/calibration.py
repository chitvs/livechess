"""Calibration: click the 4 corners of the board once, then every frame is straightened.

The corners are saved to ~/.config/livechess/corners.json and reused on later runs.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import cv2
import numpy as np

from .camera import Camera
from .display import draw_label
from .vision import BOARD_PX

CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "livechess"
CORNERS_FILE = CONFIG_DIR / "corners.json"
CORNER_NAMES = ("a1", "h1", "h8", "a8")


def load_corners() -> np.ndarray | None:
    try:
        points = json.loads(CORNERS_FILE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return None
    return np.array(points, dtype=np.float32) if len(points) == 4 else None


def save_corners(corners: np.ndarray) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CORNERS_FILE.write_text(json.dumps(corners.tolist()))


def pick_corners(camera: Camera, window: str) -> np.ndarray:
    """Show the camera and let the user click the outer corners of a1, h1, h8, a8, in that order."""
    points: list[tuple[int, int]] = []

    def on_click(event: int, x: int, y: int, _flags: int, _param: object) -> None:
        if event == cv2.EVENT_LBUTTONDOWN and len(points) < 4:
            points.append((x, y))

    cv2.setMouseCallback(window, on_click)
    while len(points) < 4:
        frame = camera.read()
        for name, point in zip(CORNER_NAMES, points):
            cv2.circle(frame, point, 6, (0, 255, 0), -1)
            draw_label(frame, name, (point[0] + 10, point[1] - 10))
        draw_label(frame, f"Click the outer corner of {CORNER_NAMES[len(points)]}", (10, 30))
        draw_label(frame, "r = restart, q = quit", (10, 60), scale=0.6)
        cv2.imshow(window, frame)

        key = cv2.waitKey(30) & 0xFF
        if key == ord("r"):
            points.clear()
        elif key == ord("q"):
            raise SystemExit("Calibration cancelled.")

    cv2.setMouseCallback(window, lambda *_: None)
    return np.array(points, dtype=np.float32)


def warp_matrix(corners: np.ndarray) -> np.ndarray:
    """Perspective transform that puts a1 bottom left and a8 top left."""
    size = BOARD_PX
    target = np.array([[0, size], [size, size], [size, 0], [0, 0]], dtype=np.float32)
    return cv2.getPerspectiveTransform(corners, target)


def warp(frame: np.ndarray, matrix: np.ndarray) -> np.ndarray:
    return cv2.warpPerspective(frame, matrix, (BOARD_PX, BOARD_PX))
