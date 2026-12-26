import secrets

from app.game.models import Player, Room

ROOM_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
ROOM_CODE_LENGTH = 6


def normalize_code(code: str) -> str:
    return code.strip().upper()


def generate_code() -> str:
    return "".join(secrets.choice(ROOM_CODE_ALPHABET) for _ in range(ROOM_CODE_LENGTH))


def unique_nickname(room: Room, nickname: str) -> str:
    existing = {player.nickname for player in room.players.values()}
    if nickname not in existing:
        return nickname

    suffix = 2
    while f"{nickname} ({suffix})" in existing:
        suffix += 1
    return f"{nickname} ({suffix})"


def add_player(room: Room, player: Player) -> Player:
    """Add a player, reusing the slot for an existing session id.

    Reusing the slot keeps join order and score when a replacement connection
    arrives for the same session. New players get a nickname unique in the room.
    """
    existing = room.players.get(player.sid)
    if existing is not None:
        existing.account_id = player.account_id
        existing.connected = player.connected
        return existing

    player.nickname = unique_nickname(room, player.nickname)
    room.players[player.sid] = player
    return player


def remove_player(room: Room, sid: str) -> Player | None:
    return room.players.pop(sid, None)


def next_host(room: Room) -> str | None:
    if not room.players:
        return None
    oldest = min(room.players.values(), key=lambda player: player.joined_at)
    return oldest.sid
