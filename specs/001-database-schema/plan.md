# Implementation Plan: Database Schema and DAO Layer

**Branch**: `001-database-schema` | **Date**: 2026-04-03 | **Spec**: [spec.md](spec.md)

## Summary

Lay the PostgreSQL foundation for all product features: full schema (5 tables), ORM models, repository layer with bulk upsert, full-text search, and a seed script that loads 800k INPI brand records from CSV. The implementation was partially completed ahead of spec (schema-first iteration with the user); the plan covers both what's done and the remaining gap — integration tests.

---

## Technical Context

**Language/Version**: Python 3.12
**Primary Dependencies**: FastAPI, SQLAlchemy 2.x (async), Alembic, pydantic-settings, pandas (seed script)
**Storage**: PostgreSQL 16 with pgvector extension (dev via Homebrew or Docker)
**Testing**: pytest + pytest-asyncio; integration tests against a real `TEST_DATABASE_URL`
**Target Platform**: Linux server (prod) / macOS (local dev)
**Project Type**: REST API backend
**Performance Goals**: Brand search with name + class filter < 1 second against 800k records
**Constraints**: Seed must be idempotent; no hard deletes on monitors/alerts
**Scale/Scope**: ~800k brand records, 45 INPI classes, 4 repositories

---

## Constitution Check

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Spec-First | ⚠️ Partial | Schema was designed collaboratively before spec was written; retroactively specced. Acceptable for bootstrapping — won't recur. |
| II. Independent & Production-Ready | ✅ | `scripts/seed_brands.py` reads from sibling project at path; API itself has no runtime import. |
| III. Repository Pattern | ✅ | All DB access in `app/repositories/`. ORM queries only within repository classes. |
| IV. Layered Architecture | ✅ | Migration → models → repositories; no routes/services touch the DB directly. |
| V. Test Coverage | ❌ **GAP** | No tests yet. Integration tests required by constitution before this spec can close. |
| VI. Two-Environment Discipline | ✅ | All config via `app/config.py` / pydantic-settings. No hardcoded paths in `app/`. |
| VII. Auth & Access Control | N/A | No routes in this spec. |

**GATE**: Constitution Principle V is not met. This plan's deliverable includes integration tests to close that gap.

---

## What Is Already Done

The following was built during the initial setup session:

### Migration
- `migrations/versions/001_initial_schema.py` — creates all 5 tables with correct types, constraints, indexes, and the GIN FTS index on `marcas.denominacion`

### ORM Models (`app/models/`)
- `Marca` — BigInteger PK (`acta`), nullable fields, `updated_at` with `onupdate`
- `Monitor` — UUID PK, FK to `users`, soft-delete via `activo` bool
- `Alerta` — UUID PK, FK to `monitores` + `marcas` (SET NULL on marca delete)
- `User` — UUID PK, Google identity fields, `is_active`, `is_admin`, `plan`
- `InpiSyncRun` — audit log for weekly sync runs

### Repositories (`app/repositories/`)
- `MarcaRepository`: `get_by_acta`, `search` (FTS + filters), `get_by_clase`, `bulk_upsert`
- `MonitorRepository`: `get_by_id`, `get_by_id_and_user`, `list_by_user`, `list_active`, `create`, `soft_delete`, `update_nombre`
- `AlertaRepository`: `get_by_id`, `list_by_monitor`, `list_unread_by_user`, `create`, `mark_as_read`, `bulk_create`
- `UserRepository`: user lookup and upsert

### Seed Script (`scripts/seed_brands.py`)
- Reads CSVs from `../brand-conflict-detector/data/denominative/`
- Maps `tipo_marca` → `tipo`, handles null dates, batches by `--batch-size`
- Calls `MarcaRepository.bulk_upsert` — idempotent via `ON CONFLICT (acta) DO UPDATE`
- Supports `--class N` for single-class runs

---

## What Remains to Build

### Integration Tests (`tests/integration/`)

The only gap. Tests must hit a real test database (`TEST_DATABASE_URL`), not mocks.

#### Test DB Fixtures (`tests/conftest.py`)

