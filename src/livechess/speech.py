"""Text-to-speech with espeak-ng, in a background thread so the camera never blocks."""

from __future__ import annotations

import logging
import queue
import shutil
import subprocess
import threading

log = logging.getLogger(__name__)


class Speaker:
    def __init__(self, rate: int = 160) -> None:
        if shutil.which("espeak-ng") is None:
            raise RuntimeError("espeak-ng not found. Install it with: sudo pacman -S espeak-ng")
        self._command = ["espeak-ng", "-v", "en", "-s", str(rate)]
        self._queue: queue.Queue[str] = queue.Queue()
        threading.Thread(target=self._loop, daemon=True).start()

    def say(self, text: str) -> None:
        """Queue a sentence: sentences are spoken one after another."""
        log.info("» %s", text)
        self._queue.put(text)

    def _loop(self) -> None:
        while True:
            text = self._queue.get()
            subprocess.run([*self._command, text], check=False,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
