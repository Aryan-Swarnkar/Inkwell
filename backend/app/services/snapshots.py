from datetime import datetime

from app.game.events import to_ms
from app.game.hints import build_pattern
from app.game.models import Player, Room
from app.game.settings import RoomSettings
from app.schemas.ws import PlayerPayload, RoomSettingsPayload, RoomStatePayload


def player_payload(player: Player) -> PlayerPayload:
    return PlayerPayload(
        sid=player.sid,
        nickname=player.nickname,
        score=player.score,
        connected=player.connected,
    )


def settings_payload(settings: RoomSettings) -> RoomSettingsPayload:
    return RoomSettingsPayload(
        max_players=settings.max_players,
        rounds=settings.rounds,
        draw_time=settings.draw_time,
        custom_words=list(settings.custom_words),
        custom_only=settings.custom_only,
    )


def build_room_state(room: Room, recipient_sid: str, now: datetime) -> RoomStatePayload:
    """Build a room_state snapshot tailored to one recipient.

    Secret words are only included for the current drawer; guessers receive
    the masked pattern instead.
    """
    game = room.game
    pattern: str | None = None
    word: str | None = None
    if game is not None and game.word is not None:
        if recipient_sid == game.drawer_sid:
            word = game.word
        else:
            pattern = build_pattern(game.word, game.revealed_indices)
    ends_at_ms = (
        to_ms(game.phase_deadline)
        if game is not None and game.phase_deadline is not None
        else None
    )
    return RoomStatePayload(
        code=room.code,
        host_sid=room.host_sid,
        phase=room.phase,
        max_players=room.settings.max_players,
        settings=settings_payload(room.settings),
        players=[player_payload(player) for player in room.players.values()],
        you=recipient_sid,
        round=game.round if game is not None else None,
        total_rounds=game.total_rounds if game is not None else None,
        drawer_sid=game.drawer_sid if game is not None else None,
        pattern=pattern,
        word=word,
        scores={sid: player.score for sid, player in room.players.items()},
        ends_at_ms=ends_at_ms,
        server_now_ms=to_ms(now),
    )
