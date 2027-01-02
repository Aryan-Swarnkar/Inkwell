"""Pydantic models and converters for canvas sync messages."""

from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StrictBool,
    ValidationInfo,
    field_validator,
    model_validator,
)

from app.game import canvas as canvas_game


def _strict_brush_size(value: object) -> object:
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or value not in canvas_game.BRUSH_SIZES
    ):
        raise ValueError("Brush size must be one of 4, 8, 14, 24, 40.")
    return value


InkIndex = Annotated[int, Field(strict=True, ge=0, le=canvas_game.COLOR_COUNT - 1)]
BrushSize = Annotated[Literal[4, 8, 14, 24, 40], BeforeValidator(_strict_brush_size)]
type ShapeKind = Literal["line", "rect", "ellipse"]
type StrokeKind = Literal["stroke", "erase"]


class CanvasModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PointPayload(CanvasModel):
    x: float = Field(ge=0, le=canvas_game.CANVAS_WIDTH, allow_inf_nan=False)
    y: float = Field(ge=0, le=canvas_game.CANVAS_HEIGHT, allow_inf_nan=False)
    p: float | None = Field(default=None, ge=0, le=1, allow_inf_nan=False)

    @field_validator("x", "y", "p", mode="before")
    @classmethod
    def validate_numbers(cls, value: object, info: ValidationInfo) -> object:
        if value is None and info.field_name == "p":
            return None
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("Coordinates must be numbers.")
        return float(value)


class StrokeOperationPayload(CanvasModel):
    kind: Literal["stroke"] = "stroke"
    ink: InkIndex
    size: BrushSize
    points: list[PointPayload] = Field(
        min_length=1, max_length=canvas_game.MAX_POINTS_PER_STROKE
    )


class EraseOperationPayload(CanvasModel):
    kind: Literal["erase"] = "erase"
    size: BrushSize
    points: list[PointPayload] = Field(
        min_length=1, max_length=canvas_game.MAX_POINTS_PER_STROKE
    )


class FillOperationPayload(CanvasModel):
    kind: Literal["fill"] = "fill"
    ink: InkIndex
    x: float = Field(ge=0, le=canvas_game.CANVAS_WIDTH, allow_inf_nan=False)
    y: float = Field(ge=0, le=canvas_game.CANVAS_HEIGHT, allow_inf_nan=False)

    @field_validator("x", "y", mode="before")
    @classmethod
    def validate_numbers(cls, value: object) -> object:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("Coordinates must be numbers.")
        return float(value)


class ShapeOperationPayload(CanvasModel):
    kind: Literal["shape"] = "shape"
    shape: ShapeKind
    ink: InkIndex
    size: BrushSize
    x1: float = Field(ge=0, le=canvas_game.CANVAS_WIDTH, allow_inf_nan=False)
    y1: float = Field(ge=0, le=canvas_game.CANVAS_HEIGHT, allow_inf_nan=False)
    x2: float = Field(ge=0, le=canvas_game.CANVAS_WIDTH, allow_inf_nan=False)
    y2: float = Field(ge=0, le=canvas_game.CANVAS_HEIGHT, allow_inf_nan=False)

    @field_validator("x1", "y1", "x2", "y2", mode="before")
    @classmethod
    def validate_numbers(cls, value: object) -> object:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("Coordinates must be numbers.")
        return float(value)


class ClearOperationPayload(CanvasModel):
    kind: Literal["clear"] = "clear"


type CanvasOperationPayload = Annotated[
    StrokeOperationPayload
    | EraseOperationPayload
    | FillOperationPayload
    | ShapeOperationPayload
    | ClearOperationPayload,
    Field(discriminator="kind"),
]
type DrawOperationPayload = Annotated[
    FillOperationPayload | ShapeOperationPayload | ClearOperationPayload,
    Field(discriminator="kind"),
]
type ActiveStrokePayload = Annotated[
    StrokeOperationPayload | EraseOperationPayload,
    Field(discriminator="kind"),
]


