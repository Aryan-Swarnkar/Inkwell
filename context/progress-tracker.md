# Progress Tracker

Update this file after every meaningful implementation change.

## Current Phase

- Unit 02 (app-shell) complete.

## Current Goal

- Plan Unit 03: write the next spec before implementing.

## Completed

- Grill-me session: all major product and architecture decisions resolved (see Architecture Decisions).
- Six context files, `AGENTS.md`, and `context/specs/00-build-plan.md` written.
- Repo linked to `github.com/Aryan-Swarnkar/Inkwell`; `main` and `Development` branches created.
- Unit 01 (design-system): Next.js 16.5.3 (TypeScript, ESLint, Tailwind v4, App Router, strict) in `frontend/`; shadcn/ui v4.24.1 (Radix, nova preset) with Button, Card, Dialog, Input, Tabs, Textarea, ScrollArea; Lucide; `cn()` (`clsx` + `tailwind-merge`); sketchbook tokens, ink palette, type scale, radii, `shadow-paper`, Bricolage Grotesque / Instrument Sans / Geist Mono in `globals.css` and `layout.tsx`; temporary `/design` preview; empty `frontend/public/3d/` and `context/design-refs/`.
- Unit 02 (app-shell): `Navbar` (Inkwell wordmark, disabled Sign in) rendered above children in `layout.tsx`; server home page with client `NicknameForm` (Random name, inline validation, Quick Play and Create room disabled until valid); `validateNickname` and exported rule constants in `lib/validation.ts` plus local name list in `lib/nicknames.ts`; `/room/[code]` placeholder showing the code in mono and "Lobby coming soon"; `AppDialog` wrapper in `components/shell/app-dialog.tsx` with a controlled demo on `/design`; global `prefers-reduced-motion` rule; approved `tabs.tsx` orientation pass-through.
- Unit 02 review fixes: accent tokens changed to `--accent-primary` `#B33923`, `--accent-hover` `#99301E`, `--accent-contrast` `#FFF8F2` (5.66:1 label on accent, 7.14:1 label on hover, 5.57:1 accent on paper, 4.71:1 on tabletop, 5.86:1 on raised); primary buttons override generated `hover:bg-primary/80` with `hover:bg-accent-hover`; `/design` line-tab triggers use `text-muted-foreground` (5.35:1 on paper, 4.53:1 on tabletop); `--ring` and `--state-warning` left unchanged.

## In Progress

- None.

## Next Up

- Unit 03 (spec to be written).

## Open Questions

- "Best drawing": proposal is a thumbs-up from other players at turn end; the count feeds the best-drawings stat. Confirm.
- Profanity filter: default is a maintained Python library plus our own extra word list. Confirm.
- VPS reverse proxy: default is Caddy (automatic HTTPS). Confirm.
- Project name: "Inkwell" is a working title.
- Fonts are provisional: Bricolage Grotesque, Instrument Sans and Geist Mono are wired. Confirm impressions on `/design` before swapping anything.

## Architecture Decisions

- Stack: Next.js frontend + FastAPI WebSocket game server. Why: user's Python backend stack, learning goal.
- Live state in memory behind a `RoomStore` interface. Why: simplest to learn and debug; the interface allows Redis later. Consequence: single server instance in v1.
- Vector stroke syncing over WebSocket. Why: tiny payloads, enables undo, fill and late-join replay.
- Server-authoritative state machine. Why: anti-cheat foundation; the host leaving cannot kill the game.
- PostgreSQL + SQLAlchemy for durable data; Clerk for optional login; guests use a signed session token.
- Guest bans are temporary (session token + IP); permanent bans are for accounts only. Why: guests can always clear cookies, so honesty about the limit.
- Disconnect: hold slot about 60 s; drawer disconnect skips the turn. Why: flaky mobile networks without stalling the room.
- Hints: server reveals letters on a timer; unrevealed letters are never sent to guessers.
- Hosting: Docker Compose on one VPS (Caddy, Next.js, FastAPI, Postgres).
- UI: light, warm "sketchbook" look with one vermilion accent, following the unslop rules.
- Defaults: players 2-12 (8), rounds 2-10 (3), draw time 30-180 s (80), 3 word choices.

## Session Notes

- Methodology source: the Ghost AI six-file context system (JavaScript Mastery).
- Specs are written one at a time using the grill-me skill, just before each unit is built.
- Unit 01: generated `components/ui/*` import `cn` from the `cn` package and must not be edited; app code uses `cn()` from `frontend/lib/utils.ts`. See `context/ui-context.md` for radius, padding, ring, shadow and overlay overrides passed via `className`.
- Unit 01: `next.config.ts` sets `agentRules: false` and `experimental.agentUpgrade: false` so `next dev` does not generate `frontend/AGENTS.md`.
- Unit 01: `/design` is temporary and `frontend/public/3d/` is empty by design; later units add 3D assets without adding libraries in unit 01.
- Unit 01 verification: `npm run lint` and `npm run build` pass; `/design` renders all tokens and components in headless Edge at 1440 px, including with `prefers-color-scheme: dark` emulated (theme stays light). A shadcn registry dry run reported all seven `components/ui/*` files identical to generated output.
- Unit 01 fix: `shadow-paper` now sets Tailwind's `--tw-shadow` slot and uses the standard box-shadow stack, so DialogContent keeps its 1px `ring-border` alongside the warm shadow (previously the utility overwrote the ring).
- Unit 01 fonts: reviewed on `/design` — Bricolage Grotesque gives headings character, Geist Mono is clear for codes and timers; Instrument Sans is calm but the most conventional of the three. No swap made; user confirmation still open.
- Unit 02 verification: `npm run lint` and `npm run build` pass (`/` and `/design` static, `/room/[code]` partial prerender with dynamic code). Production build checked in headless Edge at 360 px and 1280 px: 82 checks passed (home validation states and Random name, room placeholder, dialog open/close/Esc/focus return, contrast, reduced motion, keyboard focus, no horizontal overflow). Home, room, and design dialog screenshots reviewed.
- Unit 02 AppDialog focus: the controlled dialog has no Radix `DialogTrigger`, so `AppDialog` records the element focused before opening in `onOpenAutoFocus` and restores focus to it in `onCloseAutoFocus`, preventing Radix's default from leaving focus on `body`. Verified focus returns to "Open dialog" after Esc and Stay via real mouse and keyboard input.
- Unit 02 reduced motion: the global rule sets animation/transition durations to 0.01 ms, limits animations to one iteration, and disables smooth scrolling; verified dialog animation and transition computed durations drop to 1e-05s.
- Unit 02 contrast: `--state-warning` (`#A8620F`) is 4.44:1 on paper and 3.76:1 on tabletop, below 4.5:1 for normal text; approved to leave unchanged for now. `--ring` (`#D4432A`) was also left unchanged.
