import asyncio
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from fastapi import Request

from app.core.auth import Identity
from app.core.config import Settings
from app.core.errors import RoomFullError, RoomNotFoundError, RoomsFullError
from app.core.profanity import censor
from app.game.events import Event
from app.game.lobby import KickedFromRoomError, kick_player
from app.game.models import Player, Room
from app.game.rooms import (
    add_player,
    generate_code,
    next_host,
    normalize_code,
    remove_player,
)
from app.game.settings import (
    NotHostError,
    RoomSettings,
    SettingsLockedError,
    validate_settings_patch,
)
from app.schemas.ws import PlayerPayload, RoomStatePayload
from app.services.snapshots import build_room_state, player_payload
from app.store.base import RoomStore

if TYPE_CHECKING:
    from app.services.game import GameService


@dataclass(frozen=True, slots=True)
class RoomInfo:
    code: str
    player_count: int
    max_players: int


@dataclass(frozen=True, slots=True)
class JoinOutcome:
    room_state: RoomStatePayload
    joined_player: PlayerPayload | None


@dataclass(frozen=True, slots=True)
class LeaveOutcome:
    new_host_sid: str | None
    game_events: list[Event] = field(default_factory=list)


class RoomsService:
    """Coordinates live room lifecycle through the RoomStore."""

    def __init__(
        self,
        store: RoomStore,
        settings: Settings,
        game: "GameService | None" = None,
    ) -> None:
        self._store = store
        self._settings = settings
        self._game = game
        # Serializes the live-room cap and code uniqueness across creates.
        self._create_lock = asyncio.Lock()

    async def create_room(self, identity: Identity) -> Room:
        async with self._create_lock:
            codes = await self._store.list_codes()
            if len(codes) >= self._settings.max_live_rooms:
                raise RoomsFullError()

            while True:
                room = Room(
                    code=generate_code(),
                    host_sid=identity.sid,
                    created_at=datetime.now(UTC),
                )
                try:
                    await self._store.create(room)
                except ValueError:
                    continue
                # A freshly created room has no connected players yet. The
                # timer is cancelled when someone joins before it fires.
                await self._store.schedule_delete(
                    room.code, self._settings.room_empty_delete_seconds
                )
                return room

    async def get_room_info(self, code: str) -> RoomInfo:
        normalized = normalize_code(code)
        try:
            async with self._store.lock(normalized):
                room = await self._store.get(normalized)
                if room is None:
                    raise RoomNotFoundError()
                return RoomInfo(
                    code=room.code,
                    player_count=len(room.players),
                    max_players=room.settings.max_players,
                )
        except KeyError as exc:
            raise RoomNotFoundError() from exc

    async def join_room(self, code: str, identity: Identity) -> JoinOutcome:
        normalized = normalize_code(code)
        try:
            async with self._store.lock(normalized):
                room = await self._store.get(normalized)
                if room is None:
                    raise RoomNotFoundError()
                if identity.sid in room.kicked_sids:
                    raise KickedFromRoomError()

                existing = room.players.get(identity.sid)
                joined_player: PlayerPayload | None = None
                now = datetime.now(UTC)
                if existing is None:
                    if len(room.players) >= room.settings.max_players:
                        raise RoomFullError()
                    if not room.players:
                        if room.host_sid == "":
                            room.host_sid = identity.sid
                        if self._game is not None and room.phase != "lobby":
                            self._game.on_room_empty_locked(room)
                    player = add_player(
                        room,
                        Player(
                            sid=identity.sid,
                            # Censor before add_player adds any duplicate suffix,
                            # so " (2)" is appended after masking.
                            nickname=censor(identity.nickname),
                            joined_at=now,
                            account_id=identity.account_id,
                            connected=True,
                        ),
                    )
                    if self._game is not None:
                        self._game.on_player_joined_locked(room, player)
                    joined_player = player_payload(player)
                else:
                    existing.connected = True
                    existing.account_id = identity.account_id

                await self._store.cancel_delete(normalized)
                room_state = build_room_state(room, identity.sid, now)
                return JoinOutcome(
                    room_state=room_state,
                    joined_player=joined_player,
                )
        except KeyError as exc:
            raise RoomNotFoundError() from exc

    async def leave_room(self, code: str, sid: str) -> LeaveOutcome | None:
        normalized = normalize_code(code)
        try:
            async with self._store.lock(normalized):
                room = await self._store.get(normalized)
                if room is None:
                    return None
                removed = remove_player(room, sid)
                if removed is None:
                    return None

                new_host_sid: str | None = None
                if room.host_sid == sid:
                    promoted = next_host(room)
                    if promoted is None:
                        room.host_sid = ""
                    else:
                        room.host_sid = promoted
                        new_host_sid = promoted

                game_events: list[Event] = []
                if self._game is not None:
                    game_events = self._game.on_player_left_locked(room, sid)
                if not room.players:
                    if self._game is not None:
                        self._game.on_room_empty_locked(room)
                        await self._game.close_room(normalized)
                    await self._store.schedule_delete(
                        normalized, self._settings.room_empty_delete_seconds
                    )
                return LeaveOutcome(
                    new_host_sid=new_host_sid,
                    game_events=game_events,
                )
        except KeyError:
            return None

    async def update_settings(
        self,
        code: str,
        sid: str,
        patch: Mapping[str, object],
    ) -> RoomSettings:
        normalized = normalize_code(code)
        try:
            async with self._store.lock(normalized):
                room = await self._store.get(normalized)
                if room is None:
                    raise RoomNotFoundError()
                if room.host_sid != sid:
                    raise NotHostError()
                if room.phase != "lobby":
                    raise SettingsLockedError()
                updated = validate_settings_patch(
                    room.settings, patch, len(room.players)
                )
                # Validation succeeded, so the room changes atomically.
                room.settings = updated
                return updated
        except KeyError as exc:
            raise RoomNotFoundError() from exc

    async def kick_player(
        self, code: str, actor_sid: str, target_sid: str
    ) -> list[Event]:
        normalized = normalize_code(code)
        try:
            async with self._store.lock(normalized):
                room = await self._store.get(normalized)
                if room is None:
                    raise RoomNotFoundError()
                kick_player(room, actor_sid, target_sid)
                if self._game is not None:
                    return self._game.on_player_left_locked(room, target_sid)
                return []
        except KeyError as exc:
            raise RoomNotFoundError() from exc


def get_rooms_service(request: Request) -> RoomsService:
    service: RoomsService = request.app.state.rooms_service
    return service
