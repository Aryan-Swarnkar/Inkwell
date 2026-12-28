import random
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

import pytest

from app.game import chat, engine
from app.game.errors import (
    AlreadyVotedError,
    NotAllowedError,
    NotDrawerError,
    WrongPhaseError,
)
from app.game.events import (
    SCOPE_PRIVATE,
    ChatMessagePayload,
    ChooseWordPayload,
    Event,
    GameEndedPayload,
    GameStartedPayload,
    GuessResultPayload,
    HintUpdatePayload,
    PlayerGuessedPayload,
    ScoreUpdatePayload,
    SystemMessagePayload,
    ThumbsUpdatePayload,
    TurnEndedPayload,
    TurnStartedPayload,
    YourWordPayload,
)
from app.game.hints import build_pattern
from app.game.lobby import NotEnoughPlayersError
from app.game.models import Player, Room
from app.game.settings import RoomSettings
from app.game.state import GameState

BASE = datetime(2026, 1, 1, tzinfo=UTC)
POOL = [
    "apple",
    "banana",
    "cherry",
    "dragon",
    "eagle",
    "forest",
    "garden",
    "harbor",
    "island",
    "jungle",
    "kite",
    "lemon",
]


def _room(*sids: str, rounds: int = 2, draw_time: int = 80) -> Room:
    players = {
        sid: Player(
            sid=sid,
            nickname=sid.title(),
            joined_at=BASE + timedelta(seconds=index),
        )
        for index, sid in enumerate(sids)
    }
    return Room(
        code="ABC234",
        host_sid=sids[0] if sids else "",
        players=players,
        created_at=BASE,
        settings=RoomSettings(
            rounds=rounds,
            draw_time=draw_time,
            custom_words=list(POOL),
            custom_only=True,
        ),
    )


def _types(events: Sequence[Event]) -> list[str]:
    return [event.type for event in events]


def _payload[PayloadT](event: Event, payload_type: type[PayloadT]) -> PayloadT:
    assert isinstance(event.payload, payload_type)
    return event.payload


def _start(room: Room, rng: random.Random) -> list[Event]:
    return engine.start_game(room, BASE, rng)


def test_start_game_builds_turn_order_and_enters_choosing_word() -> None:
    room = _room("p1", "p2", "p3")
    rng = random.Random(0)

    events = _start(room, rng)

    assert _types(events) == ["game_started", "room_state", "choose_word"]
    started, chooser_state, choose = events
    assert started.scope == "all"
    assert _payload(started, GameStartedPayload).total_rounds == 2
    assert chooser_state.scope == "all"
    assert chooser_state.payload is None
    assert choose.scope == "drawer"
    choices = _payload(choose, ChooseWordPayload)
    assert len(choices.choices) == 3
    assert len(set(choices.choices)) == 3
    assert choices.ends_at_ms == int((BASE + timedelta(seconds=15)).timestamp() * 1000)
    assert choices.server_now_ms == int(BASE.timestamp() * 1000)
    assert room.phase == "choosing_word"
    assert room.game is not None
    assert room.game.round == 1
    assert room.game.turn_order == ["p1", "p2", "p3"]
    assert room.game.drawer_sid == "p1"