- `engine` fixture: creates async engine from `TEST_DATABASE_URL`
- `tables` fixture (session-scoped): runs `create_all` once per test session against test DB
- `db` fixture (function-scoped): wraps each test in a transaction that rolls back after, giving test isolation without repeated table drops

#### Test Coverage Required

**`tests/integration/test_marca_repository.py`**
- `bulk_upsert` inserts rows and returns correct count
- `bulk_upsert` is idempotent — running twice yields same state
- `bulk_upsert` with empty list returns 0 without error
- `get_by_acta` returns correct record
- `search` with `q` + `clase` returns matching results
- `search` with no results returns empty list (no crash)
- `get_by_clase` filters by `estado` correctly

**`tests/integration/test_monitor_repository.py`**
- `create` stores monitor with correct fields
- `list_by_user(only_active=True)` excludes soft-deleted
- `soft_delete` sets `activo=False`, record still exists in DB
- `list_active` returns only active monitors across all users
- `update_nombre` persists the new name

**`tests/integration/test_alerta_repository.py`**
- `create` stores alerta linked to monitor
- `list_by_monitor` returns alerts in descending order
- `list_unread_by_user` returns only unread alerts for the correct user
- `mark_as_read` sets `visto=True`
- Alerta with null `acta_conflicto` inserts without error (SET NULL behaviour)

---

## Project Structure

### Documentation (this feature)

```text
specs/001-database-schema/
├── spec.md              ✅
├── plan.md              ← this file
├── checklists/
│   └── requirements.md  ✅
└── tasks.md             ← next step (/speckit.tasks)
```

### Source Code (relevant paths)

```text
app/
├── config.py                        ✅ done
├── database.py                      ✅ done
├── models/
│   ├── __init__.py                  ✅ (Base declared here)
│   ├── marca.py                     ✅ done
│   ├── monitor.py                   ✅ done
│   ├── alerta.py                    ✅ done
│   ├── user.py                      ✅ done
│   └── inpi_sync_run.py             ✅ done
└── repositories/
    ├── marca_repository.py          ✅ done
    ├── monitor_repository.py        ✅ done
    ├── alerta_repository.py         ✅ done
    └── user_repository.py           ✅ done

migrations/
└── versions/001_initial_schema.py   ✅ done

scripts/
└── seed_brands.py                   ✅ done

tests/
├── conftest.py                      ⚠️ minimal — needs DB fixtures
└── integration/
    ├── test_marca_repository.py     ❌ to build
    ├── test_monitor_repository.py   ❌ to build
    └── test_alerta_repository.py    ❌ to build
```

---

## Implementation Phases

### Phase 0 — Research (complete)

Schema designed from INPI data structure, CLAUDE.md spec, and sibling project CSV inspection. No additional research needed.

### Phase 1 — Core Implementation (complete)

All migration, models, repositories, and seed script are done.

### Phase 2 — Tests (this plan's deliverable)

1. Expand `tests/conftest.py` with async DB fixtures (engine, tables, transaction-wrapped `db` session).
2. Write `tests/integration/test_marca_repository.py`.
3. Write `tests/integration/test_monitor_repository.py`.
4. Write `tests/integration/test_alerta_repository.py`.
5. Verify all tests pass against a local `TEST_DATABASE_URL`.
6. Confirm `uv run pytest tests/integration/ -m integration` is green.

---

## Key Decisions

| Decision | Rationale |
|----------|-----------|
| Transaction-rollback test isolation | Faster than dropping/recreating tables per test; real DB behaviour preserved |
| GIN FTS index on `denominacion` using `simple` dictionary | Spanish brand names have many accented/short tokens; `simple` avoids stemming surprises |
| `bulk_upsert` via raw SQL `ON CONFLICT DO UPDATE` | SQLAlchemy's ORM `merge` is too slow for 800k rows; raw `INSERT ... ON CONFLICT` is the idiomatic PostgreSQL approach |
| `acta_conflicto` SET NULL on marca delete | Alerts must survive even if a brand record is removed from the DB; data integrity over cascades |
| Monitors use `activo` bool (soft delete) | Law firms need historical alert data; hard deletes would break audit trails |

---

## Open Questions

None. All requirements are clear. Proceed to `/speckit.tasks`.
