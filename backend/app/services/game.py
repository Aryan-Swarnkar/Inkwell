import random
from collections.abc import Callable
from datetime import datetime
from typing import Literal

from app.core.errors import RoomNotFoundError
from app.core.profanity import censor as censor_text
from app.game import canvas as canvas_game
from app.game import engine
from app.game.chat import route_message
from app.game.events import (
    SCOPE_ALL,
    SCOPE_DRAWER,
    SCOPE_GUESSERS,
    SCOPE_PRIVATE,
    ChatMessagePayload,
    ChooseWordPayload,
    Event,
    GameEndedPayload,
    GameStartedPayload,
    GuessResultPayload,
    HintUpdatePayload,
    PlayerGuessedPayload,
    ScoreUpdatePayload,
    SystemMessagePayload,
    ThumbsUpdatePayload,
    TurnEndedPayload,
    TurnStartedPayload,
    YourWordPayload,
)
from app.game.hints import reveal_deadlines
from app.game.lobby import validate_start_game
from app.game.models import Player, Room
from app.game.state import PHASE_DRAWING, PHASE_LOBBY, GameState
from app.schemas.canvas import (
    CanvasOpAppliedPayload,
    CanvasStrokeEndedPayload,
    CanvasStrokePointsPayload,
    CanvasStrokeStartedPayload,
    CanvasUndonePayload,
    draw_operation_to_payload,
    point_to_payload,
)
from app.schemas.ws import (
    CanvasOpAppliedMessage,
    CanvasStateMessage,
    CanvasStrokeEndedMessage,
    CanvasStrokePointsMessage,
    CanvasStrokeStartedMessage,
    CanvasUndoneMessage,
    ChatMessage,
    ChooseWordMessage,
    GameEndedMessage,
    GameStartedMessage,
    GuessResultMessage,
    HintUpdateMessage,
    PlayerGuessedMessage,
    RankingEntryPayload,
    RoomStateMessage,
    ScoreUpdateMessage,
    ServerMessage,
    SystemMessage,
    ThumbsUpdateMessage,
    TurnEndedMessage,
    TurnStartedMessage,
    YourWordMessage,
)
from app.schemas.ws import ChatMessagePayload as ChatMessageSchemaPayload
from app.schemas.ws import ChooseWordPayload as ChooseWordSchemaPayload
from app.schemas.ws import GameEndedPayload as GameEndedSchemaPayload
from app.schemas.ws import GameStartedPayload as GameStartedSchemaPayload
from app.schemas.ws import GuessResultPayload as GuessResultSchemaPayload
from app.schemas.ws import HintUpdatePayload as HintUpdateSchemaPayload
from app.schemas.ws import PlayerGuessedPayload as PlayerGuessedSchemaPayload
from app.schemas.ws import ScoreUpdatePayload as ScoreUpdateSchemaPayload
from app.schemas.ws import SystemMessagePayload as SystemMessageSchemaPayload
from app.schemas.ws import ThumbsUpdatePayload as ThumbsUpdateSchemaPayload
from app.schemas.ws import TurnEndedPayload as TurnEndedSchemaPayload
from app.schemas.ws import TurnStartedPayload as TurnStartedSchemaPayload
from app.schemas.ws import YourWordPayload as YourWordSchemaPayload
from app.services.game_runner import Clock, GameRunner, utc_now
from app.services.snapshots import build_canvas_state, build_room_state
from app.store.base import RoomStore
from app.ws.manager import ConnectionManager