def test_full_two_player_game_flow_round_count_and_back_to_lobby() -> None:
    room = _room("p1", "p2", rounds=2)
    rng = random.Random(11)
    now = BASE
    chosen_words: list[str] = []

    events = _start(room, rng)
    assert _types(events) == ["game_started", "room_state", "choose_word"]

    for turn in range(4):
        expected_round = 1 if turn < 2 else 2
        expected_drawer = "p1" if turn % 2 == 0 else "p2"
        assert room.game is not None
        assert room.game.round == expected_round
        assert room.game.drawer_sid == expected_drawer
        assert room.phase == "choosing_word"

        now = now + timedelta(seconds=15)
        choosing_events = engine.advance(room, now, rng)
        assert _types(choosing_events) == ["your_word", "turn_started"]
        your_word, turn_started = choosing_events
        chosen = _payload(your_word, YourWordPayload).word
        chosen_words.append(chosen)
        assert your_word.scope == "drawer"
        assert chosen == room.game.word
        started = _payload(turn_started, TurnStartedPayload)
        assert turn_started.scope == "all"
        assert started.round == expected_round
        assert started.total_rounds == 2
        assert started.drawer_sid == expected_drawer
        assert started.pattern == "_" * len(chosen)
        assert started.ends_at_ms == int(
            (now + timedelta(seconds=80)).timestamp() * 1000
        )
        assert started.server_now_ms == int(now.timestamp() * 1000)
        assert room.phase == "drawing"

        now = now + timedelta(seconds=80)
        drawing_events = engine.advance(room, now, rng)
        assert _types(drawing_events) == ["turn_ended"]
        ended = _payload(drawing_events[0], TurnEndedPayload)
        assert drawing_events[0].scope == "all"
        assert ended.word == chosen
        assert ended.deltas == {"p1": 0, "p2": 0}
        assert ended.scores == {"p1": 0, "p2": 0}
        assert room.phase == "turn_end"

        now = now + timedelta(seconds=6)
        turn_end_events = engine.advance(room, now, rng)
        if turn < 3:
            assert _types(turn_end_events) == ["room_state", "choose_word"]
        else:
            assert _types(turn_end_events) == ["game_ended"]
            ranking = _payload(turn_end_events[0], GameEndedPayload).ranking
            assert [(entry.sid, entry.score, entry.rank) for entry in ranking] == [
                ("p1", 0, 1),
                ("p2", 0, 1),
            ]
            assert room.phase == "game_end"

    assert len(set(chosen_words)) == 4

    now = now + timedelta(seconds=20)
    lobby_events = engine.advance(room, now, rng)
    assert _types(lobby_events) == ["room_state"]
    assert room.phase == "lobby"
    assert room.game is None
    assert {sid: player.score for sid, player in room.players.items()} == {
        "p1": 0,
        "p2": 0,
    }


def test_three_player_round_robin_order() -> None:
    room = _room("p1", "p2", "p3", rounds=2)
    rng = random.Random(5)
    now = BASE
    drawers: list[str] = []
    rounds: list[int] = []

    _start(room, rng)
    for turn in range(6):
        now += timedelta(seconds=15)
        drawing = engine.advance(room, now, rng)
        assert _types(drawing) == ["your_word", "turn_started"]
        started = _payload(drawing[1], TurnStartedPayload)
        drawers.append(started.drawer_sid)
        rounds.append(started.round)
        now += timedelta(seconds=80)
        assert _types(engine.advance(room, now, rng)) == ["turn_ended"]
        now += timedelta(seconds=6)
        events = engine.advance(room, now, rng)
        if turn < 5:
            assert _types(events) == ["room_state", "choose_word"]
        else:
            assert _types(events) == ["game_ended"]

    assert drawers == ["p1", "p2", "p3", "p1", "p2", "p3"]
    assert rounds == [1, 1, 1, 2, 2, 2]


def test_mid_game_joiner_scores_zero_and_draws_from_next_round() -> None:
    room = _room("p1", "p2", rounds=2)
    rng = random.Random(3)
    now = BASE
    _start(room, rng)
    assert room.game is not None

    now += timedelta(seconds=15)
    engine.advance(room, now, rng)
    late = Player(
        sid="p3",
        nickname="Late",
        score=55,
        joined_at=now,
    )
    room.players["p3"] = late
    assert engine.handle_player_joined(room, late) == []
    assert late.score == 0
    assert room.game.turn_order == ["p1", "p2"]

    now += timedelta(seconds=80)
    engine.advance(room, now, rng)
    now += timedelta(seconds=6)
    engine.advance(room, now, rng)

    now += timedelta(seconds=15)
    engine.advance(room, now, rng)
    now += timedelta(seconds=80)
    engine.advance(room, now, rng)
    now += timedelta(seconds=6)
    next_round = engine.advance(room, now, rng)

    assert _types(next_round) == ["room_state", "choose_word"]
    assert room.game.round == 2
    assert room.game.turn_order == ["p1", "p2", "p3"]
    assert room.game.drawer_sid == "p1"


