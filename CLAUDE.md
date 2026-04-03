# Brand Conflict Detector API — CLAUDE.md

## Project Overview

Production REST API for trademark conflict detection in the Argentine INPI system. Targets trademark attorneys and law firms. The API is the sole backend consumed by a private admin frontend — no public access.

This repo is **independent and self-contained**. It is a production service, not a research environment.

## Research Reference Project

A sibling research project exists at `../brand-conflict-detector` (reference only — not a dependency, not imported).

What to know about it:

1. **Algorithm reference** — Contains notebooks with experimental implementations of denominative and figurative conflict detection. When research yields improvements, those algorithms are re-implemented cleanly here. The research project is volatile; this API only contains validated, production-ready implementations.

2. **Historical data already scraped** — ~800k trademark denominations across 45 INPI classes + ~20GB brand images. This data does not need to be re-scraped. Available at:
   - `../brand-conflict-detector/data/denominative/` — CSVs per class (`class_01.csv` … `class_45.csv`)
   - `../brand-conflict-detector/data/figurative/` — Images by class (`class_NN/{acta}.jpg`)
   - `../brand-conflict-detector/data/idf/` — IDF weight JSON files per class

3. **Scraper reference** — The research project's scraping scripts are the reference for the weekly INPI sync job that lives here. Port cleanly; do not copy research-quality code as-is.

During **local development**, `scripts/seed_brands.py` reads from `../brand-conflict-detector/data/` to populate the local database.

## Product Context

The frontend exposes three core features to authenticated users:

### 1. Conflict Detector (manual)
User inputs a candidate brand name (text) or uploads a logo image, selects an INPI class, and receives a list of potentially conflicting registered marks with risk scores. Entry point for law firms to quickly covalidate a brand before filing.

### 2. Brand Monitors (core business value)
Law firms manage hundreds of marks on behalf of clients. A monitor watches a specific mark + class combination and runs weekly against all newly registered INPI applications. Since Argentine trademark law gives a 3–6 month window between "en trámite" and full registration, monitors catch conflicts early and alert attorneys to file oppositions in time.

Monitors may support grouping / sub-grouping for large firms managing many client portfolios (to be designed in spec).

The weekly job runs **every Monday**, fetches new INPI entries, and evaluates them against all active monitors.

### 3. Brand Search (INPI lookup)
Fast, indexed full-text search over the 800k brand database. The official INPI portal is slow and limited. Providing a faster, more practical search tool creates value independently of conflict detection.

## Access Model

- No public registration. Access is **whitelist-controlled** — we decide who enters.
- Auth via **Google OAuth (Gmail)** — no email/password at MVP.
- On first login, `POST /auth/sync-user` upserts the user record.
- The admin frontend is the only consumer. All endpoints require an authenticated session.
- Auth mechanism (httpOnly cookie vs Bearer token) is TBD — design it so it can be switched without changing route logic.

## Architecture

### Technology Stack

| Layer | Technology | Rationale |
|-------|-----------|-----------|
| Framework | FastAPI | Async-first, OpenAPI auto-docs, Python for algo reuse |
| Database | PostgreSQL + pgvector | Brand data + vector search unified; no external store |
| Auth | Google OAuth 2.0 (Authlib or python-social-auth) + JWT | No passwords, whitelist-friendly |
| Background jobs | APScheduler | Weekly INPI sync; no Redis overhead at MVP |
| Image storage | Local filesystem (dev) / Cloudflare R2 (prod) | R2 free egress; 20GB ≈ $0.30/mo |
| Billing | Stripe | Subscriptions + usage metering (future) |
| Migrations | Alembic | Versioned SQL schema |
| Package manager | uv | Fast, modern |

### Database Schema (high-level)

```
users               — id, google_id, email, name, picture_url, is_active, is_admin,
                      plan_tier, created_at
subscriptions       — user_id FK, stripe_customer_id, stripe_subscription_id,
                      status, trial_ends_at
brands              — acta (PK), denominacion, tipo_marca, clase, estado, titulares,
                      fecha_ingreso, fecha_vencimiento, numero_resolucion, updated_at
brand_embeddings    — brand_acta FK, embedding vector(1280), model_id   [pgvector]
idf_weights         — clase, token_fonetico, weight                     [per-class IDF]
monitors            — id, user_id FK, nombre, candidate, clase, query_type,
                      is_active, grupo, created_at, last_checked_at
monitor_alerts      — id, monitor_id FK, acta_found, score, riesgo,
                      created_at, visto, notified_at
search_history      — id, user_id FK, query_type, candidate, clase,
                      result_count, created_at
inpi_sync_runs      — id, started_at, finished_at, new_brands_found,
                      status, error_message
```

