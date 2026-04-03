<!-- Sync Impact Report
Version change: 0.0.0 (template) → 1.0.0 (initial ratification)
Added sections: Core Principles (I–VII), Data & Algorithms, Development Workflow, Governance
Removed sections: none (initial version)
Templates requiring updates: none at ratification
Follow-up TODOs: none
-->

# Brand Conflict Detector API Constitution

## Core Principles

### I. Spec-First (NON-NEGOTIABLE)

Every feature MUST begin with a spec written via `/speckit-specify` before any implementation code is written.
The sequence is always: spec → plan → tasks → implement.
No code may be merged to `main` that does not trace back to an approved spec.
Each spec maps 1:1 to a git branch using the `NNN-feature-name` naming convention.

**Rationale**: Prevents premature implementation, ensures architectural coherence, and keeps the product roadmap explicit and reviewable.

### II. Independent & Production-Ready

This API is a standalone, self-contained production service.
It MUST NOT import or depend on the sibling research project (`../brand-conflict-detector`) at runtime.
Algorithms discovered in research notebooks are re-implemented cleanly here before shipping.
Research code is volatile; production code here is stable and maintained.

**Rationale**: The research project may change or disappear. This API must be deployable independently to any host with no external Python package coupling beyond what is declared in `pyproject.toml`.

### III. Repository Pattern (NON-NEGOTIABLE)

All database access MUST go through `app/repositories/`.
Services call repositories. Routes call services. No ORM queries or raw SQL anywhere else.
This boundary MUST NOT be violated even for convenience.

**Rationale**: Testability — repositories can be mocked or swapped cleanly. Consistency — one place for all data access makes migrations and refactoring safe.

### IV. Layered Architecture

Routes are thin controllers: validate input, call a service, return the response schema.
Services contain business logic: orchestrate repositories, enforce rules, call algorithms.
Repositories contain data access: no business logic, no HTTP concerns.
Algorithms are pure functions or stateless classes: no DB access, no HTTP calls.
Custom exceptions from `app/core/exceptions.py` bubble up through layers; global handlers in `app/main.py` convert them to HTTP responses. `HTTPException` MUST NOT be raised inside services, repositories, or algorithms.

**Rationale**: Each layer has one responsibility. Violations make testing hard and blur accountability.

### V. Test Coverage

All algorithm implementations MUST have unit tests (no DB, no external services).
All API endpoints MUST have integration tests that hit a real test database.
Tests MUST NOT mock the database for integration tests — use `TEST_DATABASE_URL` pointing at an isolated test DB.
Unit tests run fast (`tests/unit/`). Integration tests are marked `@pytest.mark.integration`.

**Rationale**: Mocked DB tests have historically passed while real migrations broke. Real integration tests catch schema drift early.

### VI. Two-Environment Discipline

Every configurable value MUST come from environment variables via `app/config.py` (pydantic-settings).
No hardcoded secrets, URLs, or paths anywhere in `app/`.
Local dev uses Docker Compose for PostgreSQL. Production uses a managed or self-hosted instance.
Code MUST work in both environments purely through env var differences — no `if ENV == "local"` branches in business logic.

**Rationale**: Parity between environments prevents "works on my machine" failures and makes production deployments predictable.

### VII. Auth & Access Control

All routes except `/auth/*` MUST require an authenticated user via the `current_user` dependency.
Access is whitelist-controlled at the application level (`ALLOWED_EMAILS` env var).
Admin routes (`/admin/*`) MUST additionally require `is_admin=True` via the `require_admin` dependency.
Auth mechanism (httpOnly cookie vs Bearer token) MUST be encapsulated in `app/dependencies.py` so it can be changed without touching route handlers.

**Rationale**: This is a private B2B tool. Enforcing auth at the dependency layer ensures no route is accidentally left open.

## Data & Algorithms

### Brand Data

The 800k brand records scraped from INPI are the source of truth stored in PostgreSQL.
The `brands` table is populated once via `scripts/seed_brands.py` and updated weekly by the `inpi_sync` worker.
Brand images (20GB) are stored in local filesystem (dev) or Cloudflare R2 (prod) — never in the database.
Figurative embeddings (pgvector) are pre-computed and stored in `brand_embeddings`.

### Algorithm Portability

When research yields a better algorithm, it is ported to `app/algorithms/` as a clean implementation.
The port MUST include: production-quality code, unit tests, and a brief inline comment linking to the research notebook.
Multiple algorithms MAY run in parallel as strategies; results are merged in `app/core/`.
Risk scoring thresholds (`"alto"` / `"moderado"` / `"bajo"`) are tunable via configuration, not hardcoded.

### Weekly Sync

The INPI sync job runs every Monday. It scrapes newly registered brands, upserts into `brands`,
and evaluates all active monitors. Sync runs are logged to `inpi_sync_runs`.
The job MUST be idempotent: re-running it MUST NOT create duplicates.

## Development Workflow

- Branch from `main` using the spec's `NNN-feature-name` convention.
- Work within the spec folder (`specs/NNN-feature-name/`) — spec, plan, tasks.
- Open a PR when all tasks are complete and tests pass.
- Merge to `main` via PR — no direct pushes to `main`.
- Spec folders are retained in `specs/` permanently as a record of decisions.

## Governance

This constitution supersedes all other development practices for this project.
Amendments require: (1) a rationale explaining why a principle changed, (2) updating this file with a new version and `LAST_AMENDED_DATE`, and (3) updating `CLAUDE.md` if the change affects documented patterns.

Any spec, plan, or task that conflicts with this constitution MUST be revised before implementation begins.

**Version**: 1.0.0 | **Ratified**: 2026-04-03 | **Last Amended**: 2026-04-03
