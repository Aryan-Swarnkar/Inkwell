import { DEFAULT_PRESSURE, PRESSURE_MAX, PRESSURE_MIN } from "./constants";

/**
 * Pressure stored on a point: pen and touch always store a rounded 0..1 value
 * (missing/zero hardware pressure becomes 0.5); mouse and other pointers omit it.
 */
export function normalizePressure(
  pointerType: string,
  pressure: number
): number | undefined {
  if (pointerType !== "pen" && pointerType !== "touch") {
    return undefined;
  }
  if (!Number.isFinite(pressure) || pressure <= 0) {
    return DEFAULT_PRESSURE;
  }
  const clamped = Math.min(1, Math.max(0, pressure));
  return Math.round(clamped * 100) / 100;
}

export function pressureScale(pressure: number | undefined): number {
  if (pressure === undefined) {
    return 1;
  }
  const clamped = Math.min(1, Math.max(0, pressure));
  return PRESSURE_MIN + clamped * (PRESSURE_MAX - PRESSURE_MIN);
}