def test_drawer_leaving_ends_turn_reveals_word_and_skips_turn() -> None:
    room = _room("p1", "p2", "p3")
    rng = random.Random(2)
    now = BASE
    _start(room, rng)
    now += timedelta(seconds=15)
    drawing = engine.advance(room, now, rng)
    chosen = _payload(drawing[0], YourWordPayload).word
    assert room.game is not None

    removed = room.players.pop("p1")
    assert removed.sid == "p1"
    events = engine.handle_player_left(room, "p1", now)

    assert _types(events) == ["turn_ended"]
    ended = _payload(events[0], TurnEndedPayload)
    assert ended.word == chosen
    assert ended.deltas == {"p2": 0, "p3": 0}
    assert room.phase == "turn_end"

    next_events = engine.advance(room, now + timedelta(seconds=6), rng)
    assert _types(next_events) == ["room_state", "choose_word"]
    assert room.game.drawer_sid == "p2"


def test_drawer_leaving_before_word_choice_ends_turn_without_word() -> None:
    room = _room("p1", "p2", "p3")
    rng = random.Random(2)
    _start(room, rng)
    assert room.game is not None
    room.players.pop("p1")

    events = engine.handle_player_left(room, "p1", BASE)

    assert _types(events) == ["turn_ended"]
    assert _payload(events[0], TurnEndedPayload).word is None
    assert room.phase == "turn_end"


def test_under_two_players_goes_straight_to_game_end() -> None:
    room = _room("p1", "p2", rounds=3)
    rng = random.Random(1)
    now = BASE
    _start(room, rng)
    now += timedelta(seconds=15)
    engine.advance(room, now, rng)
    room.players.pop("p2")

    events = engine.handle_player_left(room, "p2", now)

    assert _types(events) == ["game_ended"]
    ranking = _payload(events[0], GameEndedPayload).ranking
    assert [(entry.sid, entry.score, entry.rank) for entry in ranking] == [("p1", 0, 1)]
    assert room.phase == "game_end"
    assert room.game is not None
    assert room.game.phase_deadline == now + timedelta(seconds=20)


def test_auto_pick_on_choosing_word_timeout() -> None:
    room = _room("p1", "p2")
    rng = random.Random(8)
    _start(room, rng)
    assert room.game is not None
    first_choice = room.game.choices[0]
    timeout = BASE + timedelta(seconds=15)

    events = engine.advance(room, timeout, rng)

    assert _types(events) == ["your_word", "turn_started"]
    assert room.phase == "drawing"
    assert room.game.word == first_choice
    assert first_choice in room.game.used_words
    started = _payload(events[1], TurnStartedPayload)
    assert started.server_now_ms == int(timeout.timestamp() * 1000)
    assert started.ends_at_ms == int(
        (timeout + timedelta(seconds=80)).timestamp() * 1000
    )


def test_start_game_rejects_under_two_players_and_wrong_phase() -> None:
    room = _room("p1")
    with pytest.raises(NotEnoughPlayersError) as exc_info:
        engine.start_game(room, BASE, random.Random(0))
    assert exc_info.value.code == "not_enough_players"

    room = _room("p1", "p2")
    room.phase = "drawing"
    with pytest.raises(WrongPhaseError) as exc_info:
        engine.start_game(room, BASE, random.Random(0))
    assert exc_info.value.code == "wrong_phase"


def test_pick_word_validation() -> None:
    room = _room("p1", "p2")
    rng = random.Random(4)
    _start(room, rng)

    with pytest.raises(NotDrawerError) as exc_info:
        engine.pick_word(room, "p2", 0, BASE, rng)
    assert exc_info.value.code == "not_drawer"

    with pytest.raises(engine.InvalidChoiceError) as exc_info:
        engine.pick_word(room, "p1", 3, BASE, rng)
    assert exc_info.value.code == "invalid_choice"

    with pytest.raises(engine.InvalidChoiceError):
        engine.pick_word(room, "p1", -1, BASE, rng)

    engine.pick_word(room, "p1", 2, BASE, rng)
    with pytest.raises(WrongPhaseError):
        engine.pick_word(room, "p1", 0, BASE, rng)


