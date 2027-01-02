import asyncio
from typing import cast

import pytest
from starlette.websockets import WebSocket

from app.schemas.ws import ErrorMessage, ErrorPayload
from app.ws.close_codes import WS_CLOSE_SLOW_CONSUMER
from app.ws.manager import SEND_QUEUE_MAX_FRAMES, ConnectionManager


class FakeWebSocket:
    def __init__(self, *, fail_send: bool = False) -> None:
        self.fail_send = fail_send
        self.sent: list[str] = []
        self.closed_with: list[int] = []

    async def send_text(self, data: str) -> None:
        if self.fail_send:
            raise RuntimeError("socket is closed")
        self.sent.append(data)

    async def close(self, code: int = 1000, reason: str | None = None) -> None:
        self.closed_with.append(code)


@pytest.mark.asyncio
async def test_broadcast_survives_dead_socket_and_removes_it() -> None:
    manager = ConnectionManager()
    dead = FakeWebSocket(fail_send=True)
    live = FakeWebSocket()
    message = ErrorMessage(
        payload=ErrorPayload(code="test_error", message="Still here.")
    )

    await manager.connect("ABCD", "dead-sid", cast(WebSocket, dead))
    await manager.connect("ABCD", "live-sid", cast(WebSocket, live))

    sent = await manager.broadcast("ABCD", message)

    assert sent == 1
    assert len(live.sent) == 1
    assert "Still here." in live.sent[0]
    assert await manager.broadcast("ABCD", message) == 1


@pytest.mark.asyncio
async def test_broadcast_honors_exclude() -> None:
    manager = ConnectionManager()
    first = FakeWebSocket()
    second = FakeWebSocket()
    message = ErrorMessage(payload=ErrorPayload(code="test", message="Hello."))

    await manager.connect("ABCD", "first", cast(WebSocket, first))
    await manager.connect("ABCD", "second", cast(WebSocket, second))

    assert await manager.broadcast("ABCD", message, exclude="first") == 1
    assert first.sent == []
    assert len(second.sent) == 1


@pytest.mark.asyncio
async def test_replacing_connection_closes_old_and_old_cleanup_keeps_new() -> None:
    manager = ConnectionManager()
    old = FakeWebSocket()
    new = FakeWebSocket()

    await manager.connect("ABCD", "sid-1", cast(WebSocket, old))
    await manager.connect("ABCD", "sid-1", cast(WebSocket, new))

    assert old.closed_with == [4006]

    manager.disconnect("ABCD", "sid-1", cast(WebSocket, old))
    message = ErrorMessage(payload=ErrorPayload(code="test", message="Hello."))
    assert await manager.send_to("sid-1", message) == 1
    assert old.sent == []
    assert len(new.sent) == 1


class StalledWebSocket(FakeWebSocket):
    def __init__(self) -> None:
        super().__init__()
        self.started = asyncio.Event()
        self.release = asyncio.Event()

    async def send_text(self, data: str) -> None:
        self.sent.append(data)
        self.started.set()
        await self.release.wait()


@pytest.mark.asyncio
async def test_slow_consumer_queue_overflow_closes_only_slow_socket() -> None:
    manager = ConnectionManager()
    slow = StalledWebSocket()
    fast = FakeWebSocket()
    message = ErrorMessage(payload=ErrorPayload(code="test", message="Hello."))

    await manager.connect("ABCD", "slow", cast(WebSocket, slow))
    await manager.connect("ABCD", "fast", cast(WebSocket, fast))

    assert await manager.broadcast("ABCD", message) == 2
    await slow.started.wait()

    # One frame is stuck in send_text; fill the bounded queue and then overflow.
    for _ in range(SEND_QUEUE_MAX_FRAMES):
        assert await manager.broadcast("ABCD", message) == 2
    assert slow.closed_with == []
    overflow = await manager.broadcast("ABCD", message)
    assert overflow == 1

    for _ in range(5):
        await asyncio.sleep(0)
        if slow.closed_with:
            break
    assert slow.closed_with == [WS_CLOSE_SLOW_CONSUMER]

    for _ in range(10):
        await asyncio.sleep(0)
        if len(fast.sent) == SEND_QUEUE_MAX_FRAMES + 2:
            break
    assert len(fast.sent) == SEND_QUEUE_MAX_FRAMES + 2
    assert len(slow.sent) == 1
    assert await manager.broadcast("ABCD", message) == 1

    slow.release.set()
    manager.disconnect("ABCD", "slow", cast(WebSocket, slow))
    manager.disconnect("ABCD", "fast", cast(WebSocket, fast))
