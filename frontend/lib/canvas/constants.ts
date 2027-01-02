export const CANVAS_WIDTH = 800;
export const CANVAS_HEIGHT = 600;

export const BRUSH_SIZES = [4, 8, 14, 24, 40] as const;
export const DEFAULT_SIZE = 8;
export const DEFAULT_INK = 0;

export const COLOR_COUNT = 12;

export const SHAPE_KINDS = ["line", "rect", "ellipse"] as const;
export const STROKE_KINDS = ["stroke", "erase"] as const;

export const MAX_OPERATIONS = 300;
export const MAX_POINTS_PER_STROKE = 2000;
export const MAX_TOTAL_POINTS = 20_000;
export const MAX_POINTS_PER_MESSAGE = 100;

/** Width scale bounds: pressure 0..1 maps to 0.5..1.5. */
export const PRESSURE_MIN = 0.5;
export const PRESSURE_MAX = 1.5;
export const DEFAULT_PRESSURE = 0.5;

export const MIN_POINT_DISTANCE = 1;
export const MIN_SHAPE_DRAG = 2;
