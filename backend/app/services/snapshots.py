from datetime import datetime

from app.game.chat import can_see_private_channel
from app.game.events import to_ms
from app.game.hints import build_pattern
from app.game.models import Player, Room
from app.game.settings import RoomSettings
from app.game.state import (
    PHASE_CHOOSING_WORD,
    PHASE_DRAWING,
    PHASE_LOBBY,
    PHASE_TURN_END,
)
from app.schemas.canvas import (
    CanvasStatePayload,
    operation_to_payload,
    stroke_operation_to_payload,
)
from app.schemas.ws import (
    ChatMessagePayload,
    PlayerPayload,
    RoomSettingsPayload,
    RoomStatePayload,
)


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
    choices: list[str] | None = None
    guessed_sids: list[str] = []
    if game is not None:
        if game.word is not None:
            if recipient_sid == game.drawer_sid:
                word = game.word
            else:
                pattern = build_pattern(game.word, game.revealed_indices)
        if (
            room.phase == PHASE_CHOOSING_WORD
            and recipient_sid == game.drawer_sid
            and game.choices
        ):
            choices = list(game.choices)
        guessed_sids = [sid for sid in game.guessed if sid in room.players]
    ends_at_ms = (
        to_ms(game.phase_deadline)
        if game is not None and game.phase_deadline is not None
        else None
    )
    settings = settings_payload(room.settings)
    if room.phase != PHASE_LOBBY:
        # Custom words can be the secret word; keep the list out of in-game
        # snapshots. Settings are locked during a game, so the lobby snapshot
        # already gave everyone the list.
        settings = settings.model_copy(update={"custom_words": []})
    show_private = can_see_private_channel(room, recipient_sid)
    chat_history = [
        ChatMessagePayload(
            id=message.id,
            sid=message.sid,
            nickname=message.nickname,
            text=message.text,
            channel=message.channel,
        )
        for message in room.chat
        if message.channel == "public" or show_private
    ]
    return RoomStatePayload(
        code=room.code,
        host_sid=room.host_sid,
        phase=room.phase,
        max_players=room.settings.max_players,
        settings=settings,
        players=[player_payload(player) for player in room.players.values()],
        you=recipient_sid,
        round=game.round if game is not None else None,
        total_rounds=game.total_rounds if game is not None else None,
        drawer_sid=game.drawer_sid if game is not None else None,
        pattern=pattern,
        word=word,
        choices=choices,
        guessed_sids=guessed_sids,
        scores={sid: player.score for sid, player in room.players.items()},
        chat_history=chat_history,
        ends_at_ms=ends_at_ms,
        server_now_ms=to_ms(now),
    )


def build_canvas_state(room: Room) -> CanvasStatePayload:
    """Build the canvas snapshot; outside a live turn the canvas is empty."""
    game = room.game
    if game is None or room.phase not in {PHASE_DRAWING, PHASE_TURN_END}:
        return CanvasStatePayload(operations=[], active_stroke=None)
    return CanvasStatePayload(
        operations=[operation_to_payload(op) for op in game.canvas.operations],
        active_stroke=(
            stroke_operation_to_payload(game.canvas.active)
            if game.canvas.active is not None
            else None
        ),
    )