def test_ranking_ties_share_rank() -> None:
    room = _room("p1", "p2", "p3")
    room.players["p1"].score = 300
    room.players["p2"].score = 500
    room.players["p3"].score = 300

    ranking = engine.compute_ranking(room)

    assert [
        (entry.sid, entry.score, entry.thumbs, entry.rank) for entry in ranking
    ] == [
        ("p2", 500, 0, 1),
        ("p1", 300, 0, 2),
        ("p3", 300, 0, 2),
    ]


def test_thumbs_vote_rules_and_updates() -> None:
    room = _room("p1", "p2", "p3")
    _start_drawing_with_word(room, "apple", random.Random(0))
    assert room.game is not None

    with pytest.raises(WrongPhaseError) as exc_info:
        engine.cast_thumbs(room, "p2")
    assert exc_info.value.code == "wrong_phase"

    engine.end_turn(room, BASE + timedelta(seconds=80))
    first = engine.cast_thumbs(room, "p2")
    assert _types(first) == ["thumbs_update"]
    assert first[0].scope == "all"
    assert _payload(first[0], ThumbsUpdatePayload).count == 1
    assert room.game.thumbs_received == {"p1": 1}

    with pytest.raises(AlreadyVotedError) as exc_info:
        engine.cast_thumbs(room, "p2")
    assert exc_info.value.code == "already_voted"

    with pytest.raises(NotAllowedError) as exc_info:
        engine.cast_thumbs(room, "p1")
    assert exc_info.value.code == "not_allowed"

    with pytest.raises(NotAllowedError):
        engine.cast_thumbs(room, "ghost")

    second = engine.cast_thumbs(room, "p3")
    assert _payload(second[0], ThumbsUpdatePayload).count == 2
    assert room.game.thumbs_received == {"p1": 2}
    assert room.game.thumbs_voters == {"p2", "p3"}


def test_thumbs_reset_each_turn_and_accumulate_across_game() -> None:
    room = _room("p1", "p2", "p3")
    rng = random.Random(1)
    _start_drawing_with_word(room, "apple", rng)
    assert room.game is not None
    engine.end_turn(room, BASE + timedelta(seconds=80))
    engine.cast_thumbs(room, "p2")
    engine.cast_thumbs(room, "p3")
    assert room.game.thumbs_received == {"p1": 2}

    next_choice = engine.advance(room, BASE + timedelta(seconds=86), rng)
    assert _types(next_choice) == ["room_state", "choose_word"]
    assert room.phase == "choosing_word"
    assert room.game.drawer_sid == "p2"
    drawing = engine.advance(room, BASE + timedelta(seconds=101), rng)
    assert _types(drawing) == ["your_word", "turn_started"]
    assert room.phase == "drawing"
    assert room.game.thumbs_voters == set()

    engine.end_turn(room, BASE + timedelta(seconds=181))
    voted = engine.cast_thumbs(room, "p1")
    assert _payload(voted[0], ThumbsUpdatePayload).count == 1
    assert room.game.thumbs_received == {"p1": 2, "p2": 1}


def test_thumbs_not_allowed_when_turn_had_no_drawing() -> None:
    room = _room("p1", "p2", "p3")
    rng = random.Random(2)
    _start(room, rng)
    room.players.pop("p1")
    events = engine.handle_player_left(room, "p1", BASE)
    assert _types(events) == ["turn_ended"]

    with pytest.raises(NotAllowedError) as exc_info:
        engine.cast_thumbs(room, "p2")
    assert exc_info.value.code == "not_allowed"

    room = _room("p1", "p2", "p3")
    _start_drawing_with_word(room, "apple", random.Random(3))
    previous = room.players.pop("p1")
    assert previous.sid == "p1"
    engine.end_turn(room, BASE + timedelta(seconds=80))
    with pytest.raises(NotAllowedError):
        engine.cast_thumbs(room, "p2")


