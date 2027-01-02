from app.game.errors import GameRuleError
from app.game.lobby import LobbyActionError
from app.game.settings import SettingsUpdateError
from app.schemas.canvas import (
    CanvasOpPayload,
    StrokeEndPayload,
    StrokePointsPayload,
    StrokeStartPayload,
    draw_operation_from_payload,
    point_from_payload,
)
from app.schemas.ws import (
    EmptyPayload,
    ErrorMessage,
    ErrorPayload,
    HelloOkMessage,
    HelloOkPayload,
    KickPlayerPayload,
    MutedMessage,
    MutedPayload,
    PickWordPayload,
    PlayerKickedMessage,
    PlayerKickedPayload,
    PlayerLeftMessage,
    PlayerLeftPayload,
    SendMessagePayload,
    SettingsUpdatedMessage,
    UpdateSettingsPayload,
)
from app.services.snapshots import settings_payload
from app.ws.close_codes import WS_CLOSE_KICKED
from app.ws.router import HandlerContext, register_handler


async def _reply_error(ctx: HandlerContext, code: str, message: str) -> None:
    await ctx.reply(ErrorMessage(payload=ErrorPayload(code=code, message=message)))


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
        await _reply_error(ctx, exc.code, exc.message)
        return

    await ctx.manager.broadcast(
        ctx.room,
        SettingsUpdatedMessage(payload=settings_payload(updated)),
    )


@register_handler("kick_player")
async def handle_kick_player(ctx: HandlerContext, payload: KickPlayerPayload) -> None:
    try:
        game_events = await ctx.rooms_service.kick_player(
            ctx.room, ctx.identity.sid, payload.sid
        )
    except LobbyActionError as exc:
        await _reply_error(ctx, exc.code, exc.message)
        return

    await ctx.manager.close(ctx.room, payload.sid, WS_CLOSE_KICKED)
    await ctx.manager.broadcast(
        ctx.room,
        PlayerLeftMessage(payload=PlayerLeftPayload(sid=payload.sid)),
    )
    # Roster updates use player_left; this sender-only acknowledgement confirms
    # the moderation action itself committed rather than a concurrent departure.
    await ctx.reply(PlayerKickedMessage(payload=PlayerKickedPayload(sid=payload.sid)))
    await ctx.game_service.send_events(ctx.room, game_events)


@register_handler("start_game")
async def handle_start_game(ctx: HandlerContext, _payload: EmptyPayload) -> None:
    try:
        await ctx.game_service.start_game(ctx.room, ctx.identity.sid)
    except (LobbyActionError, GameRuleError) as exc:
        await _reply_error(ctx, exc.code, exc.message)


@register_handler("pick_word")
async def handle_pick_word(ctx: HandlerContext, payload: PickWordPayload) -> None:
    try:
        await ctx.game_service.pick_word(ctx.room, ctx.identity.sid, payload.index)
    except GameRuleError as exc:
        await _reply_error(ctx, exc.code, exc.message)


@register_handler("thumbs_up")
async def handle_thumbs_up(ctx: HandlerContext, _payload: EmptyPayload) -> None:
    try:
        await ctx.game_service.thumbs_up(ctx.room, ctx.identity.sid)
    except GameRuleError as exc:
        await _reply_error(ctx, exc.code, exc.message)


@register_handler("send_message")
async def handle_send_message(ctx: HandlerContext, payload: SendMessagePayload) -> None:
    decision = ctx.chat_limiter.check()
    if decision.kind == "muted":
        await ctx.reply(
            MutedMessage(
                payload=MutedPayload(
                    until_ms=decision.until_ms,
                    server_now_ms=decision.server_now_ms,
                )
            )
        )
        return
    if decision.kind == "rate_limited":
        closed = await ctx.record_strike(
            "rate_limited", "You are sending messages too quickly."
        )
        if decision.mute_started and not closed:
            await ctx.reply(
                MutedMessage(
                    payload=MutedPayload(
                        until_ms=decision.until_ms,
                        server_now_ms=decision.server_now_ms,
                    )
                )
            )
        return

    try:
        await ctx.game_service.send_message(ctx.room, ctx.identity.sid, payload.text)
    except GameRuleError as exc:
        await _reply_error(ctx, exc.code, exc.message)


async def _rate_limited(ctx: HandlerContext) -> None:
    await ctx.record_strike(
        "rate_limited", "You are sending drawing updates too quickly."
    )


@register_handler("stroke_start")
async def handle_stroke_start(ctx: HandlerContext, payload: StrokeStartPayload) -> None:
    if not ctx.drawing_limiter.consume():
        await _rate_limited(ctx)
        return
    try:
        await ctx.game_service.stroke_start(
            ctx.room,
            ctx.identity.sid,
            payload.kind,
            payload.ink,
            payload.size,
            point_from_payload(payload.point),
        )
    except GameRuleError as exc:
        await _reply_error(ctx, exc.code, exc.message)


@register_handler("stroke_points")
async def handle_stroke_points(
    ctx: HandlerContext, payload: StrokePointsPayload
) -> None:
    if not ctx.stroke_points_limiter.consume():
        await _rate_limited(ctx)
        return
    try:
        await ctx.game_service.stroke_points(
            ctx.room,
            ctx.identity.sid,
            [point_from_payload(point) for point in payload.points],
        )
    except GameRuleError as exc:
        await _reply_error(ctx, exc.code, exc.message)


@register_handler("stroke_end")
async def handle_stroke_end(ctx: HandlerContext, payload: StrokeEndPayload) -> None:
    if not ctx.drawing_limiter.consume():
        await _rate_limited(ctx)
        return
    try:
        await ctx.game_service.stroke_end(ctx.room, ctx.identity.sid, payload.cancel)
    except GameRuleError as exc:
        await _reply_error(ctx, exc.code, exc.message)


@register_handler("canvas_op")
async def handle_canvas_op(ctx: HandlerContext, payload: CanvasOpPayload) -> None:
    if not ctx.drawing_limiter.consume():
        await _rate_limited(ctx)
        return
    try:
        await ctx.game_service.canvas_op(
            ctx.room,
            ctx.identity.sid,
            draw_operation_from_payload(payload.op),
        )
    except GameRuleError as exc:
        await _reply_error(ctx, exc.code, exc.message)


@register_handler("canvas_undo")
async def handle_canvas_undo(ctx: HandlerContext, _payload: EmptyPayload) -> None:
    if not ctx.drawing_limiter.consume():
        await _rate_limited(ctx)
        return
    try:
        await ctx.game_service.canvas_undo(ctx.room, ctx.identity.sid)
    except GameRuleError as exc:
        await _reply_error(ctx, exc.code, exc.message)


@register_handler("request_canvas")
async def handle_request_canvas(ctx: HandlerContext, _payload: EmptyPayload) -> None:
    if not ctx.request_canvas_limiter.consume():
        await _rate_limited(ctx)
        return
    await ctx.game_service.request_canvas(ctx.room, ctx.identity.sid)