def _to_server_message(event: Event) -> ServerMessage:
    payload = event.payload
    if event.type == "game_started":
        assert isinstance(payload, GameStartedPayload)
        return GameStartedMessage(
            payload=GameStartedSchemaPayload(total_rounds=payload.total_rounds)
        )
    if event.type == "choose_word":
        assert isinstance(payload, ChooseWordPayload)
        return ChooseWordMessage(
            payload=ChooseWordSchemaPayload(
                choices=list(payload.choices),
                ends_at_ms=payload.ends_at_ms,
                server_now_ms=payload.server_now_ms,
            )
        )
    if event.type == "turn_started":
        assert isinstance(payload, TurnStartedPayload)
        return TurnStartedMessage(
            payload=TurnStartedSchemaPayload(
                round=payload.round,
                total_rounds=payload.total_rounds,
                drawer_sid=payload.drawer_sid,
                pattern=payload.pattern,
                ends_at_ms=payload.ends_at_ms,
                server_now_ms=payload.server_now_ms,
            )
        )
    if event.type == "your_word":
        assert isinstance(payload, YourWordPayload)
        return YourWordMessage(payload=YourWordSchemaPayload(word=payload.word))
    if event.type == "turn_ended":
        assert isinstance(payload, TurnEndedPayload)
        return TurnEndedMessage(
            payload=TurnEndedSchemaPayload(
                word=payload.word,
                deltas=dict(payload.deltas),
                scores=dict(payload.scores),
            )
        )
    if event.type == "guess_result":
        assert isinstance(payload, GuessResultPayload)
        return GuessResultMessage(
            payload=GuessResultSchemaPayload(result=payload.result)
        )
    if event.type == "player_guessed":
        assert isinstance(payload, PlayerGuessedPayload)
        return PlayerGuessedMessage(payload=PlayerGuessedSchemaPayload(sid=payload.sid))
    if event.type == "score_update":
        assert isinstance(payload, ScoreUpdatePayload)
        return ScoreUpdateMessage(
            payload=ScoreUpdateSchemaPayload(scores=dict(payload.scores))
        )
    if event.type == "hint_update":
        assert isinstance(payload, HintUpdatePayload)
        return HintUpdateMessage(
            payload=HintUpdateSchemaPayload(pattern=payload.pattern)
        )
    if event.type == "chat_message":
        assert isinstance(payload, ChatMessagePayload)
        return ChatMessage(
            payload=ChatMessageSchemaPayload(
                id=payload.id,
                sid=payload.sid,
                nickname=payload.nickname,
                text=payload.text,
                channel=payload.channel,
            )
        )
    if event.type == "system_message":
        assert isinstance(payload, SystemMessagePayload)
        return SystemMessage(
            payload=SystemMessageSchemaPayload(
                id=payload.id,
                kind=payload.kind,
                text=payload.text,
            )
        )
    if event.type == "thumbs_update":
        assert isinstance(payload, ThumbsUpdatePayload)
        return ThumbsUpdateMessage(
            payload=ThumbsUpdateSchemaPayload(count=payload.count)
        )
    if event.type == "game_ended":
        assert isinstance(payload, GameEndedPayload)
        return GameEndedMessage(
            payload=GameEndedSchemaPayload(
                ranking=[
                    RankingEntryPayload(
                        sid=entry.sid,
                        nickname=entry.nickname,
                        score=entry.score,
                        thumbs=entry.thumbs,
                        rank=entry.rank,
                    )
                    for entry in payload.ranking
                ],
                ends_at_ms=payload.ends_at_ms,
                server_now_ms=payload.server_now_ms,
            )
        )
    if event.type == "canvas_stroke_started":
        assert isinstance(payload, canvas_game.StrokeStarted)
        return CanvasStrokeStartedMessage(
            payload=CanvasStrokeStartedPayload(
                kind=payload.kind,
                ink=payload.ink,
                size=payload.size,
                point=point_to_payload(payload.point),
            )
        )
    if event.type == "canvas_stroke_points":
        assert isinstance(payload, canvas_game.StrokePoints)
        return CanvasStrokePointsMessage(
            payload=CanvasStrokePointsPayload(
                points=[point_to_payload(point) for point in payload.points]
            )
        )
    if event.type == "canvas_stroke_ended":
        assert isinstance(payload, canvas_game.StrokeEnded)
        return CanvasStrokeEndedMessage(
            payload=CanvasStrokeEndedPayload(cancel=payload.cancel)
        )
    if event.type == "canvas_op_applied":
        assert isinstance(payload, canvas_game.OpApplied)
        return CanvasOpAppliedMessage(
            payload=CanvasOpAppliedPayload(op=draw_operation_to_payload(payload.op))
        )
    if event.type == "canvas_undone":
        return CanvasUndoneMessage(payload=CanvasUndonePayload())
    raise ValueError(f"Unknown server event type: {event.type}")