def test_ranking_tiebreak_by_thumbs_and_full_ties_share_rank() -> None:
    room = _room("p1", "p2", "p3", "p4")
    room.players["p1"].score = 300
    room.players["p2"].score = 300
    room.players["p3"].score = 300
    room.players["p4"].score = 100
    assert room.game is None
    room.game = GameState(
        round=1,
        total_rounds=1,
        turn_order=["p1", "p2", "p3", "p4"],
        thumbs_received={"p1": 2, "p2": 1, "p3": 1, "p4": 5},
    )

    ranking = engine.compute_ranking(room)

    assert [
        (entry.sid, entry.score, entry.thumbs, entry.rank) for entry in ranking
    ] == [
        ("p1", 300, 2, 1),
        ("p2", 300, 1, 2),
        ("p3", 300, 1, 2),
        ("p4", 100, 5, 4),
    ]


def _use_pool(room: Room, *words: str) -> None:
    room.settings = RoomSettings(
        rounds=room.settings.rounds,
        draw_time=room.settings.draw_time,
        custom_words=list(words),
        custom_only=True,
    )


def _start_drawing_with_word(room: Room, word: str, rng: random.Random) -> None:
    _use_pool(room, word, "zebra", "yacht")
    _start(room, rng)
    assert room.game is not None
    index = room.game.choices.index(word)
    events = engine.pick_word(room, "p1", index, BASE, rng)
    assert _types(events) == ["your_word", "turn_started"]
    assert room.phase == "drawing"


def test_correct_guess_scores_guesser_and_drawer_and_ends_turn_early() -> None:
    room = _room("p1", "p2", draw_time=80)
    _start_drawing_with_word(room, "apple", random.Random(0))

    events = chat.route_message(room, "p2", "  APPLE!  ", BASE)

    assert _types(events) == [
        "guess_result",
        "system_message",
        "player_guessed",
        "score_update",
        "turn_ended",
    ]
    result_event, system_event, guessed_event, score_event, ended_event = events
    assert result_event.scope == "sid:p2"
    assert _payload(result_event, GuessResultPayload).result == "correct"
    assert system_event.scope == "all"
    system_payload = _payload(system_event, SystemMessagePayload)
    assert system_payload.kind == "guessed"
    assert system_payload.text == "P2 guessed the word"
    assert system_payload.id
    assert guessed_event.scope == "all"
    assert _payload(guessed_event, PlayerGuessedPayload).sid == "p2"
    assert score_event.scope == "all"
    assert _payload(score_event, ScoreUpdatePayload).scores == {
        "p1": 80,
        "p2": 500,
    }
    ended = _payload(ended_event, TurnEndedPayload)
    assert ended_event.scope == "all"
    assert ended.word == "apple"
    assert ended.deltas == {"p1": 80, "p2": 500}
    assert ended.scores == {"p1": 80, "p2": 500}
    assert room.phase == "turn_end"
    assert room.game is not None
    assert room.game.phase_deadline == BASE + timedelta(seconds=6)
    assert list(room.chat) == []


@pytest.mark.parametrize(
    ("elapsed", "expected_points"),
    [(0, 500), (40, 300), (80, 100)],
)
def test_guess_scoring_uses_remaining_time(elapsed: int, expected_points: int) -> None:
    room = _room("p1", "p2", draw_time=80)
    _start_drawing_with_word(room, "apple", random.Random(1))

    events = chat.route_message(room, "p2", "apple", BASE + timedelta(seconds=elapsed))

    score_event = next(event for event in events if event.type == "score_update")
    assert _payload(score_event, ScoreUpdatePayload).scores == {
        "p1": 80,
        "p2": expected_points,
    }
    ended_event = next(event for event in events if event.type == "turn_ended")
    ended = _payload(ended_event, TurnEndedPayload)
    assert ended.deltas == {"p1": 80, "p2": expected_points}
    assert ended.scores == {"p1": 80, "p2": expected_points}


