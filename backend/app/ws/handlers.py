from app.game.lobby import LobbyActionError
from app.game.settings import SettingsUpdateError
from app.schemas.ws import (
    EmptyPayload,
    ErrorMessage,
    ErrorPayload,
    HelloOkMessage,
    HelloOkPayload,
    KickPlayerPayload,
    PlayerKickedMessage,
    PlayerKickedPayload,
    PlayerLeftMessage,
    PlayerLeftPayload,
    RoomSettingsPayload,
    SettingsUpdatedMessage,
    UpdateSettingsPayload,
)
from app.ws.close_codes import WS_CLOSE_KICKED
from app.ws.router import HandlerContext, register_handler


@register_handler("hello")
async def handle_hello(ctx: HandlerContext, _payload: EmptyPayload) -> None:
    await ctx.reply(
        HelloOkMessage(
            payload=HelloOkPayload(
                sid=ctx.identity.sid,
                nickname=ctx.identity.nickname,
                room=ctx.room,
            )
        )
    )


@register_handler("pong")
async def handle_pong(_ctx: HandlerContext, _payload: EmptyPayload) -> None:
    return


@register_handler("update_settings")
async def handle_update_settings(
    ctx: HandlerContext, payload: UpdateSettingsPayload
) -> None:
    patch = payload.model_dump(exclude_unset=True)
    try:
        updated = await ctx.rooms_service.update_settings(
            ctx.room, ctx.identity.sid, patch
        )
    except SettingsUpdateError as exc:
        await ctx.reply(
            ErrorMessage(payload=ErrorPayload(code=exc.code, message=exc.message))
        )
        return

    await ctx.manager.broadcast(
        ctx.room,
        SettingsUpdatedMessage(
            payload=RoomSettingsPayload(
                max_players=updated.max_players,
                rounds=updated.rounds,
                draw_time=updated.draw_time,
            )
        ),
    )


@register_handler("kick_player")
async def handle_kick_player(ctx: HandlerContext, payload: KickPlayerPayload) -> None:
    try:
        await ctx.rooms_service.kick_player(ctx.room, ctx.identity.sid, payload.sid)
    except LobbyActionError as exc:
        await ctx.reply(
            ErrorMessage(payload=ErrorPayload(code=exc.code, message=exc.message))
        )
        return

    await ctx.manager.close(ctx.room, payload.sid, WS_CLOSE_KICKED)
    await ctx.manager.broadcast(
        ctx.room,
        PlayerLeftMessage(payload=PlayerLeftPayload(sid=payload.sid)),
    )
    # Roster updates use player_left; this sender-only acknowledgement confirms
    # the moderation action itself committed rather than a concurrent departure.
    await ctx.reply(PlayerKickedMessage(payload=PlayerKickedPayload(sid=payload.sid)))


@register_handler("start_game")
async def handle_start_game(ctx: HandlerContext, _payload: EmptyPayload) -> None:
    try:
        await ctx.rooms_service.start_game(ctx.room, ctx.identity.sid)
    except LobbyActionError as exc:
        await ctx.reply(
            ErrorMessage(payload=ErrorPayload(code=exc.code, message=exc.message))
        )
        return
