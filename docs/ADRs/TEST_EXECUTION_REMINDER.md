# Test Execution Reminder (PostgreSQL 16 Integration Tests)

Integration tests in `backend/tests/integration/` run against **real PostgreSQL 16** (never mocked).

## Recommended Command (Docker Compose)

Run `pytest` inside the `backend` container, pointing `TEST_DATABASE_URL` at the `postgres` service hostname:

```bash
docker compose exec -e TEST_DATABASE_URL=postgresql+asyncpg://postgres:postgres@postgres:5432/str_ops_bridge backend pytest
```

## Why `TEST_DATABASE_URL` Is Needed

- Inside the `backend` container, `localhost` refers to the `backend` container itself, not the `postgres` container.
- On the host machine, `localhost:5432` may be occupied by a local system PostgreSQL instance with different credentials.
- Passing `TEST_DATABASE_URL=postgresql+asyncpg://postgres:postgres@postgres:5432/str_ops_bridge` connects directly to the Docker `postgres` service.

## Linting & Type-Checking

```bash
cd backend
.venv/bin/ruff check .
.venv/bin/mypy app
```