def test_drawer_scores_each_guesser_and_turn_ends_when_all_guessed() -> None:
    room = _room("p1", "p2", "p3", draw_time=80)
    _start_drawing_with_word(room, "apple", random.Random(2))

    first = chat.route_message(room, "p2", "apple", BASE)

    assert _types(first) == [
        "guess_result",
        "system_message",
        "player_guessed",
        "score_update",
    ]
    first_score = next(event for event in first if event.type == "score_update")
    assert _payload(first_score, ScoreUpdatePayload).scores == {
        "p1": 80,
        "p2": 500,
        "p3": 0,
    }
    assert room.phase == "drawing"

    second = chat.route_message(room, "p3", "apple", BASE + timedelta(seconds=40))

    assert _types(second) == [
        "guess_result",
        "system_message",
        "player_guessed",
        "score_update",
        "turn_ended",
    ]
    second_score = next(event for event in second if event.type == "score_update")
    assert _payload(second_score, ScoreUpdatePayload).scores == {
        "p1": 160,
        "p2": 500,
        "p3": 300,
    }
    ended_event = next(event for event in second if event.type == "turn_ended")
    ended = _payload(ended_event, TurnEndedPayload)
    assert ended.deltas == {"p1": 160, "p2": 500, "p3": 300}
    assert ended.scores == {"p1": 160, "p2": 500, "p3": 300}
    assert room.phase == "turn_end"


def test_close_guess_is_sender_only_and_wrong_guess_is_public_chat() -> None:
    room = _room("p1", "p2", "p3", draw_time=80)
    _start_drawing_with_word(room, "apple", random.Random(3))

    close_events = chat.route_message(room, "p2", "apples", BASE)
    assert _types(close_events) == ["guess_result"]
    assert close_events[0].scope == "sid:p2"
    assert _payload(close_events[0], GuessResultPayload).result == "close"
    assert room.players["p2"].score == 0
    assert room.phase == "drawing"
    assert room.game is not None
    assert room.game.guessed == {}
    assert list(room.chat) == []

    wrong_events = chat.route_message(room, "p2", "zzzz", BASE)
    assert _types(wrong_events) == ["chat_message"]
    assert wrong_events[0].scope == "all"
    wrong_payload = _payload(wrong_events[0], ChatMessagePayload)
    assert wrong_payload.sid == "p2"
    assert wrong_payload.nickname == "P2"
    assert wrong_payload.text == "zzzz"
    assert wrong_payload.channel == "public"
    assert room.players["p2"].score == 0
    assert room.phase == "drawing"
    assert room.game.guessed == {}
    assert [message.text for message in room.chat] == ["zzzz"]

    retry = chat.route_message(room, "p2", "APPLE", BASE)
    assert _types(retry) == [
        "guess_result",
        "system_message",
        "player_guessed",
        "score_update",
    ]
    assert _payload(retry[0], GuessResultPayload).result == "correct"
    assert room.players["p2"].score == 500


def test_message_routing_by_phase_and_role_and_non_player_rejected() -> None:
    room = _room("p1", "p2", "p3", draw_time=80)
    rng = random.Random(4)
    _use_pool(room, "apple", "zebra", "yacht")
    _start(room, rng)

    lobby_like = chat.route_message(room, "p2", "hello", BASE)
    assert _types(lobby_like) == ["chat_message"]
    assert lobby_like[0].scope == "all"
    assert _payload(lobby_like[0], ChatMessagePayload).channel == "public"

    assert room.game is not None
    index = room.game.choices.index("apple")
    engine.pick_word(room, "p1", index, BASE, rng)

    drawer_message = chat.route_message(room, "p1", "drawer note", BASE)
    assert _types(drawer_message) == ["chat_message"]
    assert drawer_message[0].scope == SCOPE_PRIVATE
    assert _payload(drawer_message[0], ChatMessagePayload).channel == "private"

    with pytest.raises(NotAllowedError) as exc_info:
        chat.route_message(room, "ghost", "apple", BASE)
    assert exc_info.value.code == "not_allowed"

    correct = chat.route_message(room, "p2", "apple", BASE)
    assert _types(correct)[0] == "guess_result"

    guessed_message = chat.route_message(room, "p2", "nice", BASE)
    assert _types(guessed_message) == ["chat_message"]
    assert guessed_message[0].scope == SCOPE_PRIVATE
    assert _payload(guessed_message[0], ChatMessagePayload).channel == "private"
    assert room.phase == "drawing"
    assert [message.channel for message in room.chat] == [
        "public",
        "private",
        "private",
    ]


