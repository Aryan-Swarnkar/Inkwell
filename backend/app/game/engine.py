import random
from datetime import datetime, timedelta

from app.game import canvas as canvas_game
from app.game.canvas import CanvasState
from app.game.errors import (
    AlreadyVotedError,
    InvalidChoiceError,
    NotAllowedError,
    NotDrawerError,
    WrongPhaseError,
)
from app.game.events import (
    SCOPE_ALL,
    SCOPE_DRAWER,
    SCOPE_GUESSERS,
    ChooseWordPayload,
    Event,
    GameEndedPayload,
    GameStartedPayload,
    GuessResultPayload,
    HintUpdatePayload,
    PlayerGuessedPayload,
    RankingEntry,
    ScoreUpdatePayload,
    ThumbsUpdatePayload,
    TurnEndedPayload,
    TurnStartedPayload,
    YourWordPayload,
    scope_sid,
    to_ms,
)
from app.game.guessing import (
    DRAWER_POINTS_PER_GUESS,
    GUESS_CORRECT,
    score_guess,
)
from app.game.hints import build_pattern, plan_reveals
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
from app.game.words import build_pool, pick_choices


def _scores(room: Room) -> dict[str, int]:
    return {sid: player.score for sid, player in room.players.items()}


def _thumbs_for(room: Room, sid: str) -> int:
    if room.game is None:
        return 0
    return room.game.thumbs_received.get(sid, 0)


def compute_ranking(room: Room) -> tuple[RankingEntry, ...]:
    """Rank by score, then total thumbs received; ties share a rank."""
    ordered = sorted(
        room.players.values(),
        key=lambda player: (-player.score, -_thumbs_for(room, player.sid)),
    )
    ranking: list[RankingEntry] = []
    previous_key: tuple[int, int] | None = None
    previous_rank = 0
    for index, player in enumerate(ordered, start=1):
        thumbs = _thumbs_for(room, player.sid)
        key = (player.score, thumbs)
        rank = previous_rank if key == previous_key else index
        ranking.append(
            RankingEntry(
                sid=player.sid,
                nickname=player.nickname,
                score=player.score,
                thumbs=thumbs,
                rank=rank,
            )
        )
        previous_key = key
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
    was_drawing = room.phase == PHASE_DRAWING
    room.phase = PHASE_GAME_END
    game.phase_deadline = now + timedelta(seconds=GAME_END_SECONDS)
    events: list[Event] = []
    if was_drawing:
        events.extend(canvas_game.finish_turn(game.canvas))
    events.append(
        Event(
            scope=SCOPE_ALL,
            type="game_ended",
            payload=GameEndedPayload(
                ranking=compute_ranking(room),
                ends_at_ms=to_ms(game.phase_deadline),
                server_now_ms=to_ms(now),
            ),
        )
    )
    return events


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
    game.thumbs_voters = set()
    game.turn_had_drawing = False
    game.canvas = CanvasState()
    room.phase = PHASE_CHOOSING_WORD
    deadline = now + timedelta(seconds=CHOOSING_WORD_SECONDS)
    game.phase_deadline = deadline
    # Everyone needs the new drawer and deadline to show the choosing phase;
    # only the drawer receives the choices in `choose_word`.
    return [
        Event(scope=SCOPE_ALL, type="room_state", payload=None),
        Event(
            scope=SCOPE_DRAWER,
            type="choose_word",
            payload=ChooseWordPayload(
                choices=tuple(game.choices),
                ends_at_ms=to_ms(deadline),
                server_now_ms=to_ms(now),
            ),
        ),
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
) -> list[Event]:
    if room.phase != PHASE_LOBBY:
        raise WrongPhaseError("The game can only start from the lobby.")
    if len(room.players) < 2:
        raise NotEnoughPlayersError()
    pool = tuple(build_pool(room.settings))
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


def _start_drawing(room: Room, now: datetime, rng: random.Random) -> list[Event]:
    game = room.game
    if game is None or game.word is None:
        raise WrongPhaseError("No word has been chosen.")
    game.turn_started_at = now
    deadline = now + timedelta(seconds=room.settings.draw_time)
    game.phase_deadline = deadline
    game.turn_had_drawing = True
    game.canvas = CanvasState()
    room.phase = PHASE_DRAWING
    order, max_reveals = plan_reveals(game.word, rng)
    game.revealed_indices = []
    game.reveal_order = order[:max_reveals]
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
    return _start_drawing(room, now, rng)


