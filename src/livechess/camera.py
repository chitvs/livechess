"""Camera reading in a background thread: we always get the latest frame, with no lag building up."""

from __future__ import annotations

import threading
import time

import cv2
import numpy as np

MAX_WIDTH = 1280  # larger frames are slower and do not fit on screen


class Camera:
    def __init__(self, source: str) -> None:
        """`source`: an index ("0"), a device ("/dev/video9") or a stream URL."""
        if source.isdigit():
            self._capture = cv2.VideoCapture(int(source))
        elif source.startswith("/dev/video"):
            self._capture = cv2.VideoCapture(source, cv2.CAP_V4L2)
        else:
            self._capture = cv2.VideoCapture(source)
        if not self._capture.isOpened():
            raise RuntimeError(f"Cannot open camera: {source}")

        self._frame: np.ndarray | None = None
        self._lock = threading.Lock()
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        while self._running:
            ok, frame = self._capture.read()
            if not ok:
                time.sleep(0.05)
                continue
            with self._lock:
                self._frame = frame

    def read(self, timeout: float = 5.0) -> np.ndarray:
        """The latest frame, downscaled if too wide."""
        deadline = time.monotonic() + timeout
        while True:
            with self._lock:
                frame = self._frame
            if frame is not None:
                break
            if time.monotonic() > deadline:
                raise RuntimeError("No image from the camera")
            time.sleep(0.01)

        height, width = frame.shape[:2]
        if width > MAX_WIDTH:
            return cv2.resize(frame, (MAX_WIDTH, round(height * MAX_WIDTH / width)), interpolation=cv2.INTER_AREA)
        return frame.copy()

    def close(self) -> None:
        self._running = False
        self._thread.join(timeout=1)
        self._capture.release()
