import json
from typing import Any

import pytest
from pydantic import ValidationError

from app.game import canvas as canvas_game
from app.schemas.canvas import (
    CanvasStatePayload,
    ClearOperationPayload,
    FillOperationPayload,
    PointPayload,
    ShapeOperationPayload,
    StrokeOperationPayload,
    draw_operation_from_payload,
)
from app.schemas.ws import (
    CanvasOpMessage,
    InvalidMessageError,
    StrokeEndMessage,
    StrokePointsMessage,
    StrokeStartMessage,
    parse_client_message,
)

POINT = {"x": 12.3, "y": 45.6, "p": 0.5}


def _frame(message_type: str, payload: dict[str, Any]) -> str:
    return json.dumps({"type": message_type, "payload": payload})


def test_valid_stroke_messages_parse() -> None:
    start = parse_client_message(
        _frame(
            "stroke_start",
            {"kind": "stroke", "ink": 11, "size": 40, "point": POINT},
        )
    )
    assert isinstance(start, StrokeStartMessage)
    assert start.payload.ink == 11
    assert start.payload.point.x == 12.3
    assert start.payload.point.p == 0.5

    erase = parse_client_message(
        _frame("stroke_start", {"kind": "erase", "size": 4, "point": POINT})
    )
    assert isinstance(erase, StrokeStartMessage)
    assert erase.payload.ink is None

    points = parse_client_message(_frame("stroke_points", {"points": [POINT] * 100}))
    assert isinstance(points, StrokePointsMessage)
    assert len(points.payload.points) == 100

    end = parse_client_message(_frame("stroke_end", {}))
    assert isinstance(end, StrokeEndMessage)
    assert end.payload.cancel is False
    cancelled = parse_client_message(_frame("stroke_end", {"cancel": True}))
    assert isinstance(cancelled, StrokeEndMessage)
    assert cancelled.payload.cancel is True

    for op in (
        {"kind": "fill", "ink": 0, "x": 0, "y": 600},
        {
            "kind": "shape",
            "shape": "line",
            "ink": 5,
            "size": 14,
            "x1": 0,
            "y1": 0,
            "x2": 800,
            "y2": 600,
        },
        {"kind": "clear"},
    ):
        message = parse_client_message(_frame("canvas_op", {"op": op}))
        assert isinstance(message, CanvasOpMessage)

    assert parse_client_message(_frame("canvas_undo", {})).type == "canvas_undo"
    assert parse_client_message(_frame("request_canvas", {})).type == "request_canvas"