### API Endpoints

```
# Auth
POST  /auth/sync-user          # upsert user on first Google login
GET   /auth/me                 # authenticated user info + plan

# Brand search (INPI lookup)
GET   /marcas                  # ?q=adidas&clase=25&page=1&limit=20
GET   /marcas/{acta}           # full brand detail
GET   /marcas/{acta}/imagen    # returns R2 / local image URL

# Conflict detection (manual)
POST  /conflictos/denominativo  # body: { nombre, clase }
                                # returns: [{ acta, denominacion, score, riesgo }]
POST  /conflictos/figurativo    # multipart: imagen + clase
                                # returns: [{ acta, score, riesgo, imagen_url }]

# Monitors
GET    /monitores               # paginated list for current user
POST   /monitores               # create monitor
GET    /monitores/{id}          # detail + recent alerts
PUT    /monitores/{id}          # update nombre only
DELETE /monitores/{id}          # soft delete (is_active=false)

# Alerts & reports
GET   /monitores/{id}/alertas   # paginated alert history for a monitor
GET   /alertas                  # ?visto=false — all unread alerts for user
PUT   /alertas/{id}/visto       # mark alert as read
GET   /reportes/semanal         # ?semana=2024-W12

# Admin (is_admin=true users only)
GET   /admin/users              # user list
GET   /admin/stats              # aggregate metrics
POST  /admin/cron/ejecutar      # manually trigger weekly sync
```

### Folder Structure

```
brand-conflict-detector-api/
├── app/
│   ├── main.py               # FastAPI app factory, lifespan, middleware, error handlers
│   ├── config.py             # pydantic-settings, env-driven config
│   ├── dependencies.py       # Shared DI: db session, current_user, require_admin
│   ├── api/
│   │   └── v1/               # Route handlers — thin controllers only
│   │       ├── router.py
│   │       ├── auth.py
│   │       ├── marcas.py
│   │       ├── conflictos.py
│   │       ├── monitores.py
│   │       ├── alertas.py
│   │       └── admin.py
│   ├── algorithms/           # Production algorithm implementations
│   │   ├── denominative/     # JaroWinkler, TokenizedPhonetic, etc.
│   │   └── figurative/       # Embedding extraction, cosine search
│   ├── core/                 # Search orchestration, result merging, risk scoring
│   │   ├── denominative_search.py
│   │   ├── figurative_search.py
│   │   └── exceptions.py     # Custom exception hierarchy
│   ├── models/               # SQLAlchemy ORM models
│   ├── schemas/              # Pydantic request/response schemas
│   ├── repositories/         # All DB access (no SQL in routes or services)
│   ├── services/             # Business logic: auth, monitors, alerts, billing
│   └── workers/
│       └── inpi_sync.py      # Monday weekly job: scrape new brands + run monitors
├── migrations/               # Alembic
├── specs/                    # SDD specs (speckit)
│   └── constitution.md
├── scripts/
│   ├── seed_brands.py        # Local: loads CSVs from sibling project into Postgres
│   └── build_embeddings.py   # Generates pgvector embeddings for figurative brands
├── tests/
│   ├── unit/
│   └── integration/
├── docker/
│   ├── Dockerfile
│   ├── docker-compose.yml        # Local dev: postgres with pgvector
│   └── docker-compose.prod.yml   # Production reference
├── .env.example
├── pyproject.toml
├── alembic.ini
└── CLAUDE.md
```

## Two Environments

### Local Development

- PostgreSQL 16 via Homebrew (`brew services start postgresql@16`) or Docker Compose (`docker/docker-compose.yml`)
- Images served from local filesystem — path configured via `IMAGE_LOCAL_DIR`
- Brand data seeded from sibling project CSVs via `scripts/seed_brands.py`
- Vector search via pgvector (no HNSW files)
- `.env.local` (gitignored) with `ENV=local`

### Production

- Managed PostgreSQL + pgvector (Supabase / Neon / self-hosted)
- Images on Cloudflare R2 (`IMAGE_STORAGE=r2`)
- Brand data loaded via `scripts/seed_brands.py` pointing at a CSV data bundle
- All secrets via environment variables — zero `.env` files deployed
- Deployed via `docker/Dockerfile`