def reveal_next_hint(room: Room) -> list[Event]:
    """Reveal the next scheduled letter and notify guessers only."""
    game = room.game
    if game is None or room.phase != PHASE_DRAWING or game.word is None:
        return []
    next_reveal = len(game.revealed_indices)
    if next_reveal >= len(game.reveal_order):
        return []
    game.revealed_indices.append(game.reveal_order[next_reveal])
    return [
        Event(
            scope=SCOPE_GUESSERS,
            type="hint_update",
            payload=HintUpdatePayload(
                pattern=build_pattern(game.word, game.revealed_indices)
            ),
        )
    ]


def end_turn(room: Room, now: datetime) -> list[Event]:
    game = room.game
    if game is None or room.phase not in {PHASE_CHOOSING_WORD, PHASE_DRAWING}:
        return []
    was_drawing = room.phase == PHASE_DRAWING
    room.phase = PHASE_TURN_END
    game.phase_deadline = now + timedelta(seconds=TURN_END_SECONDS)
    events: list[Event] = []
    if was_drawing:
        events.extend(canvas_game.finish_turn(game.canvas))
    events.append(
        Event(
            scope=SCOPE_ALL,
            type="turn_ended",
            payload=TurnEndedPayload(
                word=game.word,
                deltas=_turn_deltas(room),
                scores=_scores(room),
            ),
        )
    )
    return events


def require_canvas_drawer(room: Room, actor_sid: str) -> None:
    """Canvas mutations are allowed only for the drawer while drawing."""
    game = room.game
    if game is None or room.phase != PHASE_DRAWING:
        raise WrongPhaseError("Drawing is only allowed while someone is drawing.")
    if actor_sid != game.drawer_sid:
        raise NotDrawerError("Only the drawer can draw.")


def cast_thumbs(room: Room, actor_sid: str) -> list[Event]:
    """Record one thumbs-up for the current turn's drawing."""
    game = room.game
    if game is None or room.phase != PHASE_TURN_END:
        raise WrongPhaseError("You can only vote after a turn ends.")
    if actor_sid not in room.players:
        raise NotAllowedError("Only players in the room can vote.")
    if actor_sid == game.drawer_sid:
        raise NotAllowedError("The drawer cannot vote for their own drawing.")
    if not game.turn_had_drawing or game.drawer_sid not in room.players:
        raise NotAllowedError("There is no drawing to vote for.")
    if actor_sid in game.thumbs_voters:
        raise AlreadyVotedError()

    game.thumbs_voters.add(actor_sid)
    game.thumbs_received[game.drawer_sid] = (
        game.thumbs_received.get(game.drawer_sid, 0) + 1
    )
    return [
        Event(
            scope=SCOPE_ALL,
            type="thumbs_update",
            payload=ThumbsUpdatePayload(count=len(game.thumbs_voters)),
        )
    ]


def _guess_points(room: Room, game: GameState, now: datetime) -> int:
    draw_time = float(room.settings.draw_time)
    if game.turn_started_at is not None:
        elapsed = max(0.0, (now - game.turn_started_at).total_seconds())
        time_left = max(0.0, draw_time - elapsed)
    elif game.phase_deadline is not None:
        time_left = max(0.0, (game.phase_deadline - now).total_seconds())
    else:
        time_left = draw_time
    return score_guess(min(time_left, draw_time), draw_time)


def apply_correct_guess(room: Room, actor_sid: str, now: datetime) -> list[Event]:
    """Apply a guess already judged correct, returning its result and score events."""
    game = room.game
    if game is None or room.phase != PHASE_DRAWING or game.word is None:
        raise WrongPhaseError("Guesses are only accepted while someone is drawing.")
    if actor_sid not in room.players:
        raise NotAllowedError("Only players in the room can guess.")
    if actor_sid == game.drawer_sid:
        raise NotAllowedError("The drawer cannot guess.")
    if actor_sid in game.guessed:
        raise NotAllowedError("You already guessed this word.")

    result_event = Event(
        scope=scope_sid(actor_sid),
        type="guess_result",
        payload=GuessResultPayload(result=GUESS_CORRECT),
    )
    points = _guess_points(room, game, now)
    game.guessed[actor_sid] = points
    room.players[actor_sid].score += points
    if game.drawer_sid in room.players:
        room.players[game.drawer_sid].score += DRAWER_POINTS_PER_GUESS
        game.drawer_points += DRAWER_POINTS_PER_GUESS

    events: list[Event] = [
        result_event,
        Event(
            scope=SCOPE_ALL,
            type="player_guessed",
            payload=PlayerGuessedPayload(sid=actor_sid),
        ),
        Event(
            scope=SCOPE_ALL,
            type="score_update",
            payload=ScoreUpdatePayload(scores=_scores(room)),
        ),
    ]
    if _everyone_guessed(room):
        events.extend(end_turn(room, now))
    return events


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
