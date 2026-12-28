"use client";

import { useEffect, useState } from "react";

const COUNTDOWN_TICK_MS = 250;

/**
 * Return a clock advanced by the server offset measured when the deadline
 * message arrived, so countdowns do not depend on the local clock being right.
 */
export function useRemainingMs(
  endsAtMs: number | null,
  serverOffsetMs: number
): number | null {
  const [now, setNow] = useState(() => Date.now() + serverOffsetMs);

  useEffect(() => {
    const update = () => setNow(Date.now() + serverOffsetMs);
    update();
    const interval = window.setInterval(update, COUNTDOWN_TICK_MS);
    return () => window.clearInterval(interval);
  }, [serverOffsetMs]);

  if (endsAtMs === null) {
    return null;
  }
  return Math.max(0, endsAtMs - now);
}

export function formatClock(remainingMs: number | null): string {
  if (remainingMs === null) {
    return "—";
  }
  const totalSeconds = Math.max(0, Math.ceil(remainingMs / 1000));
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${minutes}:${String(seconds).padStart(2, "0")}`;
}
