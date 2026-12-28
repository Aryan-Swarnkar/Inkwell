import random
from datetime import UTC, datetime, timedelta

import pytest

from app.game import chat, engine
from app.game.errors import (
    EmptyMessageError,
    MessageTooLongError,
    NotAllowedError,
)
from app.game.events import (
    SCOPE_ALL,
    SCOPE_PRIVATE,
    ChatMessagePayload,
    Event,
    GuessResultPayload,
    SystemMessagePayload,
    to_ms,
)
from app.game.models import Player, Room
from app.game.settings import RoomSettings

BASE = datetime(2026, 1, 1, tzinfo=UTC)
POOL = ["pineapple", "banana", "cherry"]


def _room(*sids: str) -> Room:
    return Room(
        code="ABC234",
        host_sid=sids[0] if sids else "",
        created_at=BASE,
        players={
            sid: Player(
                sid=sid,
                nickname=f"Name-{sid}",
                joined_at=BASE + timedelta(seconds=index),
            )
            for index, sid in enumerate(sids)
        },
        settings=RoomSettings(
            rounds=2,
            draw_time=80,
            custom_words=list(POOL),
            custom_only=True,
        ),
    )


def _start_drawing(room: Room, word: str = "pineapple") -> None:
    rng = random.Random(0)
    engine.start_game(room, BASE, rng)
    assert room.game is not None
    index = room.game.choices.index(word)
    engine.pick_word(room, "p1", index, BASE, rng)
    assert room.phase == "drawing"


def _chat(event: Event) -> ChatMessagePayload:
    assert event.type == "chat_message"
    assert isinstance(event.payload, ChatMessagePayload)
    return event.payload


def _system(event: Event) -> SystemMessagePayload:
    assert event.type == "system_message"
    assert isinstance(event.payload, SystemMessagePayload)
    return event.payload


def test_public_chat_in_lobby_and_non_drawing_phases() -> None:
    room = _room("p1", "p2")

    lobby_events = chat.route_message(room, "p2", "  hello  ", BASE)
    assert len(lobby_events) == 1
    assert lobby_events[0].scope == SCOPE_ALL
    assert _chat(lobby_events[0]).text == "hello"

    rng = random.Random(1)
    engine.start_game(room, BASE, rng)
    assert room.phase == "choosing_word"
    choosing_events = chat.route_message(room, "p1", "picking", BASE)
    assert choosing_events[0].scope == SCOPE_ALL
    assert _chat(choosing_events[0]).channel == "public"

    assert room.game is not None
    index = room.game.choices.index("pineapple")
    engine.pick_word(room, "p1", index, BASE, rng)
    engine.handle_player_left(room, "p1", BASE + timedelta(seconds=1))
    assert room.phase == "turn_end"
    ended_events = chat.route_message(room, "p2", "gg", BASE)
    assert ended_events[0].scope == SCOPE_ALL
    assert _chat(ended_events[0]).text == "gg"


def test_drawing_roles_route_close_correct_and_private_messages() -> None:
    room = _room("p1", "p2", "p3")
    _start_drawing(room)

    wrong = chat.route_message(room, "p2", "bank", BASE)
    assert [event.type for event in wrong] == ["chat_message"]
    assert wrong[0].scope == SCOPE_ALL
    wrong_payload = _chat(wrong[0])
    assert wrong_payload.channel == "public"
    assert wrong_payload.sid == "p2"
    assert wrong_payload.nickname == "Name-p2"

    close = chat.route_message(room, "p2", "pineappl", BASE)
    assert [event.type for event in close] == ["guess_result"]
    assert close[0].scope == "sid:p2"
    payload = close[0].payload
    assert isinstance(payload, GuessResultPayload)
    assert payload.result == "close"

    # Close and wrong guesses do not add chat history entries beyond public wrong.
    assert [message.text for message in room.chat] == ["bank"]

    correct = chat.route_message(room, "p2", "PINEAPPLE!", BASE)
    assert [event.type for event in correct] == [
        "guess_result",
        "system_message",
        "player_guessed",
        "score_update",
    ]
    correct_result = correct[0].payload
    assert isinstance(correct_result, GuessResultPayload)
    assert correct_result.result == "correct"
    system = _system(correct[1])
    assert system.kind == "guessed"
    assert system.text == "Name-p2 guessed the word"
    assert [message.text for message in room.chat] == ["bank"]

    guessed_private = chat.route_message(room, "p2", "psst", BASE)
    assert guessed_private[0].scope == SCOPE_PRIVATE
    assert _chat(guessed_private[0]).channel == "private"

    drawer_private = chat.route_message(room, "p1", "hint", BASE)
    assert drawer_private[0].scope == SCOPE_PRIVATE
    assert _chat(drawer_private[0]).channel == "private"

    # The remaining guesser still talks publicly.
    guesser_public = chat.route_message(room, "p3", "still guessing", BASE)
    assert guesser_public[0].scope == SCOPE_ALL
    assert _chat(guesser_public[0]).channel == "public"
    assert [(message.text, message.channel) for message in room.chat] == [
        ("bank", "public"),
        ("psst", "private"),
        ("hint", "private"),
        ("still guessing", "public"),
    ]


def test_message_validation_trims_and_checks_length() -> None:
    room = _room("p1", "p2")

    with pytest.raises(EmptyMessageError) as exc_info:
        chat.route_message(room, "p1", "", BASE)
    assert exc_info.value.code == "empty_message"

    with pytest.raises(EmptyMessageError):
        chat.route_message(room, "p1", " \t\n ", BASE)

    with pytest.raises(MessageTooLongError) as exc_info:
        chat.route_message(room, "p1", "x" * 101, BASE)
    assert exc_info.value.code == "message_too_long"

    exact = chat.route_message(room, "p1", "  " + "x" * 100 + "  ", BASE)
    assert _chat(exact[0]).text == "x" * 100

    with pytest.raises(NotAllowedError) as exc_info:
        chat.route_message(room, "ghost", "hi", BASE)
    assert exc_info.value.code == "not_allowed"


def test_censor_hook_filters_before_store_and_event_and_ids_are_unique() -> None:
    room = _room("p1", "p2")

    events = chat.route_message(
        room,
        "p2",
        "darn it",
        BASE,
        censor=lambda text: text.replace("darn", "****"),
    )
    payload = _chat(events[0])
    assert payload.text == "**** it"
    assert room.chat[0].text == "**** it"
    assert room.chat[0].ts == to_ms(BASE)

    second = chat.route_message(room, "p2", "darn again", BASE + timedelta(seconds=1))
    assert _chat(second[0]).id != payload.id
    assert room.chat_seq == 2


def test_history_keeps_last_hundred_and_private_channel_visibility() -> None:
    room = _room("p1", "p2", "p3")
    for index in range(105):
        chat.route_message(room, "p1", f"m{index}", BASE)

    assert len(room.chat) == 100
    assert room.chat[0].text == "m5"
    assert room.chat[-1].text == "m104"
    assert len({message.id for message in room.chat}) == 100

    assert chat.can_see_private_channel(room, "p1") is False

    _start_drawing(room)
    assert chat.can_see_private_channel(room, "p1") is True
    assert chat.can_see_private_channel(room, "p2") is False
    chat.route_message(room, "p2", "pineapple", BASE)
    assert chat.can_see_private_channel(room, "p2") is True
    assert chat.can_see_private_channel(room, "p3") is False
    assert chat.can_see_private_channel(room, "ghost") is False
