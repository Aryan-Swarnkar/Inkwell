import random
from collections.abc import Sequence
from datetime import datetime, timedelta

from app.game.errors import (
    InvalidChoiceError,
    NotDrawerError,
    WrongPhaseError,
)
from app.game.events import (
    SCOPE_ALL,
    SCOPE_DRAWER,
    ChooseWordPayload,
    Event,
    GameEndedPayload,
    GameStartedPayload,
    RankingEntry,
    TurnEndedPayload,
    TurnStartedPayload,
    YourWordPayload,
    to_ms,
)
from app.game.hints import build_pattern
from app.game.lobby import NotEnoughPlayersError
from app.game.models import Player, Room
from app.game.state import (
    CHOOSING_WORD_SECONDS,
    GAME_END_SECONDS,
    PHASE_CHOOSING_WORD,
    PHASE_DRAWING,
    PHASE_GAME_END,
    PHASE_LOBBY,
    PHASE_TURN_END,
    TURN_END_SECONDS,
    WORD_CHOICE_COUNT,
    GameState,
)
from app.game.words import get_builtin_words, pick_choices


def _scores(room: Room) -> dict[str, int]:
    return {sid: player.score for sid, player in room.players.items()}


def compute_ranking(room: Room) -> tuple[RankingEntry, ...]:
    """Rank players by score descending. Tied scores share a rank."""
    ordered = sorted(
        room.players.values(),
        key=lambda player: -player.score,
    )
    ranking: list[RankingEntry] = []
    previous_score: int | None = None
    previous_rank = 0
    for index, player in enumerate(ordered, start=1):
        rank = previous_rank if player.score == previous_score else index
        ranking.append(
            RankingEntry(
                sid=player.sid,
                nickname=player.nickname,
                score=player.score,
                rank=rank,
            )
        )
        previous_score = player.score
        previous_rank = rank
    return tuple(ranking)


def reset_to_lobby(room: Room) -> None:
    """Clear any game state and return the room to the lobby."""
    for player in room.players.values():
        player.score = 0
    room.game = None
    room.phase = PHASE_LOBBY


def _turn_deltas(room: Room) -> dict[str, int]:
    deltas = {sid: 0 for sid in room.players}
    game = room.game
    if game is None:
        return deltas
    for sid, points in game.guessed.items():
        if sid in deltas:
            deltas[sid] = points
    if game.drawer_sid in deltas and game.drawer_points:
        deltas[game.drawer_sid] += game.drawer_points
    return deltas


def _start_game_end(room: Room, now: datetime) -> list[Event]:
    game = room.game
    if game is None:
        return []
    if room.phase == PHASE_GAME_END:
        return []
    room.phase = PHASE_GAME_END
    game.phase_deadline = now + timedelta(seconds=GAME_END_SECONDS)
    return [
        Event(
            scope=SCOPE_ALL,
            type="game_ended",
            payload=GameEndedPayload(ranking=compute_ranking(room)),
        )
    ]


def _enter_choosing_word(
    room: Room,
    drawer_sid: str,
    now: datetime,
    rng: random.Random,
) -> list[Event]:
    game = room.game
    if game is None:
        raise WrongPhaseError("No game is running.")
    if len(set(game.word_pool)) < WORD_CHOICE_COUNT:
        raise WrongPhaseError("The word pool is not ready.")

    game.drawer_sid = drawer_sid
    game.choices = pick_choices(game.word_pool, game.used_words, rng, WORD_CHOICE_COUNT)
    game.word = None
    game.guessed = {}
    game.drawer_points = 0
    game.turn_started_at = None
    game.revealed_indices = []
    game.reveal_order = []
    room.phase = PHASE_CHOOSING_WORD
    deadline = now + timedelta(seconds=CHOOSING_WORD_SECONDS)
    game.phase_deadline = deadline
    return [
        Event(
            scope=SCOPE_DRAWER,
            type="choose_word",
            payload=ChooseWordPayload(
                choices=tuple(game.choices),
                ends_at_ms=to_ms(deadline),
                server_now_ms=to_ms(now),
            ),
        )
    ]


def _select_next_drawer(
    room: Room,
    now: datetime,
    rng: random.Random,
) -> list[Event]:
    game = room.game
    if game is None:
        return []
    if len(room.players) < 2:
        return _start_game_end(room, now)

    game.turn_index += 1
    while game.turn_index < len(game.turn_order):
        candidate = game.turn_order[game.turn_index]
        if candidate in room.players:
            return _enter_choosing_word(room, candidate, now, rng)
        game.turn_index += 1

    if game.round >= game.total_rounds:
        return _start_game_end(room, now)

    game.round += 1
    game.turn_order = list(room.players.keys())
    game.turn_index = 0
    while game.turn_index < len(game.turn_order):
        candidate = game.turn_order[game.turn_index]
        if candidate in room.players:
            return _enter_choosing_word(room, candidate, now, rng)
        game.turn_index += 1
    return _start_game_end(room, now)