def test_mid_turn_joiner_is_required_before_turn_ends_early() -> None:
    room = _room("p1", "p2", draw_time=80)
    _start_drawing_with_word(room, "apple", random.Random(5))
    late = Player(sid="p3", nickname="Late", score=99, joined_at=BASE)
    room.players["p3"] = late

    assert engine.handle_player_joined(room, late) == []
    assert late.score == 0

    first = chat.route_message(room, "p2", "apple", BASE)
    assert _types(first) == [
        "guess_result",
        "system_message",
        "player_guessed",
        "score_update",
    ]
    assert room.phase == "drawing"

    second = chat.route_message(room, "p3", "apple", BASE + timedelta(seconds=40))
    assert _types(second) == [
        "guess_result",
        "system_message",
        "player_guessed",
        "score_update",
        "turn_ended",
    ]
    assert room.phase == "turn_end"
    ended_event = next(event for event in second if event.type == "turn_ended")
    ended = _payload(ended_event, TurnEndedPayload)
    assert ended.scores == {"p1": 160, "p2": 500, "p3": 300}


def test_leaver_is_removed_from_required_guessers() -> None:
    room = _room("p1", "p2", "p3", draw_time=80)
    _start_drawing_with_word(room, "apple", random.Random(6))
    first = chat.route_message(room, "p2", "apple", BASE)
    assert "turn_ended" not in _types(first)

    room.players.pop("p3")
    events = engine.handle_player_left(room, "p3", BASE)

    assert _types(events) == ["turn_ended"]
    assert room.phase == "turn_end"
    ended = _payload(events[0], TurnEndedPayload)
    assert ended.deltas == {"p1": 80, "p2": 500}
    assert ended.scores == {"p1": 80, "p2": 500}


def test_turn_start_plans_hints_and_hint_updates_target_guessers() -> None:
    room = _room("p1", "p2", draw_time=80)
    _start_drawing_with_word(room, "banana", random.Random(7))
    assert room.game is not None
    game = room.game
    assert game.word == "banana"
    assert len(game.reveal_order) == 3
    assert len(set(game.reveal_order)) == 3
    assert all(game.word[index].isalpha() for index in game.reveal_order)
    assert game.revealed_indices == []

    first = engine.reveal_next_hint(room)
    assert len(first) == 1
    assert first[0].type == "hint_update"
    assert first[0].scope == "guessers"
    expected_first = build_pattern("banana", [game.reveal_order[0]])
    assert expected_first.count("_") == 5
    assert _payload(first[0], HintUpdatePayload).pattern == expected_first

    second = engine.reveal_next_hint(room)
    third = engine.reveal_next_hint(room)
    assert len(second) == 1
    assert len(third) == 1
    assert _payload(third[0], HintUpdatePayload).pattern == build_pattern(
        "banana", game.reveal_order
    )
    assert engine.reveal_next_hint(room) == []
    assert game.revealed_indices == game.reveal_order


def test_short_word_plans_no_reveals_and_wrong_phase_ignores_hints() -> None:
    room = _room("p1", "p2", draw_time=80)
    _use_pool(room, "cat", "dog", "sun")
    rng = random.Random(8)
    assert engine.reveal_next_hint(room) == []

    _start(room, rng)
    assert engine.reveal_next_hint(room) == []
    assert room.game is not None
    index = room.game.choices.index("cat")
    engine.pick_word(room, "p1", index, BASE, rng)
    assert room.game.reveal_order == []
    assert engine.reveal_next_hint(room) == []
    assert room.game.revealed_indices == []

    chat.route_message(room, "p2", "cat", BASE)
    assert room.phase == "turn_end"
    assert engine.reveal_next_hint(room) == []
