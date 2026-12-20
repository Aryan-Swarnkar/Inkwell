# UI Context

> Design rules adapted from the "unslop" approach by Damir Sokolovsky (@heydamir), CC BY 4.0, github.com/heydamir/unslop.

## Visual Idea

One sentence: **a sketchbook on a table.** Warm paper, graphite-dark ink, and exactly one vermilion accent. The interface is quiet. All color and craft live in the drawings themselves, which are the product's only loud moment.

Signature details (only this product has them):

- The canvas is a physical sheet of paper with a soft, layered shadow, sitting on a slightly darker tabletop.
- The secret word is shown as pencil-underlined blanks that fill in letter by letter.
- The drawer's name carries a small pencil mark, not an emoji.

## Theme

Light only. No dark mode in v1. No gradients, no glows, no neon, no glassmorphism. Chrome (navbars, panels, buttons) uses tinted neutrals plus one accent. Nothing decorative that is not carrying information.

## Colors

All components must use these tokens. No hardcoded hex values.

| Role | CSS Variable | Value |
| --- | --- | --- |
| Tabletop (page background) | `--bg-base` | `#EBE4D6` |
| Paper (canvas, cards) | `--bg-surface` | `#FAF7F0` |
| Raised surface (dialogs) | `--bg-raised` | `#FFFDF8` |
| Primary text (ink) | `--text-primary` | `#221E18` |
| Muted text | `--text-muted` | `#6E6558` |
| Border | `--border-default` | `#D8CFBD` |
| Strong border | `--border-strong` | `#B9AE98` |
| Accent (vermilion) | `--accent-primary` | `#B33923` |
| Accent hover | `--accent-hover` | `#99301E` |
| Accent text on accent | `--accent-contrast` | `#FFF8F2` |
| Success (correct guess) | `--state-success` | `#3F7D4E` |
| Error | `--state-error` | `#B3261E` |
| Warning (timer low) | `--state-warning` | `#A8620F` |
| Focus ring | `--ring` | `#D4432A` |

Drawing palette (content colors, used only inside the canvas color picker, defined as `--ink-1` to `--ink-12`). These are the only saturated colors in the UI.

| Token | Name | Value |
| --- | --- | --- |
| `--ink-1` | Black | `#221E18` |
| `--ink-2` | Graphite | `#5C5449` |
| `--ink-3` | White | `#FFFFFF` |
| `--ink-4` | Red | `#D4432A` |
| `--ink-5` | Orange | `#DE7A28` |
| `--ink-6` | Yellow | `#E3B02B` |
| `--ink-7` | Green | `#4C8C4A` |
| `--ink-8` | Teal | `#2F8C86` |
| `--ink-9` | Blue | `#356FA8` |
| `--ink-10` | Purple | `#7A559C` |
| `--ink-11` | Pink | `#C95E8E` |
| `--ink-12` | Brown | `#8A5C3B` |

shadcn tokens (`--background`, `--foreground`, `--card`, `--primary`, `--border`, `--ring`, etc.) are mapped to the tokens above in `globals.css`.

## Typography

| Role | Font | Variable |
| --- | --- | --- |
| Headings, word blanks, big numbers | Bricolage Grotesque | `--font-display` |
| UI text | Instrument Sans | `--font-sans` |
| Room codes, scores in tables | Geist Mono | `--font-mono` |

Sizes: 12 / 14 / 16 base / 20 / 28 / 40. Weight 400 body, 500 labels, 700 display. Line height 1.5 body, 1.15 display. Tabular numbers for scores and timers.

## Spacing and Depth

- 4 px base unit. Use 4, 8, 12, 16, 24, 32, 48. No odd values.
- Borders 1 px `--border-default`.
- One shadow style: soft, two-layer, warm-tinted (e.g. 0 1px 2px and 0 8px 24px at low opacity of `--text-primary`). Used on the canvas sheet and dialogs only.

## Border Radius

| Context | Class |
| --- | --- |
| Inline / small UI (buttons, inputs, chips) | `rounded-md` (6 px) |
| Cards / panels | `rounded-lg` (10 px) |
| Modals / canvas sheet | `rounded-xl` (14 px) |

## Component Library