class GameService:
    """Coordinates pure game rules, per-room timers, and event delivery."""

    def __init__(
        self,
        store: RoomStore,
        manager: ConnectionManager,
        *,
        now: Clock = utc_now,
        rng_factory: Callable[[], random.Random] = random.Random,
    ) -> None:
        self._store = store
        self._manager = manager
        self._now = now
        self._rng = rng_factory()
        self._runners: dict[str, GameRunner] = {}

    async def close(self) -> None:
        runners = list(self._runners.values())
        self._runners.clear()
        for runner in runners:
            await runner.cancel_all()

    async def close_room(self, room_code: str) -> None:
        runner = self._runners.pop(room_code, None)
        if runner is not None:
            await runner.cancel_all()

    def get_runner(self, room_code: str) -> GameRunner | None:
        return self._runners.get(room_code)

    def _runner_for(self, room_code: str) -> GameRunner:
        runner = self._runners.get(room_code)
        if runner is None:
            runner = GameRunner(room_code, self._store, now=self._now)
            self._runners[room_code] = runner
        return runner

    def _sync_runner_locked(self, room: Room) -> None:
        runner = self._runners.get(room.code)
        game = room.game
        if room.phase == PHASE_LOBBY or game is None or game.phase_deadline is None:
            if runner is not None:
                runner.cancel_phase()
                runner.cancel_hints()
            return
        if runner is None:
            runner = self._runner_for(room.code)
        room_code = room.code
        runner.schedule(
            game.phase_deadline,
            lambda: self._handle_phase_deadline(room_code),
        )
        if (
            room.phase == PHASE_DRAWING
            and game.turn_started_at is not None
            and game.word is not None
        ):
            all_deadlines = reveal_deadlines(
                game.turn_started_at,
                float(room.settings.draw_time),
                len(game.reveal_order),
            )
            hint_deadlines = all_deadlines[len(game.revealed_indices) :]
        else:
            hint_deadlines = []
        runner.schedule_hints(
            hint_deadlines,
            lambda: self._handle_hint_deadline(room_code),
        )

    async def _handle_phase_deadline(self, room_code: str) -> None:
        room = await self._store.get(room_code)
        if room is None or room.game is None or room.phase == PHASE_LOBBY:
            return
        now = self._now()
        events = engine.advance(room, now, self._rng)
        self._sync_runner_locked(room)
        await self._dispatch_locked(room, events, now)

    async def _handle_hint_deadline(self, room_code: str) -> None:
        room = await self._store.get(room_code)
        if room is None:
            return
        events = engine.reveal_next_hint(room)
        self._sync_runner_locked(room)
        if not events:
            return
        await self._dispatch_locked(room, events)

    async def _dispatch_locked(
        self, room: Room, events: list[Event], now: datetime | None = None
    ) -> None:
        for event in events:
            if event.type == "room_state":
                snapshot_now = now if now is not None else self._now()
                for sid in list(room.players):
                    await self._manager.send_to_room(
                        room.code,
                        sid,
                        RoomStateMessage(
                            payload=build_room_state(room, sid, snapshot_now)
                        ),
                    )
                continue
            message = _to_server_message(event)
            if event.scope == SCOPE_ALL:
                await self._manager.broadcast(room.code, message)
            elif event.scope == SCOPE_DRAWER:
                if room.game is not None:
                    await self._manager.send_to_room(
                        room.code, room.game.drawer_sid, message
                    )
            elif event.scope == SCOPE_GUESSERS:
                if room.game is not None:
                    for sid in list(room.players):
                        if sid != room.game.drawer_sid:
                            await self._manager.send_to_room(room.code, sid, message)
            elif event.scope == SCOPE_PRIVATE:
                if room.game is not None:
                    allowed = {room.game.drawer_sid, *room.game.guessed}
                    for sid in list(room.players):
                        if sid in allowed:
                            await self._manager.send_to_room(room.code, sid, message)
            elif event.scope.startswith("sid:"):
                await self._manager.send_to_room(room.code, event.scope[4:], message)

    async def send_events(self, room_code: str, events: list[Event]) -> None:
        if not events:
            return
        try:
            async with self._store.lock(room_code):
                room = await self._store.get(room_code)
                if room is None:
                    return
                await self._dispatch_locked(room, events)
        except KeyError:
            return

    async def start_game(self, room_code: str, actor_sid: str) -> None:
        try:
            async with self._store.lock(room_code):
                room = await self._store.get(room_code)
                if room is None:
                    raise RoomNotFoundError()
                validate_start_game(room, actor_sid)
                now = self._now()
                events = engine.start_game(room, now, self._rng)
                self._sync_runner_locked(room)
                await self._dispatch_locked(room, events, now)
        except KeyError as exc:
            raise RoomNotFoundError() from exc

    async def pick_word(self, room_code: str, actor_sid: str, index: int) -> None:
        try:
            async with self._store.lock(room_code):
                room = await self._store.get(room_code)
                if room is None:
                    raise RoomNotFoundError()
                now = self._now()
                events = engine.pick_word(room, actor_sid, index, now, self._rng)
                self._sync_runner_locked(room)
                await self._dispatch_locked(room, events, now)
        except KeyError as exc:
            raise RoomNotFoundError() from exc

    async def send_message(self, room_code: str, actor_sid: str, text: str) -> None:
        try:
            async with self._store.lock(room_code):
                room = await self._store.get(room_code)
                if room is None:
                    raise RoomNotFoundError()
                now = self._now()
                events = route_message(room, actor_sid, text, now, censor=censor_text)
                self._sync_runner_locked(room)
                await self._dispatch_locked(room, events, now)
        except KeyError as exc:
            raise RoomNotFoundError() from exc

    async def thumbs_up(self, room_code: str, actor_sid: str) -> None:
        try:
            async with self._store.lock(room_code):
                room = await self._store.get(room_code)
                if room is None:
                    raise RoomNotFoundError()
                events = engine.cast_thumbs(room, actor_sid)
                await self._dispatch_locked(room, events)
        except KeyError as exc:
            raise RoomNotFoundError() from exc

    async def _mutate_canvas(
        self,
        room_code: str,
        actor_sid: str,
        action: Callable[[GameState], list[Event]],
    ) -> None:
        try:
            async with self._store.lock(room_code):
                room = await self._store.get(room_code)
                if room is None or room.game is None:
                    raise RoomNotFoundError()
                engine.require_canvas_drawer(room, actor_sid)
                events = action(room.game)
                await self._dispatch_locked(room, events)
        except KeyError as exc:
            raise RoomNotFoundError() from exc

    async def stroke_start(
        self,
        room_code: str,
        actor_sid: str,
        kind: Literal["stroke", "erase"],
        ink: int | None,
        size: canvas_game.BrushSize,
        point: canvas_game.Point,
    ) -> None:
        await self._mutate_canvas(
            room_code,
            actor_sid,
            lambda game: canvas_game.start_stroke(game.canvas, kind, ink, size, point),
        )

    async def stroke_points(
        self,
        room_code: str,
        actor_sid: str,
        points: list[canvas_game.Point],
    ) -> None:
        await self._mutate_canvas(
            room_code,
            actor_sid,
            lambda game: canvas_game.add_points(game.canvas, points),
        )

    async def stroke_end(self, room_code: str, actor_sid: str, cancel: bool) -> None:
        await self._mutate_canvas(
            room_code,
            actor_sid,
            lambda game: canvas_game.end_stroke(game.canvas, cancel=cancel),
        )

    async def canvas_op(
        self,
        room_code: str,
        actor_sid: str,
        op: canvas_game.DrawOperation,
    ) -> None:
        await self._mutate_canvas(
            room_code,
            actor_sid,
            lambda game: canvas_game.apply_op(game.canvas, op),
        )

    async def canvas_undo(self, room_code: str, actor_sid: str) -> None:
        await self._mutate_canvas(
            room_code,
            actor_sid,
            lambda game: canvas_game.apply_undo(game.canvas),
        )

    async def request_canvas(self, room_code: str, sid: str) -> None:
        try:
            async with self._store.lock(room_code):
                room = await self._store.get(room_code)
                if room is None:
                    raise RoomNotFoundError()
                await self._manager.send_to_room(
                    room_code,
                    sid,
                    CanvasStateMessage(payload=build_canvas_state(room)),
                )
        except KeyError as exc:
            raise RoomNotFoundError() from exc

    def on_player_joined_locked(self, room: Room, player: Player) -> None:
        engine.handle_player_joined(room, player)

    def on_player_left_locked(self, room: Room, sid: str) -> list[Event]:
        events = engine.handle_player_left(room, sid, self._now())
        self._sync_runner_locked(room)
        return events

    def on_room_empty_locked(self, room: Room) -> None:
        engine.reset_to_lobby(room)
        runner = self._runners.get(room.code)
        if runner is not None:
            runner.cancel_phase()
            runner.cancel_hints()
