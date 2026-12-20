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
| Accent (vermilion) | `--accent-primary` | `#D4432A` |
| Accent hover | `--accent-hover` | `#B93720` |
| Accent text on accent | `--accent-contrast` | `#FFF8F2` |
| Success (correct guess) | `--state-success` | `#3F7D4E` |
| Error | `--state-error` | `#B3261E` |
| Warning (timer low) | `--state-warning` | `#A8620F` |
| Focus ring | `--ring` | `#D4432A` |

Drawing palette (content colors, used only inside the canvas color picker, defined as `--ink-1` to `--ink-12`): black, graphite, white, red, orange, yellow, green, teal, blue, purple, pink, brown. These are the only saturated colors in the UI.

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
- Respect `prefers-reduced-motion`.
- No bouncing, no confetti.

## Icons

Lucide React. Stroke-based only. Sizes: `h-4 w-4` inline, `h-5 w-5` in buttons. Icons that need a label get one.

## Accessibility

- Text contrast at least WCAG AA against its background.
- Every control is keyboard reachable with a visible focus ring (`--ring`).
- The canvas has a text alternative for state (who is drawing, time left) for screen readers.
