# Unit 02: App Shell

Read `AGENTS.md` before starting.

## Goal

Build the static frontend shell: navbar, home page with nickname form, a placeholder room route, and the reusable dialog pattern. No networking, no auth, no real data.

## Design

Follow `ui-context.md` and the unslop rules. Home is calm empty space, one short specific headline, one primary and one secondary action. No hero illustration, no feature cards, no gradients, no emoji. Use only tokens, never hex. Leave a clear spot on the home page for the future 3D/visual moment (do not add any 3D now).

## Implementation

### Navbar

- Create `components/shell/navbar.tsx`.
- Fixed height, wordmark "Inkwell" on the left (`--font-display`), bottom border `--border-default`.
- Right: a "Sign in" Button, disabled, no click behavior (wired in unit 03).

### Home page (`app/page.tsx`)

- Server component for the page; the form is a small client component `components/shell/nickname-form.tsx`.
- Short headline, one line of supporting text.
- Nickname Input with label and a "Random name" button that fills a name from a small local list in `lib/nicknames.ts`.
- Primary button "Quick Play", secondary button "Create room". Both disabled until the nickname is valid; both do nothing yet.
- Inline validation message under the input.

### Nickname validation

- `lib/validation.ts`: `validateNickname(name)` returns `{ ok: true } | { ok: false, message }`.
- Rules: trimmed, 2 to 16 characters, letters, numbers, space, `_`, `-` only.
- Backend will re-validate in unit 03. Keep the rule constants exported so they stay in sync.

### Room placeholder

- `app/room/[code]/page.tsx`: shows the room code in `--font-mono` and the text "Lobby coming soon". Nothing else.

### Dialog pattern

- Create `components/shell/app-dialog.tsx` wrapping shadcn `Dialog`.
- Props: `open`, `onOpenChange`, `title`, `description`, `children`, `footer` (actions).
- Uses `--bg-raised`, `rounded-xl`, the shared shadow, 150 to 200 ms ease-out.
- Do not build any real dialogs yet. Add it to the `/design` page with a demo trigger.

### Layout

- `app/layout.tsx` renders Navbar above `children`; page background `--bg-base`.
- Responsive: works from 360 px width up; form stacks on mobile.

## Out of scope

- Clerk, API calls, WebSockets, room creation, matchmaking.
- Any 3D assets or libraries.
- New shadcn components (use only the 7 from unit 01).

## Dependencies

None.

## Verify when done

- [ ] Home renders with navbar, headline, nickname form, two buttons.
- [ ] Buttons stay disabled until the nickname passes validation; messages are clear.
- [ ] "Random name" fills a valid name.
- [ ] `/room/abc123` shows the placeholder with the code in mono.
- [ ] Dialog pattern works on `/design` (opens, closes, Esc, focus returns).
- [ ] No hardcoded hex, no gradients, no emoji.
- [ ] Looks right at 360 px and 1280 px; keyboard focus visible.
- [ ] `npm run lint` and `npm run build` pass.
- [ ] `context/progress-tracker.md` updated.