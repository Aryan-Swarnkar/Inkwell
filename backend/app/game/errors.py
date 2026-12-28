class GameRuleError(Exception):
    """Base domain error for rejected game actions."""

    code: str = "game_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class WrongPhaseError(GameRuleError):
    code = "wrong_phase"

    def __init__(
        self, message: str = "That action is not allowed in this phase."
    ) -> None:
        super().__init__(message)


class NotDrawerError(GameRuleError):
    code = "not_drawer"

    def __init__(self, message: str = "Only the drawer can do that.") -> None:
        super().__init__(message)


class InvalidChoiceError(GameRuleError):
    code = "invalid_choice"

    def __init__(self, message: str = "Choose one of the offered words.") -> None:
        super().__init__(message)


class NotAllowedError(GameRuleError):
    code = "not_allowed"

    def __init__(self, message: str = "You cannot do that right now.") -> None:
        super().__init__(message)


class AlreadyVotedError(GameRuleError):
    code = "already_voted"

    def __init__(self, message: str = "You already voted for this drawing.") -> None:
        super().__init__(message)


class EmptyMessageError(GameRuleError):
    code = "empty_message"

    def __init__(self, message: str = "Type a message first.") -> None:
        super().__init__(message)


class MessageTooLongError(GameRuleError):
    code = "message_too_long"

    def __init__(
        self, message: str = "Messages can be 100 characters at most."
    ) -> None:
        super().__init__(message)