@pytest.mark.parametrize(
    "point",
    [
        {"x": -0.1, "y": 0},
        {"x": 800.1, "y": 0},
        {"x": 0, "y": -0.1},
        {"x": 0, "y": 600.1},
        {"x": "10", "y": 0},
        {"x": True, "y": 0},
        {"x": 0, "y": False},
        {"x": 0, "y": 0, "p": -0.1},
        {"x": 0, "y": 0, "p": 1.1},
        {"x": 0, "y": 0, "p": "0.5"},
        {"x": 0, "y": 0, "p": True},
    ],
)
def test_point_bounds_and_types_are_rejected(point: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        PointPayload.model_validate(point)
    with pytest.raises(InvalidMessageError):
        parse_client_message(_frame("stroke_points", {"points": [point]}))


@pytest.mark.parametrize("ink", [-1, 12, 1.5, True, "1", None])
def test_bad_ink_is_rejected(ink: object) -> None:
    with pytest.raises(InvalidMessageError):
        parse_client_message(
            _frame(
                "stroke_start",
                {"kind": "stroke", "ink": ink, "size": 8, "point": POINT},
            )
        )
    with pytest.raises(InvalidMessageError):
        parse_client_message(
            _frame("canvas_op", {"op": {"kind": "fill", "ink": ink, "x": 1, "y": 1}})
        )


@pytest.mark.parametrize("size", [0, 5, 16, 40.0, "8", True])
def test_bad_size_is_rejected(size: object) -> None:
    with pytest.raises(InvalidMessageError):
        parse_client_message(
            _frame(
                "stroke_start",
                {"kind": "stroke", "ink": 1, "size": size, "point": POINT},
            )
        )
    with pytest.raises(InvalidMessageError):
        parse_client_message(
            _frame(
                "canvas_op",
                {
                    "op": {
                        "kind": "shape",
                        "shape": "rect",
                        "ink": 1,
                        "size": size,
                        "x1": 0,
                        "y1": 0,
                        "x2": 10,
                        "y2": 10,
                    }
                },
            )
        )


@pytest.mark.parametrize("kind", ["stroke", "erase"])
def test_canvas_op_rejects_stroke_kinds(kind: str) -> None:
    op: dict[str, Any] = {
        "kind": kind,
        "size": 8,
        "points": [POINT],
    }
    if kind == "stroke":
        op["ink"] = 2
    with pytest.raises(InvalidMessageError):
        parse_client_message(_frame("canvas_op", {"op": op}))


def test_stroke_start_ink_rules() -> None:
    with pytest.raises(InvalidMessageError):
        parse_client_message(
            _frame("stroke_start", {"kind": "stroke", "size": 8, "point": POINT})
        )
    with pytest.raises(InvalidMessageError):
        parse_client_message(
            _frame(
                "stroke_start",
                {"kind": "erase", "ink": 1, "size": 8, "point": POINT},
            )
        )
    with pytest.raises(InvalidMessageError):
        parse_client_message(
            _frame(
                "stroke_start",
                {"kind": "spray", "ink": 1, "size": 8, "point": POINT},
            )
        )


def test_stroke_points_message_limits() -> None:
    with pytest.raises(InvalidMessageError):
        parse_client_message(_frame("stroke_points", {"points": []}))
    with pytest.raises(InvalidMessageError):
        parse_client_message(_frame("stroke_points", {"points": [POINT] * 101}))
    with pytest.raises(InvalidMessageError):
        parse_client_message(
            _frame("stroke_points", {"points": [POINT], "extra": True})
        )


def test_point_p_accepts_null_or_missing_and_rejects_non_finite() -> None:
    assert PointPayload.model_validate({"x": 0, "y": 0}).p is None
    assert PointPayload.model_validate({"x": 0, "y": 0, "p": None}).p is None
    with pytest.raises(ValidationError):
        PointPayload.model_validate({"x": float("nan"), "y": 0})
    with pytest.raises(ValidationError):
        PointPayload.model_validate({"x": 0, "y": float("inf")})
    with pytest.raises(ValidationError):
        PointPayload.model_validate({"x": 0, "y": 0, "p": float("inf")})


def test_shape_bad_enum_and_corner_are_rejected() -> None:
    bad_enum = {
        "kind": "shape",
        "shape": "triangle",
        "ink": 1,
        "size": 8,
        "x1": 0,
        "y1": 0,
        "x2": 10,
        "y2": 10,
    }
    out_of_bounds = {
        "kind": "shape",
        "shape": "rect",
        "ink": 1,
        "size": 8,
        "x1": 0,
        "y1": 0,
        "x2": 801,
        "y2": 10,
    }
    with pytest.raises(InvalidMessageError):
        parse_client_message(_frame("canvas_op", {"op": bad_enum}))
    with pytest.raises(InvalidMessageError):
        parse_client_message(_frame("canvas_op", {"op": out_of_bounds}))
    with pytest.raises(ValidationError):
        ShapeOperationPayload.model_validate(bad_enum)
    with pytest.raises(ValidationError):
        ShapeOperationPayload.model_validate(out_of_bounds)


def test_operation_points_cap_is_2000() -> None:
    base = {"kind": "stroke", "ink": 1, "size": 8}
    StrokeOperationPayload.model_validate({**base, "points": [POINT] * 2000})
    with pytest.raises(ValidationError):
        StrokeOperationPayload.model_validate({**base, "points": [POINT] * 2001})
    with pytest.raises(ValidationError):
        StrokeOperationPayload.model_validate({**base, "points": []})


def test_canvas_state_caps_operations_at_300() -> None:
    clear = {"kind": "clear"}
    CanvasStatePayload.model_validate(
        {"operations": [clear] * 300, "active_stroke": None}
    )
    with pytest.raises(ValidationError):
        CanvasStatePayload.model_validate(
            {"operations": [clear] * 301, "active_stroke": None}
        )


def test_draw_operation_converters_round_trip() -> None:
    fill = draw_operation_from_payload(
        FillOperationPayload(kind="fill", ink=2, x=10, y=20)
    )
    assert fill == canvas_game.Fill(ink=2, x=10, y=20)
    shape = draw_operation_from_payload(
        ShapeOperationPayload(
            kind="shape",
            shape="ellipse",
            ink=4,
            size=24,
            x1=0,
            y1=0,
            x2=800,
            y2=600,
        )
    )
    assert shape == canvas_game.Shape(
        shape="ellipse", ink=4, size=24, x1=0, y1=0, x2=800, y2=600
    )
    clear = draw_operation_from_payload(ClearOperationPayload(kind="clear"))
    assert clear == canvas_game.Clear()


def test_extra_fields_are_rejected_everywhere() -> None:
    with pytest.raises(InvalidMessageError):
        parse_client_message(
            _frame(
                "stroke_start",
                {
                    "kind": "stroke",
                    "ink": 1,
                    "size": 8,
                    "point": POINT,
                    "extra": 1,
                },
            )
        )
    with pytest.raises(InvalidMessageError):
        parse_client_message(_frame("stroke_end", {"cancel": False, "extra": 1}))


@pytest.mark.parametrize("cancel", [1, 0, "true", "false", None])
def test_stroke_end_cancel_must_be_strict_bool(cancel: object) -> None:
    with pytest.raises(InvalidMessageError):
        parse_client_message(_frame("stroke_end", {"cancel": cancel}))
    with pytest.raises(InvalidMessageError):
        parse_client_message(
            json.dumps({"type": "canvas_undo", "payload": {"extra": 1}})
        )
    with pytest.raises(InvalidMessageError):
        parse_client_message(_frame("request_canvas", {"extra": 1}))
