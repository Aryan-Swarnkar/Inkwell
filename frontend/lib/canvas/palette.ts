import { COLOR_COUNT } from "./constants";

export interface Rgba {
  r: number;
  g: number;
  b: number;
  a: number;
}

export const INK_NAMES = [
  "black",
  "graphite",
  "white",
  "red",
  "orange",
  "yellow",
  "green",
  "teal",
  "blue",
  "purple",
  "pink",
  "brown",
] as const;

export const INK_TOKENS = [
  "--ink-1",
  "--ink-2",
  "--ink-3",
  "--ink-4",
  "--ink-5",
  "--ink-6",
  "--ink-7",
  "--ink-8",
  "--ink-9",
  "--ink-10",
  "--ink-11",
  "--ink-12",
] as const;

export const PAPER_TOKEN = "--bg-surface";

export interface CanvasPalette {
  inks: Rgba[];
  paper: Rgba;
}

function clampByte(value: number): number {
  return Math.min(255, Math.max(0, Math.round(value)));
}

function parseChannel(token: string): number {
  const trimmed = token.trim();
  if (trimmed.endsWith("%")) {
    const percent = Number(trimmed.slice(0, -1));
    if (!Number.isFinite(percent)) {
      throw new Error(`Unsupported color channel: ${token}`);
    }
    return clampByte((percent / 100) * 255);
  }
  const value = Number(trimmed);
  if (!Number.isFinite(value)) {
    throw new Error(`Unsupported color channel: ${token}`);
  }
  return clampByte(value);
}

function parseAlpha(token: string | undefined): number {
  if (token === undefined) {
    return 255;
  }
  const trimmed = token.trim();
  if (trimmed.endsWith("%")) {
    const percent = Number(trimmed.slice(0, -1));
    if (!Number.isFinite(percent)) {
      throw new Error(`Unsupported color alpha: ${token}`);
    }
    return clampByte((percent / 100) * 255);
  }
  const value = Number(trimmed);
  if (!Number.isFinite(value)) {
    throw new Error(`Unsupported color alpha: ${token}`);
  }
  return clampByte(value * 255);
}

/**
 * Parse the CSS color strings we read from design tokens: hex (#rgb, #rgba,
 * #rrggbb, #rrggbbaa) and rgb()/rgba() in comma or space syntax.
 */
export function parseCssColor(input: string): Rgba {
  const value = input.trim().toLowerCase();

  if (value.startsWith("#")) {
    const hex = value.slice(1);
    if (/^[0-9a-f]{3,4}$/.test(hex)) {
      const expanded = hex
        .split("")
        .map((digit) => digit + digit)
        .join("");
      return {
        r: parseInt(expanded.slice(0, 2), 16),
        g: parseInt(expanded.slice(2, 4), 16),
        b: parseInt(expanded.slice(4, 6), 16),
        a: expanded.length === 8 ? parseInt(expanded.slice(6, 8), 16) : 255,
      };
    }
    if (/^[0-9a-f]{6}([0-9a-f]{2})?$/.test(hex)) {
      return {
        r: parseInt(hex.slice(0, 2), 16),
        g: parseInt(hex.slice(2, 4), 16),
        b: parseInt(hex.slice(4, 6), 16),
        a: hex.length === 8 ? parseInt(hex.slice(6, 8), 16) : 255,
      };
    }
    throw new Error(`Unsupported hex color: ${input}`);
  }

  const rgbMatch = /^rgba?\((.*)\)$/.exec(value);
  if (!rgbMatch) {
    throw new Error(`Unsupported color: ${input}`);
  }

  const body = rgbMatch[1].trim();
  const slashParts = body.split("/");
  if (slashParts.length > 2) {
    throw new Error(`Unsupported color: ${input}`);
  }
  const channelPart = slashParts[0];
  const alphaFromSlash = slashParts[1]?.trim();
  const commaParts = channelPart
    .split(",")
    .map((part) => part.trim())
    .filter((part) => part.length > 0);
  const channels =
    commaParts.length > 1
      ? commaParts
      : channelPart.split(/\s+/).filter((part) => part.length > 0);

  if (channels.length < 3 || channels.length > 4) {
    throw new Error(`Unsupported color: ${input}`);
  }

  const alphaToken =
    channels.length === 4 ? channels[3] : alphaFromSlash;

  return {
    r: parseChannel(channels[0]),
    g: parseChannel(channels[1]),
    b: parseChannel(channels[2]),
    a: parseAlpha(alphaToken),
  };
}

export function resolveInk(palette: CanvasPalette, ink: number): Rgba {
  const index = Math.min(
    palette.inks.length - 1,
    Math.max(0, Math.trunc(ink))
  );
  return palette.inks[index] ?? palette.inks[0];
}

export function rgbaToCss({ r, g, b, a }: Rgba): string {
  if (a === 255) {
    return `rgb(${r}, ${g}, ${b})`;
  }
  return `rgba(${r}, ${g}, ${b}, ${(a / 255).toFixed(4)})`;
}

function readToken(styles: CSSStyleDeclaration, token: string): string {
  const value = styles.getPropertyValue(token).trim();
  if (!value) {
    throw new Error(`Missing color token ${token}`);
  }
  return value;
}

export function readCanvasPalette(root?: Element): CanvasPalette {
  const target = root ?? document.documentElement;
  const styles = getComputedStyle(target);
  const inks: Rgba[] = [];
  for (let index = 0; index < COLOR_COUNT; index += 1) {
    const token = INK_TOKENS[index];
    inks.push(parseCssColor(readToken(styles, token)));
  }
  return {
    inks,
    paper: parseCssColor(readToken(styles, PAPER_TOKEN)),
  };
}
