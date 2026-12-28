import asyncio
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime

from fastapi import Request

from app.core.auth import Identity
from app.core.config import Settings
from app.core.errors import RoomFullError, RoomNotFoundError, RoomsFullError
from app.game.lobby import (
    GameNotAvailableError,
    KickedFromRoomError,
    kick_player,
    validate_start_game,
)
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
from app.schemas.ws import PlayerPayload, RoomSettingsPayload, RoomStatePayload
from app.store.base import RoomStore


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


def _player_payload(player: Player) -> PlayerPayload:
    return PlayerPayload(
        sid=player.sid,
        nickname=player.nickname,
        score=player.score,
        connected=player.connected,
    )


def _settings_payload(settings: RoomSettings) -> RoomSettingsPayload:
    return RoomSettingsPayload(
        max_players=settings.max_players,
        rounds=settings.rounds,
        draw_time=settings.draw_time,
    )


class RoomsService:
    """Coordinates live room lifecycle through the RoomStore."""

    def __init__(self, store: RoomStore, settings: Settings) -> None:
        self._store = store
        self._settings = settings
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
                if existing is None:
                    if len(room.players) >= room.settings.max_players:
                        raise RoomFullError()
                    if not room.players and not room.host_sid:
                        room.host_sid = identity.sid
                    player = add_player(
                        room,
                        Player(
                            sid=identity.sid,
                            nickname=identity.nickname,
                            joined_at=datetime.now(UTC),
                            account_id=identity.account_id,
                            connected=True,
                        ),
                    )
                    joined_player = _player_payload(player)
                else:
                    existing.connected = True
                    existing.account_id = identity.account_id
                    player = existing

                await self._store.cancel_delete(normalized)
                room_state = RoomStatePayload(
                    code=room.code,
                    host_sid=room.host_sid,
                    phase=room.phase,
                    max_players=room.settings.max_players,
                    settings=_settings_payload(room.settings),
                    players=[
                        _player_payload(member) for member in room.players.values()
                    ],
                    you=identity.sid,
                )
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

                if not room.players:
                    await self._store.schedule_delete(
                        normalized, self._settings.room_empty_delete_seconds
                    )
                return LeaveOutcome(new_host_sid=new_host_sid)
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

    async def kick_player(self, code: str, actor_sid: str, target_sid: str) -> None:
        normalized = normalize_code(code)
        try:
            async with self._store.lock(normalized):
                room = await self._store.get(normalized)
                if room is None:
                    raise RoomNotFoundError()
                kick_player(room, actor_sid, target_sid)
        except KeyError as exc:
            raise RoomNotFoundError() from exc

    async def start_game(self, code: str, actor_sid: str) -> None:
        normalized = normalize_code(code)
        try:
            async with self._store.lock(normalized):
                room = await self._store.get(normalized)
                if room is None:
                    raise RoomNotFoundError()
                validate_start_game(room, actor_sid)
                raise GameNotAvailableError()
        except KeyError as exc:
            raise RoomNotFoundError() from exc


def get_rooms_service(request: Request) -> RoomsService:
    service: RoomsService = request.app.state.rooms_service
    return service
