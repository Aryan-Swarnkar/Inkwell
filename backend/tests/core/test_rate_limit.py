from datetime import UTC, datetime, timedelta

from app.core.rate_limit import (
    MAX_MESSAGES,
    MAX_STRIKES,
    MUTE_SECONDS,
    WINDOW_SECONDS,
    ChatLimiter,
)

BASE = datetime(2026, 1, 1, tzinfo=UTC)


class _Clock:
    def __init__(self) -> None:
        self.now = BASE

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


def test_five_messages_per_window_then_rate_limited() -> None:
    clock = _Clock()
    limiter = ChatLimiter(clock)

    decisions = [limiter.check() for _ in range(MAX_MESSAGES)]
    assert all(decision.kind == "allowed" for decision in decisions)

    limited = limiter.check()
    assert limited.kind == "rate_limited"
    assert limited.mute_started is False
    assert limited.until_ms == 0

    clock.advance(WINDOW_SECONDS - 0.001)
    assert limiter.check().kind == "rate_limited"

    # The window is a sliding one: the oldest message expires at the boundary.
    clock.advance(0.001)
    allowed = limiter.check()
    assert allowed.kind == "allowed"
    assert allowed.server_now_ms == int(clock.now.timestamp() * 1000)


def test_sliding_window_releases_one_slot_at_a_time() -> None:
    clock = _Clock()
    limiter = ChatLimiter(clock)

    assert limiter.check().kind == "allowed"
    clock.advance(1.0)
    for _ in range(MAX_MESSAGES - 1):
        assert limiter.check().kind == "allowed"

    assert limiter.check().kind == "rate_limited"

    # First message was at BASE, four more at BASE + 1s. At BASE + 5s only
    # the first message expires, freeing exactly one slot.
    clock.advance(WINDOW_SECONDS - 1.0)
    assert limiter.check().kind == "allowed"
    assert limiter.check().kind == "rate_limited"


def test_three_strikes_mute_for_ten_seconds_then_recover() -> None:
    clock = _Clock()
    limiter = ChatLimiter(clock)

    for _ in range(MAX_MESSAGES):
        limiter.check()

    strikes = [limiter.check() for _ in range(MAX_STRIKES)]
    assert [decision.kind for decision in strikes] == ["rate_limited"] * 3
    assert [decision.mute_started for decision in strikes] == [False, False, True]
    until_ms = int((clock.now + timedelta(seconds=MUTE_SECONDS)).timestamp() * 1000)
    assert strikes[-1].until_ms == until_ms

    muted = limiter.check()
    assert muted.kind == "muted"
    assert muted.until_ms == until_ms
    assert muted.server_now_ms == int(clock.now.timestamp() * 1000)

    clock.advance(MUTE_SECONDS - 0.001)
    late = limiter.check()
    assert late.kind == "muted"
    assert late.until_ms == until_ms

    clock.advance(0.001)
    recovered = limiter.check()
    assert recovered.kind == "allowed"
    assert recovered.until_ms == 0


def test_strikes_reset_after_mute_and_window_is_clear() -> None:
    clock = _Clock()
    limiter = ChatLimiter(clock)

    for _ in range(MAX_MESSAGES):
        limiter.check()
    for _ in range(MAX_STRIKES):
        limiter.check()

    clock.advance(MUTE_SECONDS)
    for _ in range(MAX_MESSAGES):
        assert limiter.check().kind == "allowed"

    # Needs three fresh strikes, not one carried over from before the mute.
    assert limiter.check().kind == "rate_limited"
    assert limiter.check().mute_started is False
    third = limiter.check()
    assert third.kind == "rate_limited"
    assert third.mute_started is True


def test_limiters_are_independent_per_instance() -> None:
    clock = _Clock()
    first = ChatLimiter(clock)
    second = ChatLimiter(clock)

    for _ in range(MAX_MESSAGES):
        assert first.check().kind == "allowed"

    assert first.check().kind == "rate_limited"
    assert second.check().kind == "allowed"
