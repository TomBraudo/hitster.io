"""Simple limits against floods and code guessing."""

import time
from collections import defaultdict, deque


class Limiter:
    """Allows `count` events per `seconds` for each key."""

    def __init__(self, count: int, seconds: float):
        self._count = count
        self._seconds = seconds
        self._events: dict[str, deque[float]] = defaultdict(deque)

    def full(self, key: str = "") -> bool:
        self._forget_old()
        return len(self._events.get(key, ())) >= self._count

    def add(self, key: str = "") -> None:
        self._events[key].append(time.monotonic())

    def _forget_old(self) -> None:
        cutoff = time.monotonic() - self._seconds
        for key, events in list(self._events.items()):
            while events and events[0] < cutoff:
                events.popleft()
            if not events:
                del self._events[key]