def start_game(
    room: Room,
    now: datetime,
    rng: random.Random,
    word_pool: Sequence[str] | None = None,
) -> list[Event]:
    if room.phase != PHASE_LOBBY:
        raise WrongPhaseError("The game can only start from the lobby.")
    if len(room.players) < 2:
        raise NotEnoughPlayersError()
    pool = tuple(
        dict.fromkeys(word_pool if word_pool is not None else get_builtin_words())
    )
    if len(pool) < WORD_CHOICE_COUNT:
        raise WrongPhaseError("The word pool is not ready.")

    for player in room.players.values():
        player.score = 0
    room.game = GameState(
        round=1,
        total_rounds=room.settings.rounds,
        turn_order=list(room.players.keys()),
        turn_index=0,
        word_pool=pool,
    )
    events: list[Event] = [
        Event(
            scope=SCOPE_ALL,
            type="game_started",
            payload=GameStartedPayload(total_rounds=room.settings.rounds),
        )
    ]
    first_drawer = room.game.turn_order[0]
    events.extend(_enter_choosing_word(room, first_drawer, now, rng))
    return events


def _start_drawing(room: Room, now: datetime) -> list[Event]:
    game = room.game
    if game is None or game.word is None:
        raise WrongPhaseError("No word has been chosen.")
    game.turn_started_at = now
    deadline = now + timedelta(seconds=room.settings.draw_time)
    game.phase_deadline = deadline
    room.phase = PHASE_DRAWING
    return [
        Event(
            scope=SCOPE_DRAWER,
            type="your_word",
            payload=YourWordPayload(word=game.word),
        ),
        Event(
            scope=SCOPE_ALL,
            type="turn_started",
            payload=TurnStartedPayload(
                round=game.round,
                total_rounds=game.total_rounds,
                drawer_sid=game.drawer_sid,
                pattern=build_pattern(game.word, game.revealed_indices),
                ends_at_ms=to_ms(deadline),
                server_now_ms=to_ms(now),
            ),
        ),
    ]


def pick_word(
    room: Room,
    actor_sid: str,
    index: int,
    now: datetime,
    rng: random.Random,
) -> list[Event]:
    _ = rng
    game = room.game
    if game is None or room.phase != PHASE_CHOOSING_WORD:
        raise WrongPhaseError("A word cannot be chosen right now.")
    if actor_sid != game.drawer_sid:
        raise NotDrawerError("Only the drawer can choose a word.")
    if index < 0 or index >= len(game.choices):
        raise InvalidChoiceError()

    chosen = game.choices[index]
    game.word = chosen
    game.used_words.add(chosen)
    return _start_drawing(room, now)


def end_turn(room: Room, now: datetime) -> list[Event]:
    game = room.game
    if game is None or room.phase not in {PHASE_CHOOSING_WORD, PHASE_DRAWING}:
        return []
    room.phase = PHASE_TURN_END
    game.phase_deadline = now + timedelta(seconds=TURN_END_SECONDS)
    return [
        Event(
            scope=SCOPE_ALL,
            type="turn_ended",
            payload=TurnEndedPayload(
                word=game.word,
                deltas=_turn_deltas(room),
                scores=_scores(room),
            ),
        )
    ]


def advance(
    room: Room,
    now: datetime,
    rng: random.Random,
) -> list[Event]:
    game = room.game
    if room.phase == PHASE_CHOOSING_WORD:
        if game is None:
            return []
        if game.drawer_sid not in room.players:
            return end_turn(room, now)
        return pick_word(room, game.drawer_sid, 0, now, rng)
    if room.phase == PHASE_DRAWING:
        return end_turn(room, now)
    if room.phase == PHASE_TURN_END:
        if game is None:
            return []
        return _select_next_drawer(room, now, rng)
    if room.phase == PHASE_GAME_END:
        reset_to_lobby(room)
        return [Event(scope=SCOPE_ALL, type="room_state", payload=None)]
    return []


def handle_player_joined(room: Room, player: Player) -> list[Event]:
    if room.game is not None and room.phase != PHASE_LOBBY:
        player.score = 0
    return []


def handle_player_left(room: Room, sid: str, now: datetime) -> list[Event]:
    game = room.game
    if game is None or room.phase == PHASE_LOBBY:
        return []
    if room.phase == PHASE_GAME_END:
        return []
    if len(room.players) < 2:
        return _start_game_end(room, now)

    if sid == game.drawer_sid and room.phase in {PHASE_CHOOSING_WORD, PHASE_DRAWING}:
        return end_turn(room, now)

    if sid in game.guessed:
        game.guessed.pop(sid, None)
    if room.phase == PHASE_DRAWING and _everyone_guessed(room):
        return end_turn(room, now)
    return []


def _everyone_guessed(room: Room) -> bool:
    game = room.game
    if game is None or room.phase != PHASE_DRAWING:
        return False
    guessers = [sid for sid in room.players if sid != game.drawer_sid]
    if not guessers:
        return False
    return all(sid in game.guessed for sid in guessers)
