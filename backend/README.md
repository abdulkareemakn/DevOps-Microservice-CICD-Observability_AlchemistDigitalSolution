# Library Loan API

FastAPI + async SQLAlchemy REST API for a small library: catalogue books,
register members, and lend books with due dates and returns.

## Run locally

```bash
uv sync
cp .env.example .env      
uv run fastapi dev main.py
```

Interactive docs: <http://localhost:8000/docs>

## Environment variables

Defined in `app/config.py` and read from `backend/.env`:

| Variable | Default | Purpose |
| -------- | ------- | ------- |
| `APP_NAME` | `Library Loan Management` | API title |
| `APP_DESCRIPTION` | REST API description | API description |
| `APP_VERSION` | `0.1.0` | API version |
| `DEBUG` | `false` | SQL echo and debug mode |
| `DATABASE_URL` | `sqlite+aiosqlite:///./app.db` | SQLAlchemy URL; use `postgresql+psycopg://...` for Postgres |
| `CORS_ORIGINS` | `[]` | JSON list of allowed origins |

## Endpoints

| Method | Path | Description |
| ------ | ---- | ----------- |
| GET | `/api/health` | Status, uptime, memory, database and Redis checks (503 if the database is down) |
| GET | `/api/health/live` | Liveness, used by the container HEALTHCHECK |
| GET | `/api/summary` | Counts of books, members, active and overdue loans |
| GET | `/api/books` | List books (`limit`, `offset`) |
| POST | `/api/books` | Add a book |
| GET | `/api/books/{id}` | Get a book |
| PATCH | `/api/books/{id}` | Update a book |
| DELETE | `/api/books/{id}` | Remove a book (and its loan history) |
| GET | `/api/members` | List members (`limit`, `offset`) |
| POST | `/api/members` | Register a member |
| GET | `/api/members/{id}` | Get a member |
| PATCH | `/api/members/{id}` | Update a member |
| DELETE | `/api/members/{id}` | Remove a member (and their loan history) |
| GET | `/api/loans` | List loans; `?status=active\|overdue\|returned` |
| POST | `/api/loans` | Borrow a book (`book_id`, `member_id`, optional `days`) |
| GET | `/api/loans/{id}` | Get a loan |
| POST | `/api/loans/{id}/return` | Return a book |