def point_from_payload(point: PointPayload) -> canvas_game.Point:
    return canvas_game.Point(x=point.x, y=point.y, p=point.p)


def point_to_payload(point: canvas_game.Point) -> PointPayload:
    return PointPayload(x=point.x, y=point.y, p=point.p)


def draw_operation_from_payload(
    op: DrawOperationPayload,
) -> canvas_game.DrawOperation:
    if isinstance(op, FillOperationPayload):
        return canvas_game.Fill(ink=op.ink, x=op.x, y=op.y)
    if isinstance(op, ShapeOperationPayload):
        return canvas_game.Shape(
            shape=op.shape,
            ink=op.ink,
            size=op.size,
            x1=op.x1,
            y1=op.y1,
            x2=op.x2,
            y2=op.y2,
        )
    return canvas_game.Clear()


def draw_operation_to_payload(
    op: canvas_game.DrawOperation,
) -> DrawOperationPayload:
    if isinstance(op, canvas_game.Fill):
        return FillOperationPayload(ink=op.ink, x=op.x, y=op.y)
    if isinstance(op, canvas_game.Shape):
        return ShapeOperationPayload(
            shape=op.shape,
            ink=op.ink,
            size=op.size,
            x1=op.x1,
            y1=op.y1,
            x2=op.x2,
            y2=op.y2,
        )
    return ClearOperationPayload()


def operation_to_payload(
    op: canvas_game.CanvasOperation,
) -> CanvasOperationPayload:
    if isinstance(op, canvas_game.Stroke):
        return StrokeOperationPayload(
            ink=op.ink,
            size=op.size,
            points=[point_to_payload(point) for point in op.points],
        )
    if isinstance(op, canvas_game.Erase):
        return EraseOperationPayload(
            size=op.size,
            points=[point_to_payload(point) for point in op.points],
        )
    return draw_operation_to_payload(op)


def stroke_operation_to_payload(
    op: canvas_game.StrokeOperation,
) -> ActiveStrokePayload:
    if isinstance(op, canvas_game.Stroke):
        return StrokeOperationPayload(
            ink=op.ink,
            size=op.size,
            points=[point_to_payload(point) for point in op.points],
        )
    return EraseOperationPayload(
        size=op.size,
        points=[point_to_payload(point) for point in op.points],
    )


class StrokeStartPayload(CanvasModel):
    kind: StrokeKind
    ink: InkIndex | None = None
    size: BrushSize
    point: PointPayload

    @model_validator(mode="after")
    def validate_ink(self) -> "StrokeStartPayload":
        if self.kind == "stroke" and self.ink is None:
            raise ValueError("ink is required for a stroke.")
        if self.kind == "erase" and self.ink is not None:
            raise ValueError("ink is only allowed for a stroke.")
        return self


class StrokePointsPayload(CanvasModel):
    points: list[PointPayload] = Field(
        min_length=1, max_length=canvas_game.MAX_POINTS_PER_MESSAGE
    )


class StrokeEndPayload(CanvasModel):
    cancel: StrictBool = False


class CanvasOpPayload(CanvasModel):
    op: DrawOperationPayload


class CanvasStrokeStartedPayload(CanvasModel):
    kind: StrokeKind
    ink: InkIndex | None = None
    size: BrushSize
    point: PointPayload


class CanvasStrokePointsPayload(CanvasModel):
    points: list[PointPayload] = Field(min_length=1, max_length=100)


class CanvasStrokeEndedPayload(CanvasModel):
    cancel: bool = False


class CanvasOpAppliedPayload(CanvasModel):
    op: DrawOperationPayload


class CanvasUndonePayload(CanvasModel):
    pass


class CanvasStatePayload(CanvasModel):
    operations: list[CanvasOperationPayload] = Field(
        max_length=canvas_game.MAX_OPERATIONS
    )
    active_stroke: ActiveStrokePayload | None = None
