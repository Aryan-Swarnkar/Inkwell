"""Pure canvas operation storage and validation for a single turn.

The server only stores vector operations; it never rasterizes. Fill results are
computed by each client from the shared 800x600 grid.
"""

from dataclasses import dataclass, field, replace
from typing import ClassVar, Literal

from app.game.errors import (
    CanvasFullError,
    NoActiveStrokeError,
    StrokeInProgressError,
)
from app.game.events import SCOPE_GUESSERS, Event

CANVAS_WIDTH = 800
CANVAS_HEIGHT = 600
COLOR_COUNT = 12
BRUSH_SIZES = (4, 8, 14, 24, 40)
SHAPE_KINDS = ("line", "rect", "ellipse")
STROKE_KINDS = ("stroke", "erase")

MAX_OPERATIONS = 300
MAX_POINTS_PER_STROKE = 2000
MAX_TOTAL_POINTS = 20_000
MAX_POINTS_PER_MESSAGE = 100

type BrushSize = Literal[4, 8, 14, 24, 40]
type ShapeKind = Literal["line", "rect", "ellipse"]
type StrokeKind = Literal["stroke", "erase"]


@dataclass(frozen=True, slots=True)
class Point:
    x: float
    y: float
    p: float | None = None


@dataclass(frozen=True, slots=True)
class Stroke:
    ink: int
    size: BrushSize
    points: tuple[Point, ...]
    kind: ClassVar[Literal["stroke"]] = "stroke"


@dataclass(frozen=True, slots=True)
class Erase:
    size: BrushSize
    points: tuple[Point, ...]
    kind: ClassVar[Literal["erase"]] = "erase"


@dataclass(frozen=True, slots=True)
class Fill:
    ink: int
    x: float
    y: float
    kind: ClassVar[Literal["fill"]] = "fill"


@dataclass(frozen=True, slots=True)
class Shape:
    shape: ShapeKind
    ink: int
    size: BrushSize
    x1: float
    y1: float
    x2: float
    y2: float
    kind: ClassVar[Literal["shape"]] = "shape"


@dataclass(frozen=True, slots=True)
class Clear:
    kind: ClassVar[Literal["clear"]] = "clear"


type StrokeOperation = Stroke | Erase
type DrawOperation = Fill | Shape | Clear
type CanvasOperation = StrokeOperation | DrawOperation


@dataclass(slots=True)
class CanvasState:
    operations: list[CanvasOperation] = field(default_factory=list)
    active: StrokeOperation | None = None
    total_points: int = 0


@dataclass(frozen=True, slots=True)
class StrokeStarted:
    kind: StrokeKind
    ink: int | None
    size: BrushSize
    point: Point


@dataclass(frozen=True, slots=True)
class StrokePoints:
    points: tuple[Point, ...]


@dataclass(frozen=True, slots=True)
class StrokeEnded:
    cancel: bool = False


@dataclass(frozen=True, slots=True)
class OpApplied:
    op: DrawOperation


@dataclass(frozen=True, slots=True)
class Undone:
    pass


def _guessers_event(event_type: str, payload: object) -> Event:
    return Event(scope=SCOPE_GUESSERS, type=event_type, payload=payload)


def _at_operation_cap(state: CanvasState) -> bool:
    pending = 1 if state.active is not None else 0
    return len(state.operations) + pending >= MAX_OPERATIONS


def start_stroke(
    state: CanvasState,
    kind: StrokeKind,
    ink: int | None,
    size: BrushSize,
    point: Point,
) -> list[Event]:
    """Start a new active stroke, committing a dangling one first."""
    if kind == "stroke" and ink is None:
        raise ValueError("A brush stroke requires an ink index.")
    if kind == "erase" and ink is not None:
        raise ValueError("An eraser stroke cannot carry an ink index.")
    if state.total_points >= MAX_TOTAL_POINTS or _at_operation_cap(state):
        raise CanvasFullError()

    events: list[Event] = []
    if state.active is not None:
        committed = state.active
        state.operations.append(committed)
        state.active = None
        events.append(_guessers_event("canvas_stroke_ended", StrokeEnded()))

    if kind == "stroke":
        assert ink is not None
        active: StrokeOperation = Stroke(ink=ink, size=size, points=(point,))
    else:
        active = Erase(size=size, points=(point,))
    state.active = active
    state.total_points += 1
    events.append(
        _guessers_event(
            "canvas_stroke_started",
            StrokeStarted(kind=kind, ink=ink, size=size, point=point),
        )
    )
    return events


def add_points(
    state: CanvasState, points: list[Point] | tuple[Point, ...]
) -> list[Event]:
    """Append points to the active stroke, ignoring anything beyond the caps."""
    active = state.active
    if active is None:
        raise NoActiveStrokeError()

    stroke_room = MAX_POINTS_PER_STROKE - len(active.points)
    total_room = MAX_TOTAL_POINTS - state.total_points
    accepted_count = min(len(points), max(0, stroke_room), max(0, total_room))
    if accepted_count <= 0:
        return []

    accepted = tuple(points[:accepted_count])
    state.active = replace(active, points=active.points + accepted)
    state.total_points += accepted_count
    return [_guessers_event("canvas_stroke_points", StrokePoints(points=accepted))]


def end_stroke(state: CanvasState, *, cancel: bool = False) -> list[Event]:
    """Commit or discard the active stroke."""
    active = state.active
    if active is None:
        raise NoActiveStrokeError()

    state.active = None
    if cancel:
        state.total_points -= len(active.points)
        return [_guessers_event("canvas_stroke_ended", StrokeEnded(cancel=True))]

    state.operations.append(active)
    return [_guessers_event("canvas_stroke_ended", StrokeEnded())]


def finish_turn(state: CanvasState) -> list[Event]:
    """Commit any in-progress stroke before the turn ends."""
    active = state.active
    if active is None:
        return []
    state.active = None
    state.operations.append(active)
    return [_guessers_event("canvas_stroke_ended", StrokeEnded())]


def apply_op(state: CanvasState, op: DrawOperation) -> list[Event]:
    """Append a fill, shape, or clear operation to the turn."""
    if state.total_points >= MAX_TOTAL_POINTS or _at_operation_cap(state):
        raise CanvasFullError()
    state.operations.append(op)
    return [_guessers_event("canvas_op_applied", OpApplied(op=op))]


def apply_undo(state: CanvasState) -> list[Event]:
    """Remove the last committed operation; an empty undo is a silent no-op."""
    if state.active is not None:
        raise StrokeInProgressError()
    if not state.operations:
        return []
    removed = state.operations.pop()
    if isinstance(removed, (Stroke, Erase)):
        state.total_points = max(0, state.total_points - len(removed.points))
    return [_guessers_event("canvas_undone", Undone())]
