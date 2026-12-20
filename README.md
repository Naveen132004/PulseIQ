# PulseIQ

An AI-enabled personal healthcare and wellness system. Final-year B.Tech project.

PulseIQ is for health awareness. It does not diagnose, prescribe or contact emergency services.

**Working now:** patient accounts, login sessions, health profile, and private medical records.
**Not built yet:** password reset, email verification, doctors, hospitals, watch data, alerts, SOS
and the assistant. See the [architecture plan](docs/README.md) and
[six-week roadmap](docs/architecture/11-roadmap-risks.md).

## Run it

You need Docker Desktop (running), Python 3.10+ and Node 22.

```powershell
python scripts/dev.py up
```

The first run creates `.env` with random secrets and downloads images. Keep a private copy of
`FIELD_ENCRYPTION_SECRET`: without it, stored reports and notes can never be read again.

Then start the website:

```powershell
npm ci --prefix apps/web
npm run dev --prefix apps/web
```

| Address | What |
|---|---|
| http://localhost:5173 | Website; `/status` shows whether each service works |
| http://localhost:8000/docs | API documentation |
| localhost:5434 | PostgreSQL; user and password are in `.env` |

Stop with `python scripts/dev.py down`. Data is kept.

## Test it

| Part | Command |
|---|---|
| Backend tests (stack must be running) | `python scripts/dev.py test` |
| Backend style, types, architecture rules | `python scripts/dev.py lint` |
| Web | `npm test --prefix apps/web`, `npm run lint --prefix apps/web` |
| Mobile | `npm test --prefix apps/mobile`, `npm run typecheck --prefix apps/mobile` |

Tests use their own database and storage area, so they never change your data.

## How accounts and records are protected

- Login gives a 15-minute access token, kept only in memory, and a single-use refresh token in a
  cookie that scripts can't read. Reusing an old refresh token ends the session.
- Every endpoint is read from the API document and tested for login and role, so a new one can't be
  missed. The patient always comes from the session, never from the request.
- Reports are checked by content, encrypted before storage, and served only through the API.
- Logins and report access are written to a log that the database refuses to change or delete.

## Common tasks

- **Change the database:** edit `backend/app/models`, then run
  `docker compose exec api alembic revision --autogenerate -m "describe it"`, read the
  generated file, and run `python scripts/dev.py up`.
- **After an API change:** `npm run api:types --prefix apps/web`.
- **After a Python dependency change:** run `uv lock` in `backend`, then `python scripts/dev.py up`.
- **Check a watch:** [docs/testing/watch-check.md](docs/testing/watch-check.md).

## Layout

| Folder | Contents |
|---|---|
| `apps/web` | React website |
| `apps/mobile` | React Native app; currently the watch data check |
| `backend` | FastAPI, Celery workers, migrations, tests |
| `docs` | Architecture, API, database, research |
| `scripts` | Developer commands |

## Rules

- Never commit `.env`, real health data or medical documents.
- Data made up for testing is always labelled as sample data.
- `backend/pyproject.toml` enforces that SOS code cannot import AI or anomaly code.
