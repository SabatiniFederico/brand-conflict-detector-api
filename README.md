# Brand Conflict Detector API

REST API for trademark conflict detection against the Argentine INPI registry. Built to be consumed by a private admin frontend — not public-facing.

**Three core features exposed:**
- **Conflict Detector** — search for denominative (text) or figurative (image) conflicts against 800k registered brands
- **Brand Monitors** — weekly automated watch over brand + class combinations, alerts when new conflicting filings appear
- **Brand Search** — fast indexed search over the INPI brand database (better UX than the official portal)

**Stack:** FastAPI · PostgreSQL · SQLAlchemy 2.0 (async) · Alembic · uv

---

## Prerequisites

| Tool | Version | Install |
|------|---------|---------|
| Python | ≥ 3.11 | [python.org](https://www.python.org) or `brew install python@3.11` |
| uv | latest | `brew install uv` or [docs.astral.sh/uv](https://docs.astral.sh/uv) |
| PostgreSQL | 16 | see below |

---

## Local Setup

### 1. Clone and install dependencies

```bash
git clone <repo-url> brand-conflict-detector-api
cd brand-conflict-detector-api
uv sync
```

### 2. Set up PostgreSQL

**Option A — Homebrew (recommended for local dev)**

```bash
brew install postgresql@16
brew services start postgresql@16

# Add psql to PATH (add to ~/.zshrc to make it permanent)
export PATH="/opt/homebrew/opt/postgresql@16/bin:$PATH"

# Create the database
createdb brand_conflict
```

**Option B — Docker (recommended for production parity)**

Requires [OrbStack](https://orbstack.dev) or Docker Desktop.

```bash
docker compose -f docker/docker-compose.yml up -d
```

The compose file uses the `pgvector/pgvector:pg16` image which includes the pgvector extension (needed when figurative search is implemented).

### 3. Configure environment

```bash
cp .env.example .env.local
```

Edit `.env.local` with your local values. Minimum required:

```bash
ENV=local
DATABASE_URL=postgresql+asyncpg://postgres@localhost/brand_conflict
BRAND_DATA_DIR=../brand-conflict-detector/data/denominative
IDF_DATA_DIR=../brand-conflict-detector/data/idf
IMAGE_LOCAL_DIR=../brand-conflict-detector/data/figurative
JWT_SECRET_KEY=any-local-secret
```

> If you created the DB with a password, use `postgresql+asyncpg://user:password@localhost/brand_conflict`.
> On a default Homebrew install there is no password — `postgres@localhost` is enough.

### 4. Run migrations

```bash
uv run alembic upgrade head
```

This creates all tables: `users`, `marcas`, `monitores`, `alertas`, `inpi_sync_runs`.

### 5. Seed brand data

Reads the 45 CSV files from the research project and bulk-inserts into `marcas`. One-time operation (~800k rows, takes a few minutes).

```bash
# All 45 classes
uv run python scripts/seed_brands.py

# Single class (faster, for testing)
uv run python scripts/seed_brands.py --class 25

# Adjust batch size if needed (default: 5000)
uv run python scripts/seed_brands.py --batch-size 2000
```

The script is idempotent — safe to run multiple times.

### 6. Start the API

```bash
uv run uvicorn app.main:app --reload --port 8000
```

Docs available at [http://localhost:8000/docs](http://localhost:8000/docs) (disabled in production).

---

## Project Structure

```
app/
  main.py            # FastAPI app factory, middleware, error handlers
  config.py          # pydantic-settings — all config from env vars
  database.py        # async SQLAlchemy engine + session factory
  models/            # ORM models (User, Marca, Monitor, Alerta, InpiSyncRun)
  repositories/      # Data access layer — all DB queries live here
  services/          # Business logic
  api/v1/            # Route handlers (thin controllers)
  algorithms/        # Production conflict detection algorithms
  core/              # Search orchestration, exceptions
  workers/           # APScheduler jobs (weekly INPI sync)
migrations/          # Alembic migration versions
specs/               # SDD specs (speckit)
scripts/
  seed_brands.py     # Load CSV data into marcas table
docker/
  docker-compose.yml # Local Postgres with pgvector
  Dockerfile         # Production image
```

---

## Database Schema

```
users          — UUID PK, email, google_id, plan, is_admin
marcas         — BIGINT acta PK (INPI acta number), denominacion, clase, titulares,
                 estado, tipo, fecha_ingreso, fecha_vencimiento, numero_resolucion
monitores      — UUID PK, user_id FK, nombre, clase, tipo, valor, grupo, activo
alertas        — UUID PK, monitor_id FK, acta_conflicto FK→marcas, score, riesgo, visto
inpi_sync_runs — UUID PK, audit log for weekly INPI sync job
```

`marcas.denominacion` has a GIN full-text index for fast name search.
Monitors use soft-delete (`activo = false`) — records are never hard-deleted.

---

## Environment Variables

See [`.env.example`](.env.example) for the full list.

| Variable | Required | Description |
|----------|----------|-------------|
| `DATABASE_URL` | yes | `postgresql+asyncpg://user@host/db` |
| `ENV` | yes | `local` or `production` |
| `JWT_SECRET_KEY` | yes | Any string locally, strong secret in prod |
| `GOOGLE_CLIENT_ID` | for auth | Google OAuth app client ID |
| `GOOGLE_CLIENT_SECRET` | for auth | Google OAuth app client secret |
| `BRAND_DATA_DIR` | for seeding | Path to `class_NN.csv` files |
| `IMAGE_LOCAL_DIR` | local images | Path to `class_NN/` image folders |
| `ALLOWED_EMAILS` | optional | Comma-separated whitelist for early access |
| `INPI_SYNC_ENABLED` | optional | `true` to enable weekly cron job |

---

## Testing

```bash
# Unit tests — no DB required
uv run pytest tests/unit/

# Integration tests — requires a running test database
TEST_DATABASE_URL=postgresql+asyncpg://postgres@localhost/brand_conflict_test \
  uv run pytest tests/integration/
```

---

## Development Workflow (SDD)

This project uses [speckit](https://github.com/github/spec-kit) for Spec-Driven Development.

Every feature follows this sequence:
```
/speckit-specify → /speckit-plan → /speckit-tasks → /speckit-implement
```

Specs live in `specs/NNN-feature-name/`. Each spec maps to a git branch of the same name.

See [`specs/constitution.md`](.specify/memory/constitution.md) for governing principles.

---

## Data Source

Brand data comes from a separate research project (`../brand-conflict-detector`) that scraped the INPI portal. That project is **not** a runtime dependency — only its data files are used for local seeding.

- ~800k brand records across 45 INPI Niza classes
- ~20GB brand images (figurative/mixed marks)
- Active statuses only: `C` (Concedida) and `T` (En Trámite)
