# AI Workflow Rules

## Approach

Build this project incrementally using a spec-driven workflow. The context files define what to build, how to build it, and the current state of progress. Each feature unit has its own spec in `context/specs/`. Always implement against these files. Do not infer or invent behavior from scratch.

Plan first, then implement. Before changing code: read the context files and the spec, inspect the existing code, list the files you will touch, and state a short plan.

## Scoping Rules

- Work on one feature unit at a time.
- Prefer small, verifiable increments over large speculative changes.
- Do not combine unrelated system boundaries in a single implementation step.
- Do not refactor unrelated code or "improve" things outside the spec.
- Install a dependency only in the unit where it first unlocks real behavior.
- Do not build ahead. If a later feature will need something, leave it for that unit.

## When to Split Work

Split an implementation step if it combines:

- Frontend UI changes and backend logic changes
- Game rules (`app/game/`) and transport (`app/ws/`) changes
- Database schema changes and unrelated feature work
- Behavior not clearly defined in the context files

If a change cannot be verified end to end quickly, the scope is too broad. Split it.

## Handling Missing Requirements

- Do not invent product behavior not defined in the context files.
- If a requirement is ambiguous, resolve it in the relevant context file before implementing.
- If a requirement is missing, add it as an open question in `progress-tracker.md` before continuing, and ask.

## Debugging

- For a bug, analyze the root cause first and do not edit files until the cause and smallest safe fix are explained.
- Fix only the approved issue. Do not change other behavior.
- For visual bugs, use a screenshot and name the exact component and file.

## Protected Files

Do not modify the following unless explicitly instructed:

- `frontend/components/ui/*` (generated shadcn components)
- Applied Alembic migrations in `backend/migrations/versions/`
- Lockfiles, except by running the package manager
- Third-party library internals

## Keeping Docs in Sync

Update the relevant context file whenever implementation changes:

- System architecture or boundaries
- Storage model decisions
- WebSocket protocol (message types)
- Code conventions or standards
- Feature scope

## Before Moving to the Next Unit

1. The current unit works end to end within its defined scope.
2. No invariant defined in `architecture.md` was violated.
3. Every item in the spec's "Verify when done" list passes.
4. Backend: `ruff check`, `pyright`, and `pytest` pass. Frontend: `npm run lint` and `npm run build` pass (when the unit touches that side).
5. `progress-tracker.md` reflects the completed work and the next unit.
6. The agent summarizes: what changed, files changed, checks run, anything left.

## Session Start

At the start of every new chat, read `AGENTS.md`, follow it, then read the spec you are given. Never rely on memory of earlier chats.
