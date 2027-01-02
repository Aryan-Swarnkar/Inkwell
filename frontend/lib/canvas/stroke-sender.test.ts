import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ClientMessage } from "@/lib/messages";

import { createStrokeSender } from "./stroke-sender";

function makeSender() {
  const sent: ClientMessage[] = [];
  const sender = createStrokeSender({
    send: (message) => {
      sent.push(message);
      return true;
    },
  });
  return { sender, sent };
}

const START = {
  kind: "stroke" as const,
  ink: 0,
  size: 8,
  point: { x: 1, y: 2 },
};

function points(count: number) {
  return Array.from({ length: count }, (_, index) => ({
    x: index,
    y: index,
  }));
}

describe("createStrokeSender", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("sends stroke_start immediately and batches points every 40 ms", () => {
    const { sender, sent } = makeSender();
    sender.start(START);
    expect(sent).toEqual([
      { type: "stroke_start", payload: START },
    ]);

    sender.points([{ x: 2, y: 3 }]);
    expect(sent).toHaveLength(1);
    vi.advanceTimersByTime(39);
    expect(sent).toHaveLength(1);
    vi.advanceTimersByTime(1);
    expect(sent).toEqual([
      { type: "stroke_start", payload: START },
      {
        type: "stroke_points",
        payload: { points: [{ x: 2, y: 3 }] },
      },
    ]);
  });

  it("combines points within one 40 ms window into a single batch", () => {
    const { sender, sent } = makeSender();
    sender.start(START);
    sender.points([{ x: 2, y: 2 }]);
    vi.advanceTimersByTime(20);
    sender.points([{ x: 3, y: 3 }]);
    vi.advanceTimersByTime(20);
    expect(sent).toHaveLength(2);
    expect(sent[1]).toEqual({
      type: "stroke_points",
      payload: { points: [{ x: 2, y: 2 }, { x: 3, y: 3 }] },
    });
  });

  it("splits batches over 100 points and flushes the rest on end", () => {
    const { sender, sent } = makeSender();
    sender.start(START);
    sender.points(points(250));
    vi.advanceTimersByTime(40);

    const batchMessages = sent.slice(1);
    expect(batchMessages).toHaveLength(3);
    expect(
      batchMessages.map((message) =>
        message.type === "stroke_points" ? message.payload.points.length : 0
      )
    ).toEqual([100, 100, 50]);

    sender.points([{ x: 7, y: 7 }, { x: 8, y: 8 }]);
    sender.end();
    expect(sent).toHaveLength(6);
    expect(sent[4]).toEqual({
      type: "stroke_points",
      payload: { points: [{ x: 7, y: 7 }, { x: 8, y: 8 }] },
    });
    expect(sent.at(-1)).toEqual({
      type: "stroke_end",
      payload: { cancel: false },
    });
  });

  it("flushes pending points and all chunks when ending before the timer", () => {
    const { sender, sent } = makeSender();
    sender.start(START);
    sender.points(points(120));
    sender.end();

    expect(sent).toHaveLength(4);
    expect(sent[1]).toEqual({
      type: "stroke_points",
      payload: { points: points(100) },
    });
    expect(sent[2]).toEqual({
      type: "stroke_points",
      payload: { points: points(20).map((_, index) => ({ x: 100 + index, y: 100 + index })) },
    });
    expect(sent[3]).toEqual({
      type: "stroke_end",
      payload: { cancel: false },
    });
    expect(vi.getTimerCount()).toBe(0);
  });

  it("cancel discards buffered points and sends cancel", () => {
    const { sender, sent } = makeSender();
    sender.start(START);
    sender.points([{ x: 2, y: 2 }]);
    sender.end(true);

    expect(sent).toEqual([
      { type: "stroke_start", payload: START },
      { type: "stroke_end", payload: { cancel: true } },
    ]);
    expect(vi.getTimerCount()).toBe(0);
  });

  it("ignores points before start and after end", () => {
    const { sender, sent } = makeSender();
    sender.points([{ x: 1, y: 1 }]);
    vi.advanceTimersByTime(40);
    expect(sent).toHaveLength(0);

    sender.start(START);
    sender.end();
    sender.points([{ x: 2, y: 2 }]);
    sender.end();
    vi.advanceTimersByTime(40);
    expect(sent).toEqual([
      { type: "stroke_start", payload: START },
      { type: "stroke_end", payload: { cancel: false } },
    ]);
  });

  it("reset drops buffered points without sending", () => {
    const { sender, sent } = makeSender();
    sender.start(START);
    sender.points([{ x: 2, y: 2 }]);
    sender.reset();
    vi.advanceTimersByTime(40);
    expect(sent).toEqual([{ type: "stroke_start", payload: START }]);
    expect(vi.getTimerCount()).toBe(0);
  });
});