### Key Environment Variables

```bash
ENV                         # local | production
DATABASE_URL                # postgresql+asyncpg://user:pass@host/db
IMAGE_STORAGE               # local | r2
IMAGE_LOCAL_DIR             # abs path to figurative images dir (local only)
R2_BUCKET                   #
R2_ACCOUNT_ID               #
R2_ACCESS_KEY               #
R2_SECRET_KEY               #
GOOGLE_CLIENT_ID            #
GOOGLE_CLIENT_SECRET        #
JWT_SECRET_KEY              #
JWT_ALGORITHM               # HS256
ACCESS_TOKEN_EXPIRE_MINUTES # 30
STRIPE_SECRET_KEY           # (future)
STRIPE_WEBHOOK_SECRET       # (future)
INPI_SYNC_ENABLED           # true | false
ALLOWED_EMAILS              # comma-separated whitelist (early access)
```

## Algorithm Architecture

Algorithms live in `app/algorithms/` — clean, production implementations.

### Denominative

Common `DenominativeAlgorithm` protocol:
- `algorithm_id: str`
- `threshold: float`
- `similarity(candidate: str, existing: str) -> float`
- `explain(...) -> str`

Multiple algorithms run concurrently as parallel strategies. Results are merged and deduplicated by `acta`. The API response includes per-algorithm scores for frontend confidence breakdown.

Current algorithms (to be ported from research):
- **JaroWinkler** — prefix-sensitive edit distance
- **TokenizedPhonetic** — IDF-weighted, Spanish phonetic normalization (best recall per research)

### Figurative

Upload an image → extract embedding (EfficientNet-B0, 1280d) → pgvector cosine search against `brand_embeddings`. No HNSW files in production.

## Risk Score

Search results include a `riesgo` field: `"alto"` | `"moderado"` | `"bajo"`. Thresholds are defined per algorithm in `app/core/risk_scoring.py` and should be tunable without a deploy.

## Key Patterns

### Repository Pattern
All DB access through `app/repositories/`. No ORM queries in routes or services.

### Admin Guard
`/admin/*` routes require `require_admin` dependency (checks `users.is_admin`).

### Auth Guard
All routes except `/auth/*` require `current_user` dependency (validates session/JWT).

### Custom Exceptions
Raise custom exceptions from `app/core/exceptions.py`. Global handlers in `app/main.py` map them to HTTP responses. Never raise `HTTPException` inside services or repositories.

### Soft Deletes
Monitors use `is_active=false` for deletion. Never hard-delete monitor or alert records.

## Spec-Driven Development (SDD)

This project uses **speckit** (`specify-cli`). Every feature starts as a spec before any code is written.

### Available Commands (Claude Code slash commands)

- `/speckit.constitution` — define or update project governing principles (`specs/constitution.md`)
- `/speckit.specify` — write a feature spec
- `/speckit.plan` — write the technical implementation plan
- `/speckit.tasks` — break down the plan into discrete tasks
- `/speckit.implement` — execute the implementation following the tasks

Always read `specs/constitution.md` before writing any spec.

### Spec & Branch Naming Convention

Specs follow `NNN-feature-name` numbering. Each spec maps directly to a git branch with the same name. Branches are created from `main`, worked on, and merged back via PR.

Example:
- Branch `001-denominative-search` → `specs/001-denominative-search/`
- Branch `002-figurative-search` → `specs/002-figurative-search/`

Spec folders are created incrementally as features are specced — they are not pre-planned here.

## Running Locally

**Option A — Homebrew PostgreSQL (current local setup)**

```bash
brew services start postgresql@16
export PATH="/opt/homebrew/opt/postgresql@16/bin:$PATH"
createdb brand_conflict          # first time only
```

**Option B — Docker (when OrbStack/Docker Desktop is available)**

```bash
docker compose -f docker/docker-compose.yml up -d
```

**Then:**

```bash
uv sync
uv run alembic upgrade head
uv run python scripts/seed_brands.py   # one-time, reads sibling project CSVs
uv run uvicorn app.main:app --reload --port 8000
```

## Testing

```bash
uv run pytest tests/unit/          # fast, no DB required
uv run pytest tests/integration/   # requires TEST_DATABASE_URL env var
```

Integration tests use an isolated test database. Never run against production.
