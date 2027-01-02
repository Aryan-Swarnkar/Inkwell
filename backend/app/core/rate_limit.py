from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

MAX_MESSAGES = 5
WINDOW_SECONDS = 5.0
MAX_STRIKES = 3
MUTE_SECONDS = 10.0

STROKE_POINTS_PER_SECOND = 30.0
STROKE_POINTS_BURST = 60.0
DRAWING_INTENTS_PER_SECOND = 20.0
DRAWING_INTENTS_BURST = 40.0
REQUEST_CANVAS_PER_SECOND = 0.5
REQUEST_CANVAS_BURST = 1.0


def _to_ms(value: datetime) -> int:
    return int(value.timestamp() * 1000)


@dataclass(frozen=True, slots=True)
class ChatDecision:
    kind: Literal["allowed", "rate_limited", "muted"]
    server_now_ms: int
    until_ms: int = 0
    mute_started: bool = False


class TokenBucket:
    """Simple token bucket with an injected monotonic clock.

    One instance belongs to one WebSocket connection so limits reset naturally
    when a socket reconnects.
    """

    def __init__(self, rate: float, burst: float, clock: Callable[[], float]) -> None:
        self._rate = rate
        self._burst = burst
        self._clock = clock
        self._tokens = burst
        self._last = clock()

    def consume(self, amount: float = 1.0) -> bool:
        now = self._clock()
        elapsed = max(0.0, now - self._last)
        self._tokens = min(self._burst, self._tokens + elapsed * self._rate)
        self._last = now
        if self._tokens < amount:
            return False
        self._tokens -= amount
        return True


class ChatLimiter:
    """Per-connection chat rate limiter with strikes, mute, and recovery.

    The clock is injected so tests can drive the sliding window and mute
    deterministically. One instance belongs to one WebSocket connection.
    """

    def __init__(self, clock: Callable[[], datetime]) -> None:
        self._clock = clock
        self._window: deque[datetime] = deque()
        self._strikes = 0
        self._muted_until: datetime | None = None

    def check(self) -> ChatDecision:
        now = self._clock()
        now_ms = _to_ms(now)

        if self._muted_until is not None:
            if now < self._muted_until:
                return ChatDecision(
                    kind="muted",
                    server_now_ms=now_ms,
                    until_ms=_to_ms(self._muted_until),
                )
            self._muted_until = None

        cutoff = now - timedelta(seconds=WINDOW_SECONDS)
        while self._window and self._window[0] <= cutoff:
            self._window.popleft()

        if len(self._window) >= MAX_MESSAGES:
            self._strikes += 1
            if self._strikes >= MAX_STRIKES:
                self._strikes = 0
                self._window.clear()
                self._muted_until = now + timedelta(seconds=MUTE_SECONDS)
                return ChatDecision(
                    kind="rate_limited",
                    server_now_ms=now_ms,
                    until_ms=_to_ms(self._muted_until),
                    mute_started=True,
                )
            return ChatDecision(kind="rate_limited", server_now_ms=now_ms)

        self._window.append(now)
        return ChatDecision(kind="allowed", server_now_ms=now_ms)
