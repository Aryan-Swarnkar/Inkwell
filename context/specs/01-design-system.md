# Unit 01: Design System

Read `AGENTS.md` before starting.

## Goal

Create the Next.js frontend and its design foundation: clean starter, shadcn/ui with the base component set, Lucide icons, the `cn()` helper, and the sketchbook theme from `ui-context.md` wired into real CSS variables. A temporary `/design` page shows every token and component so the theme can be checked by eye.

## Design

Follow `ui-context.md` and the unslop approach (credit: Damir Sokolovsky, CC BY 4.0, github.com/heydamir/unslop).

- Direction: a sketchbook on a table. Warm paper, graphite ink, one vermilion accent. Quiet chrome; color and craft live in the drawings.
- Light only. No dark mode, no gradients, no glows, no emoji labels, no uneven spacing (4 px grid).
- Fonts in `ui-context.md` are provisional. Use them first, look at `/design`, and flag anything that feels generic before closing the unit. Do not swap fonts without approval.
- 3D designs: the user will provide them later. Do not install any 3D library in this unit. Create the empty folders `frontend/public/3d/` and `context/design-refs/` (with a `.gitkeep`) so assets have a home.

## Implementation

### Project setup

- Create `frontend/` with `create-next-app`: TypeScript, ESLint, Tailwind, App Router, no `src/` folder, import alias `@/*`.
- Remove starter boilerplate (default page content, logos, demo CSS). Keep required config.
- Set the package name to `inkwell`.
- Confirm strict mode in `tsconfig.json`.

### shadcn/ui

- Initialize shadcn/ui.
- Add exactly these components: Button, Card, Dialog, Input, Tabs, Textarea, ScrollArea.
- Do not modify generated `components/ui/*` files after installation.
- Other components (Slider, Switch, Avatar, Popover, etc.) are added later by the unit that first needs them.

### Icons and helper

- Install `lucide-react`.
- Create `lib/utils.ts` with a reusable `cn()` helper that merges Tailwind classes (`clsx` + `tailwind-merge`).

### Theme tokens

- In `app/globals.css`, define every token from the Colors table in `ui-context.md` as a CSS custom property on `:root`, plus `--ink-1` to `--ink-12` for the drawing palette.
- Map shadcn's variables (`--background`, `--foreground`, `--card`, `--primary`, `--border`, `--ring`, `--radius`, etc.) to these tokens.
- Remove any dark-mode variables and the `dark` variant so nothing falls back to dark or default light styling.
- Set radius to match the scale: 6 / 10 / 14 px.
- Define the single warm shadow style from `ui-context.md` as a variable.

### Fonts

- Load Bricolage Grotesque, Instrument Sans and Geist Mono with `next/font` and expose them as `--font-display`, `--font-sans`, `--font-mono`.
- Body uses `--font-sans`. Enable tabular numbers via a utility class for scores and timers.

### Design preview page

- Create `app/design/page.tsx` (temporary, will be removed or hidden before deploy).
- Show: color swatches with token names, type scale, radius scale, shadow, and one instance of each installed component (Button variants, Card, Dialog trigger, Input, Tabs, Textarea, ScrollArea), plus a few Lucide icons at both sizes.
- Layout is plain and calm: no hero, no gradients, no decoration.

## Out of scope

- Authentication, backend, database.
- Any real page (home, lobby, game).
- 3D libraries or assets.
- Components beyond the seven listed.

## Dependencies

- `lucide-react` (icons)
- `clsx`, `tailwind-merge` (for `cn()`; normally added by shadcn init)
- shadcn/ui and its Radix dependencies, installed through the CLI

## Verify when done

- [ ] `frontend/` runs with `npm run dev` and the starter boilerplate is gone.
- [ ] All seven components import without errors.
- [ ] `cn()` merges conflicting Tailwind classes correctly.
- [ ] No default light or dark shadcn styling appears; everything uses the paper and ink tokens.
- [ ] No hardcoded hex values in components or pages (tokens only, hex only inside `globals.css`).
- [ ] `/design` shows all tokens and components and matches `ui-context.md`.
- [ ] `components/ui/*` files are untouched after generation.
- [ ] No gradients, glows or emoji anywhere in the UI.
- [ ] `npm run lint` and `npm run build` pass, with no TypeScript errors.
- [ ] `context/progress-tracker.md` updated.