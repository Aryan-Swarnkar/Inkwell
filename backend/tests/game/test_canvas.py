import pytest

from app.game import canvas
from app.game.canvas import (
    CanvasState,
    Clear,
    Erase,
    Fill,
    Point,
    Shape,
    Stroke,
)
from app.game.errors import (
    CanvasFullError,
    NoActiveStrokeError,
    StrokeInProgressError,
)
from app.game.events import SCOPE_GUESSERS


def _point(x: float = 1.0, y: float = 2.0, p: float | None = None) -> Point:
    return Point(x=x, y=y, p=p)


def _fill_stroke_points(state: CanvasState, point_count: int) -> None:
    """Append one complete stroke with exactly ``point_count`` points."""
    if point_count <= 0:
        return
    canvas.start_stroke(state, "stroke", 1, 8, _point())
    if point_count > 1:
        canvas.add_points(state, [_point()] * (point_count - 1))
    canvas.end_stroke(state)


def test_stroke_events_target_guessers_only_and_commit_on_end() -> None:
    state = CanvasState()

    started = canvas.start_stroke(state, "stroke", 3, 8, _point(10.5, 20.2, 0.4))
    assert len(started) == 1
    assert started[0].scope == SCOPE_GUESSERS
    assert started[0].type == "canvas_stroke_started"
    assert started[0].payload == canvas.StrokeStarted(
        kind="stroke",
        ink=3,
        size=8,
        point=Point(10.5, 20.2, 0.4),
    )
    assert state.active == Stroke(
        ink=3,
        size=8,
        points=(Point(10.5, 20.2, 0.4),),
    )
    assert state.operations == []
    assert state.total_points == 1

    added = canvas.add_points(state, [_point(11.0, 21.0), _point(12.0, 22.0)])
    assert [event.scope for event in added] == [SCOPE_GUESSERS]
    assert [event.type for event in added] == ["canvas_stroke_points"]
    assert added[0].payload == canvas.StrokePoints(
        points=(Point(11.0, 21.0), Point(12.0, 22.0))
    )
    assert state.total_points == 3

    ended = canvas.end_stroke(state)
    assert [event.scope for event in ended] == [SCOPE_GUESSERS]
    assert [event.type for event in ended] == ["canvas_stroke_ended"]
    assert ended[0].payload == canvas.StrokeEnded(cancel=False)
    assert state.active is None
    assert state.operations == [
        Stroke(
            ink=3,
            size=8,
            points=(
                Point(10.5, 20.2, 0.4),
                Point(11.0, 21.0),
                Point(12.0, 22.0),
            ),
        )
    ]


def test_erase_stroke_wire_attributes_and_cancel_refund() -> None:
    state = CanvasState()

    events = canvas.start_stroke(state, "erase", None, 24, _point())
    assert events[0].payload == canvas.StrokeStarted(
        kind="erase", ink=None, size=24, point=_point()
    )
    assert isinstance(state.active, Erase)
    canvas.add_points(state, [_point(), _point()])
    cancelled = canvas.end_stroke(state, cancel=True)

    assert cancelled[0].type == "canvas_stroke_ended"
    assert cancelled[0].payload == canvas.StrokeEnded(cancel=True)
    assert state.operations == []
    assert state.total_points == 0
    assert state.active is None


def test_start_stroke_commits_dangling_stroke_first() -> None:
    state = CanvasState()
    canvas.start_stroke(state, "stroke", 0, 4, _point(1, 1))
    canvas.add_points(state, [_point(2, 2)])

    events = canvas.start_stroke(state, "stroke", 1, 8, _point(3, 3))

    assert [event.type for event in events] == [
        "canvas_stroke_ended",
        "canvas_stroke_started",
    ]
    assert all(event.scope == SCOPE_GUESSERS for event in events)
    assert events[0].payload == canvas.StrokeEnded(cancel=False)
    assert len(state.operations) == 1
    assert isinstance(state.operations[0], Stroke)
    assert state.operations[0].points == (_point(1, 1), _point(2, 2))
    assert isinstance(state.active, Stroke)
    assert state.active.points == (_point(3, 3),)
    assert state.total_points == 3


def test_points_per_stroke_cap_ignores_extra_points() -> None:
    state = CanvasState()
    canvas.start_stroke(state, "stroke", 0, 4, _point())

    events = canvas.add_points(
        state, [_point(0, 0)] * (canvas.MAX_POINTS_PER_STROKE * 2)
    )

    assert len(events) == 1
    assert isinstance(events[0].payload, canvas.StrokePoints)
    assert len(events[0].payload.points) == canvas.MAX_POINTS_PER_STROKE - 1
    assert state.active is not None
    assert len(state.active.points) == canvas.MAX_POINTS_PER_STROKE
    assert state.total_points == canvas.MAX_POINTS_PER_STROKE
    assert canvas.add_points(state, [_point()]) == []
    assert state.total_points == canvas.MAX_POINTS_PER_STROKE


def test_total_points_cap_truncates_and_rejects_new_strokes() -> None:
    state = CanvasState()
    for _ in range(9):
        _fill_stroke_points(state, canvas.MAX_POINTS_PER_STROKE)
    assert state.total_points == 18_000
    assert len(state.operations) == 9

    # Fill the tenth stroke almost completely, then append past the turn cap.
    canvas.start_stroke(state, "stroke", 0, 4, _point())
    canvas.add_points(state, [_point()] * 1998)
    assert state.total_points == 19_999
    assert state.active is not None
    assert len(state.active.points) == 1999

    events = canvas.add_points(state, [_point()] * 10)
    assert len(events) == 1
    assert isinstance(events[0].payload, canvas.StrokePoints)
    assert len(events[0].payload.points) == 1
    assert state.total_points == canvas.MAX_TOTAL_POINTS
    assert len(state.active.points) == canvas.MAX_POINTS_PER_STROKE
    assert canvas.add_points(state, [_point()]) == []

    canvas.end_stroke(state)
    with pytest.raises(CanvasFullError):
        canvas.start_stroke(state, "stroke", 0, 4, _point())
    with pytest.raises(CanvasFullError):
        canvas.apply_op(state, clear_op())


