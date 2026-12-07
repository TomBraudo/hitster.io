"""A countdown that can pause, and calls a function when it ends."""

import asyncio
from collections.abc import Callable


class Timer:
    def __init__(self, on_end: Callable[[], None]):
        self._on_end = on_end
        self._handle: asyncio.TimerHandle | None = None
        self._paused_at: float | None = None

    def start(self, seconds: float) -> None:
        self.stop()
        self._handle = asyncio.get_running_loop().call_later(seconds, self._end)

    def stop(self) -> None:
        if self._handle:
            self._handle.cancel()
        self._handle = self._paused_at = None

    def pause(self) -> None:
        if self._handle:
            left = self.seconds_left
            self.stop()
            self._paused_at = left

    def resume(self) -> None:
        if self._paused_at is not None:
            self.start(self._paused_at)

    @property
    def seconds_left(self) -> float | None:
        if self._handle is None:
            return self._paused_at
        return round(max(0.0, self._handle.when() - asyncio.get_running_loop().time()), 2)

    def _end(self) -> None:
        self._handle = None
        self._on_end()
