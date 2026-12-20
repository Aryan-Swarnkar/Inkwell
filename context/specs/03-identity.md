# Unit 03: Identity

Read `AGENTS.md` before starting.

## Goal

Give every player a server-verified identity: a guest session cookie issued by FastAPI, with optional Clerk login that attaches an account id. Also creates the FastAPI project skeleton. No database yet.

## Design

- Whole site stays public. Guests can use everything; Clerk only adds an account id for later stats and word packs.
- Auth pages follow `ui-context.md` (paper and ink tokens, no hardcoded colors, no gradients). Minimal, centered Clerk form, no hero or feature cards. Override Clerk appearance variables with the app's CSS variables. Keep Clerk's default user menu and profile flows.
- Follow the installed Clerk and Next.js docs for current APIs. Use existing Clerk env vars; do not rename or invent new ones.

## Implementation

### Backend skeleton (`backend/`)

- Python 3.12 project with `pyproject.toml`, `app/` package, `tests/`.
- `app/core/config.py`: `pydantic-settings` reading env: `SESSION_SECRET`, `CLERK_JWKS_URL`, `CLERK_ISSUER`, `ALLOWED_ORIGINS`, `ENV`.
- `app/main.py`: FastAPI app, CORS for `ALLOWED_ORIGINS`, router include, `GET /api/health` returns `{ "data": { "status": "ok" } }`.
- Configure `ruff`, `pyright`, `pytest` (with pytest-asyncio).

### Session cookie

- `app/core/session.py`: create and verify HS256 JWT signed with `SESSION_SECRET`.
- Claims: `sid` (new uuid4 per guest), `nickname`, `account_id` (Clerk `sub` or null), `exp` (7 days).
- Cookie `inkwell_session`: httpOnly, `SameSite=Lax`, `Secure` when `ENV=production`, path `/`.

### Identity dependency

- `app/core/auth.py`: `get_identity` dependency returns `Identity(sid, nickname, account_id | None)`.
- Reads and verifies the session cookie; invalid or missing returns 401 with the standard error shape.
- Clerk: `verify_clerk_token(token)` validates a Bearer token using the JWKS (cached), issuer, and expiry. Used only when issuing a session.
- Expose a helper the WebSocket endpoint (unit 05) can reuse to identify a connection from its cookie.

### Session routes (`app/api/session.py`)

- `POST /api/session` body `{ nickname }`: validate nickname with the same rules as the frontend (2 to 16 chars; letters, numbers, space, `_`, `-`; trimmed). If a valid Clerk Bearer token is present, set `account_id`. Reuse the existing `sid` if a valid cookie exists. Set the cookie. Return `{ data: { nickname, signedIn } }`.
- `GET /api/session`: returns current identity or 401.
- `DELETE /api/session`: clears the cookie.
- Invalid nickname returns 422 with error code `invalid_nickname`.

### Frontend

- Install Clerk and wrap the root layout with `ClerkProvider`, themed with CSS variables.
- Sign-in and sign-up pages (`app/sign-in/[[...sign-in]]`, `app/sign-up/[[...sign-up]]`) using Clerk components.
- Add `proxy.ts` at the project root (check the installed Next.js version for the correct filename and API). Every route is public.
- Navbar: replace the disabled Sign in button with a Sign in link when signed out and Clerk `UserButton` when signed in.
- `next.config`: rewrite `/api/:path*` to the FastAPI dev server so cookies stay same origin.
- `lib/session.ts`: `ensureSession(nickname)` calls `POST /api/session` (sending the Clerk token if signed in). Quick Play and Create room call it, show the saved nickname, then do nothing else yet.

## Out of scope

- Database, user rows, stats.
- WebSockets, rooms, rate limiting.
- Protected routes (none exist yet).
- Account-to-guest merging.

## Dependencies

- Backend: `fastapi`, `uvicorn[standard]`, `pydantic-settings`, `pyjwt[crypto]`; dev: `pytest`, `pytest-asyncio`, `httpx`, `ruff`, `pyright`
- Frontend: `@clerk/nextjs` (and Clerk UI themes package only if the installed version requires it)

## Verify when done

- [ ] `GET /api/health` returns ok.
- [ ] `POST /api/session` with a valid nickname sets an httpOnly cookie; `GET /api/session` returns the nickname.
- [ ] Invalid nickname returns 422 `invalid_nickname`; no cookie set.
- [ ] A tampered or expired cookie returns 401.
- [ ] Signed in via Clerk, the issued session carries `account_id`; signed out, it is null.
- [ ] Invalid Clerk token is ignored or rejected, never trusted.
- [ ] Reloading the page keeps the same `sid`.
- [ ] Sign-in and sign-up pages render with app tokens, no hardcoded colors.
- [ ] Whole site stays reachable without logging in.
- [ ] Backend: `ruff check`, `pyright`, `pytest` pass. Frontend: `npm run lint` and `npm run build` pass.
- [ ] `context/progress-tracker.md` and `context/architecture.md` (if anything changed) updated.