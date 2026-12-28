"use client";

import { useCallback, useState } from "react";

import { DEFAULT_INK, DEFAULT_SIZE } from "./constants";

export type Tool = "brush" | "eraser" | "fill";

export interface ToolState {
  tool: Tool;
  ink: number;
  size: number;
  setTool: (tool: Tool) => void;
  setInk: (ink: number) => void;
  setSize: (size: number) => void;
}

export function useToolState(): ToolState {
  const [tool, setTool] = useState<Tool>("brush");
  const [ink, setInk] = useState(DEFAULT_INK);
  const [size, setSize] = useState(DEFAULT_SIZE);

  const selectTool = useCallback((next: Tool) => {
    setTool(next);
  }, []);

  return {
    tool,
    ink,
    size,
    setTool: selectTool,
    setInk,
    setSize,
  };
}
