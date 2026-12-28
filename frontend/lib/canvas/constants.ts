export const CANVAS_WIDTH = 800;
export const CANVAS_HEIGHT = 600;

export const BRUSH_SIZES = [4, 8, 14, 24, 40] as const;
export const DEFAULT_SIZE = 8;
export const DEFAULT_INK = 0;

export const COLOR_COUNT = 12;

export const MAX_OPERATIONS = 300;
export const MAX_POINTS_PER_STROKE = 2000;

/** Width scale bounds: pressure 0..1 maps to 0.5..1.5. */
export const PRESSURE_MIN = 0.5;
export const PRESSURE_MAX = 1.5;
export const DEFAULT_PRESSURE = 0.5;

export const MIN_POINT_DISTANCE = 1;
export const MIN_SHAPE_DRAG = 2;