shadcn/ui on top of Tailwind. Components live in `components/ui/`. Use the CLI to add components, never write them from scratch, never edit them after generation. App-specific components wrap them.

Notes from the installed shadcn CLI (v4, Radix base, `nova` preset), so later units expect them:

- Generated `components/ui/*` files import `cn` from the `cn` package. App code uses `cn()` from `frontend/lib/utils.ts` (`clsx` + `tailwind-merge`).
- Generated defaults differ from this file in places: Button uses `rounded-lg`, Card uses `rounded-xl`, and DialogContent's overlay includes `backdrop-blur-xs`. Never edit `components/ui/*`; pass radius classes via `className` from app code, and `--blur-xs` is set to `0px` in `globals.css` so overlays never blur. `--color-black` is mapped to `--text-primary`, so the overlay dims with ink.
- Button and Input/Textarea default to `px-2.5` (10 px); pass `px-3` (and `gap-2` for icon buttons) via `className` in app code to stay on the 4 px grid. Card and DialogContent ring with `ring-foreground/10`; pass `ring-border` where the default border token is wanted (plus `shadow-paper` on DialogContent). Tabs' `default` variant adds `shadow-sm` (Tailwind's black-tinted default); use `variant="line"` or pass `shadow-none`.
- `dark:` classes exist in generated components but are inert: `globals.css` has no `.dark` block and scopes the `dark` variant to a `.dark` class that is never applied, so the theme stays light even when the OS prefers dark.
- Generated default-variant `Button` uses `hover:bg-primary/80`, which drops label contrast on hover. Primary buttons pass `hover:bg-accent-hover` via `className` in app code so hover stays on the solid darker accent token.
- `components/ui/tabs.tsx` carries one approved generated-file patch: `orientation={orientation}` is passed to the Radix Tabs root so vertical tabs behave correctly. All other generated files are unchanged.
- The warm paper shadow is `--shadow-paper` plus the `shadow-paper` utility, defined in `globals.css`. The utility feeds Tailwind's `--tw-shadow` slot and box-shadow stack, so it composes with `ring-*` borders (e.g. `ring-border shadow-paper` on DialogContent) instead of overwriting them.
- Shared dialogs use `components/shell/app-dialog.tsx`: controlled `open`/`onOpenChange`, required `title`, optional `description`, `children` and `footer`. It applies `--bg-raised`, `rounded-xl`, `ring-border`, `shadow-paper` and 150 ms ease-out, and restores focus to the element focused before opening on close (controlled use has no Radix `DialogTrigger`).

## Layout Patterns

- **Home**: calm empty space, short headline, nickname input, one primary action (Quick Play) and one secondary (Create Room). No hero illustration, no feature cards.
- **Lobby**: centered column. Left: player list. Right: room settings (host editable, others read-only). Share link and code at the top.
- **Game screen (desktop)**: top bar with round, timer, and the word blanks. Three columns: players and scores (left, fixed width), canvas sheet (center, fixed 4:3 logical size scaled to fit), chat and guesses (right, fixed width). Drawing tools sit below the canvas, visible only to the drawer.
- **Game screen (mobile)**: top bar, canvas full width, tools under it for the drawer, chat as a bottom sheet, players as a horizontal strip.
- **Dialogs**: centered, `--bg-raised`, subtle backdrop dim (no blur).
- **Turn end / results**: a calm overlay on the canvas area with the word and score deltas.

## Copy

- Short, specific, calm. Sentence case. No exclamation marks, no emoji as labels, no all-caps shouting.
- Say what happens: "Waiting for 2 more players" not "Get ready!!!".

## Motion

- Restrained. 150 to 200 ms ease-out for panels and dialogs. Letter reveal in the blanks fades in.
- Respect `prefers-reduced-motion`: the global rule in `globals.css` collapses animation and transition durations to 0.01 ms, limits animations to one iteration, and disables smooth scrolling.
- No bouncing, no confetti.

## Icons

Lucide React. Stroke-based only. Sizes: `h-4 w-4` inline, `h-5 w-5` in buttons. Icons that need a label get one.

## Accessibility

- Text contrast at least WCAG AA against its background.
- Every control is keyboard reachable with a visible focus ring (`--ring`).
- The canvas has a text alternative for state (who is drawing, time left) for screen readers.
