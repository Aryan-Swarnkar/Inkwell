"use client";

import { useCallback, useState } from "react";

import { BRUSH_SIZES, DEFAULT_INK, DEFAULT_SIZE } from "./constants";

export type Tool =
  | "brush"
  | "eraser"
  | "fill"
  | "line"
  | "rect"
  | "ellipse";

export interface ToolState {
  tool: Tool;
  ink: number;
  size: number;
  setTool: (tool: Tool) => void;
  setInk: (ink: number) => void;
  setSize: (size: number) => void;
  stepSize: (direction: -1 | 1) => void;
}

export function useToolState(): ToolState {
  const [tool, setTool] = useState<Tool>("brush");
  const [ink, setInk] = useState(DEFAULT_INK);
  const [size, setSize] = useState(DEFAULT_SIZE);

  const stepSize = useCallback((direction: -1 | 1) => {
    setSize((current) => {
      const currentIndex = BRUSH_SIZES.findIndex((option) => option === current);
      const baseIndex = currentIndex === -1 ? 0 : currentIndex;
      const nextIndex = Math.min(
        BRUSH_SIZES.length - 1,
        Math.max(0, baseIndex + direction)
      );
      return BRUSH_SIZES[nextIndex];
    });
  }, []);

  return {
    tool,
    ink,
    size,
    setTool,
    setInk,
    setSize,
    stepSize,
  };
}
