# Unit 04: Database Foundation

Read `AGENTS.md` before starting.

## Goal

Add PostgreSQL to the backend: Docker Compose for local dev, async SQLAlchemy, Alembic migrations, a `users` table, and a database session dependency. No stats, bans or packs tables yet.

## Design

Follow `architecture.md` and `code-standards.md`. Conventions: UUID primary keys, `timestamptz` in UTC, snake_case names, `created_at` and `updated_at` on every table, no soft delete. The database stores only durable data, never strokes or chat.

## Implementation

### Local database

- Create `deploy/docker-compose.dev.yml` with a `postgres` service (current stable major version, named volume, healthcheck, port 5432 on localhost only).
- Add `DATABASE_URL` to `app/core/config.py` (async driver, e.g. `postgresql+asyncpg://`) and to `.env.example`. Do not commit real credentials.

### SQLAlchemy

- `app/models/base.py`: declarative `Base` plus a mixin with `id` (UUID, server default), `created_at`, `updated_at` (auto-updated).
- `app/core/db.py`: async engine, async session factory, `get_db` dependency that yields a session and closes it.
- Engine settings come from config (pool size, echo off by default).

### Users model

- `app/models/user.py`: `User` with `clerk_id` (string, unique, indexed, not null), `display_name` (string, nullable). Table name `users`.
- `app/services/users.py`: `get_or_create_user(session, clerk_id, display_name)`. Idempotent and safe under concurrent calls (use an upsert or catch the unique violation).
- Do not call it from any route yet. It will be used at stats time (unit 22).

### Alembic

- Initialize Alembic in `backend/migrations/` with async support.
- `env.py` reads `DATABASE_URL` from config and imports all models for autogenerate.
- Create the first migration for `users`. Review it by hand before applying.

### Health check

- Extend `GET /api/health` to include `{ "db": "ok" }` after running `SELECT 1`; if the database is down return status 503 with the standard error shape.

### Tests

- Test database from a separate `TEST_DATABASE_URL`.
- pytest fixtures: create schema via migrations or metadata, a session per test with rollback.
- Tests: `get_or_create_user` creates once and is idempotent; unique `clerk_id` enforced; `updated_at` changes on update; health reports db ok.

## Out of scope

- Stats, games, bans, reports, word packs tables.
- Calling the database from the WebSocket layer.
- Redis.
- Any frontend change.

## Dependencies

- Backend: `sqlalchemy[asyncio]`, `asyncpg`, `alembic`

## Verify when done

- [ ] `docker compose -f deploy/docker-compose.dev.yml up -d` starts Postgres healthy.
- [ ] `alembic upgrade head` creates the `users` table; `alembic downgrade base` removes it.
- [ ] A fresh `alembic revision --autogenerate` produces no diff.
- [ ] `GET /api/health` shows db ok; returns 503 with the error shape when Postgres is stopped.
- [ ] `get_or_create_user` is idempotent, including two concurrent calls.
- [ ] No credentials committed; `.env.example` updated.
- [ ] `ruff check`, `pyright`, and `pytest` pass.
- [ ] `context/progress-tracker.md` and `context/architecture.md` updated if anything changed.