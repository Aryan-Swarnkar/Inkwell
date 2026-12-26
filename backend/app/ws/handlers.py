from app.schemas.ws import EmptyPayload, HelloOkMessage, HelloOkPayload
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