def clear_op() -> Clear:
    return Clear()


def test_operation_cap_counts_pending_and_rejects_full() -> None:
    state = CanvasState()
    for _ in range(canvas.MAX_OPERATIONS - 1):
        canvas.apply_op(state, clear_op())
    assert len(state.operations) == 299

    events = canvas.apply_op(state, Fill(ink=2, x=10, y=20))
    assert len(events) == 1
    assert events[0].scope == SCOPE_GUESSERS
    assert events[0].type == "canvas_op_applied"
    assert events[0].payload == canvas.OpApplied(Fill(ink=2, x=10, y=20))
    assert len(state.operations) == canvas.MAX_OPERATIONS

    with pytest.raises(CanvasFullError):
        canvas.apply_op(state, Clear())
    with pytest.raises(CanvasFullError):
        canvas.start_stroke(state, "stroke", 0, 4, _point())


def test_operation_cap_rejects_new_stroke_with_pending_stroke() -> None:
    state = CanvasState()
    for _ in range(canvas.MAX_OPERATIONS - 1):
        canvas.apply_op(state, Clear())
    canvas.start_stroke(state, "stroke", 0, 4, _point())
    assert state.active is not None

    with pytest.raises(CanvasFullError):
        canvas.start_stroke(state, "stroke", 1, 8, _point())
    with pytest.raises(CanvasFullError):
        canvas.apply_op(state, Clear())

    canvas.end_stroke(state)
    assert len(state.operations) == canvas.MAX_OPERATIONS


def test_finish_turn_commits_active_stroke_and_noops_when_idle() -> None:
    state = CanvasState()
    assert canvas.finish_turn(state) == []

    canvas.start_stroke(state, "stroke", 5, 14, _point(4, 5))
    canvas.add_points(state, [_point(6, 7)])
    events = canvas.finish_turn(state)

    assert len(events) == 1
    assert events[0].scope == SCOPE_GUESSERS
    assert events[0].type == "canvas_stroke_ended"
    assert events[0].payload == canvas.StrokeEnded(cancel=False)
    assert state.active is None
    assert len(state.operations) == 1
    assert isinstance(state.operations[0], Stroke)
    assert state.operations[0].points == (_point(4, 5), _point(6, 7))
    assert canvas.finish_turn(state) == []
    assert len(state.operations) == 1


def test_fill_shape_and_clear_apply_and_emit_events() -> None:
    state = CanvasState()
    fill = Fill(ink=7, x=100.5, y=200.25)
    shape = Shape(
        shape="ellipse",
        ink=3,
        size=24,
        x1=0,
        y1=0,
        x2=800,
        y2=600,
    )
    clear = Clear()

    for op in (fill, shape, clear):
        events = canvas.apply_op(state, op)
        assert len(events) == 1
        assert events[0].scope == SCOPE_GUESSERS
        assert events[0].type == "canvas_op_applied"
        assert events[0].payload == canvas.OpApplied(op)
        assert state.operations[-1] == op

    assert state.operations == [fill, shape, clear]


def test_undo_pops_last_operation_including_clear() -> None:
    state = CanvasState()
    fill = Fill(ink=1, x=1, y=2)
    shape = Shape(shape="line", ink=2, size=4, x1=1, y1=2, x2=3, y2=4)
    clear = Clear()
    for op in (fill, shape, clear):
        canvas.apply_op(state, op)

    undone = canvas.apply_undo(state)
    assert len(undone) == 1
    assert undone[0].scope == SCOPE_GUESSERS
    assert undone[0].type == "canvas_undone"
    assert undone[0].payload == canvas.Undone()
    assert state.operations == [fill, shape]

    canvas.apply_undo(state)
    assert state.operations == [fill]
    canvas.apply_undo(state)
    assert state.operations == []


def test_undo_on_empty_canvas_is_silent_noop() -> None:
    state = CanvasState()
    assert canvas.apply_undo(state) == []
    assert state.operations == []
    assert state.total_points == 0


def test_undo_refunds_points_of_removed_stroke_and_erase() -> None:
    state = CanvasState()
    _fill_stroke_points(state, 5)
    _fill_stroke_points(state, 7)
    assert state.total_points == 12

    canvas.apply_undo(state)
    assert state.total_points == 5
    canvas.apply_undo(state)
    assert state.total_points == 0
    assert state.operations == []


def test_undo_during_active_stroke_is_rejected() -> None:
    state = CanvasState()
    canvas.apply_op(state, Clear())
    canvas.start_stroke(state, "stroke", 0, 4, _point())

    with pytest.raises(StrokeInProgressError) as exc_info:
        canvas.apply_undo(state)
    assert exc_info.value.code == "stroke_in_progress"
    assert len(state.operations) == 1
    assert state.active is not None


def test_add_points_and_end_stroke_without_active_raise() -> None:
    state = CanvasState()
    with pytest.raises(NoActiveStrokeError) as add_exc:
        canvas.add_points(state, [_point()])
    assert add_exc.value.code == "no_active_stroke"
    with pytest.raises(NoActiveStrokeError) as end_exc:
        canvas.end_stroke(state)
    assert end_exc.value.code == "no_active_stroke"
