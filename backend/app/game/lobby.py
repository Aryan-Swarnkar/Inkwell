from app.game.models import Player, Room


class LobbyActionError(Exception):
    """Base domain error for rejected lobby actions."""

    code: str = "lobby_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class LobbyNotHostError(LobbyActionError):
    code = "not_host"

    def __init__(self, message: str = "Only the host can do that.") -> None:
        super().__init__(message)


class InvalidKickTargetError(LobbyActionError):
    code = "invalid_target"

    def __init__(self, message: str = "You cannot remove yourself.") -> None:
        super().__init__(message)


class PlayerNotFoundError(LobbyActionError):
    code = "player_not_found"

    def __init__(self, message: str = "That player is not in this room.") -> None:
        super().__init__(message)


class NotEnoughPlayersError(LobbyActionError):
    code = "not_enough_players"

    def __init__(
        self, message: str = "At least 2 players are needed to start the game."
    ) -> None:
        super().__init__(message)


class GameNotAvailableError(LobbyActionError):
    code = "game_not_available"

    def __init__(self, message: str = "The game is not available yet.") -> None:
        super().__init__(message)


class KickedFromRoomError(Exception):
    """Raised when a kicked session tries to rejoin a room."""


def validate_start_game(room: Room, actor_sid: str) -> None:
    if room.host_sid != actor_sid:
        raise LobbyNotHostError("Only the host can start the game.")
    if len(room.players) < 2:
        raise NotEnoughPlayersError()


def kick_player(room: Room, actor_sid: str, target_sid: str) -> Player:
    if room.host_sid != actor_sid:
        raise LobbyNotHostError("Only the host can remove players.")
    if target_sid == actor_sid:
        raise InvalidKickTargetError()
    target = room.players.get(target_sid)
    if target is None:
        raise PlayerNotFoundError()
    room.kicked_sids.add(target_sid)
    del room.players[target_sid]
    return target
