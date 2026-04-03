# Tasks: Database Schema and DAO Layer

**Input**: [plan.md](plan.md), [spec.md](spec.md)
**Branch**: `001-database-schema`

> **Context**: Implementation (migration, models, repositories, seed script) was completed in a prior session.
> These tasks cover the only remaining gap: integration tests required by Constitution Principle V.

---

## Phase 1: Setup — Test Infrastructure (Blocking)

**Purpose**: DB de tests + fixtures compartidos. Nada puede correr sin esto.

- [x] T001 Crear base de datos `brand_conflict_test` (`createdb brand_conflict_test`)
- [x] T002 Expandir `tests/conftest.py` con fixtures async: engine function-scoped, truncate antes de cada test para aislamiento limpio

**Checkpoint**: `uv run pytest tests/integration/ --collect-only` no debe arrojar errores de import ni de conexión.

---

## Phase 2: US1 — Seed / Bulk Upsert (Priority: P1)

**Goal**: Verificar que `MarcaRepository.bulk_upsert` funciona, es idempotente y maneja edge cases.

**Independent Test**: correr solo `tests/integration/test_marca_repository.py` y ver verde.

- [x] T003 [US1] Crear `tests/integration/test_marca_repository.py` con los siguientes casos:
  - `bulk_upsert` inserta filas y retorna el conteo correcto
  - `bulk_upsert` con lista vacía retorna 0 sin error (SC-003 edge case)
  - `bulk_upsert` es idempotente — correrlo dos veces con los mismos datos produce el mismo estado (SC-003)
  - `get_by_acta` retorna el registro correcto
  - Una marca con `fecha_vencimiento=None` se inserta sin error

**Checkpoint**: `uv run pytest tests/integration/test_marca_repository.py -v` verde.

---

## Phase 3: US2 — Brand Search (Priority: P2)

**Goal**: Verificar que la búsqueda FTS + filtros funciona sobre datos reales en la DB de tests.

**Independent Test**: correr solo los tests de search en `test_marca_repository.py`.

- [x] T004 [US2] Agregar casos de búsqueda a `tests/integration/test_marca_repository.py`:
  - `search` con `q` + `clase` retorna los resultados esperados
  - `search` con `q` que no matchea nada retorna lista vacía (sin error)
  - `search` sin filtros retorna resultados paginados (`limit` respetado)
  - `get_by_clase` filtra por `estado` correctamente

**Checkpoint**: `uv run pytest tests/integration/test_marca_repository.py -v` verde (todos los casos, incluyendo los de Phase 2).

---

## Phase 4: US3 — Monitor Lifecycle (Priority: P3)

**Goal**: Verificar el ciclo de vida completo de monitores y alertas, incluyendo soft delete.

**Independent Test**: correr `test_monitor_repository.py` y `test_alerta_repository.py`.

- [x] T005 [P] [US3] Crear `tests/integration/test_monitor_repository.py`:
  - `create` almacena el monitor con todos los campos correctos
  - `list_by_user(only_active=True)` excluye los soft-deleted
  - `soft_delete` setea `activo=False` pero el registro persiste en la DB
  - `list_active` retorna solo monitores activos de todos los usuarios
  - `update_nombre` persiste el nuevo nombre

- [x] T006 [P] [US3] Crear `tests/integration/test_alerta_repository.py`:
  - `create` almacena la alerta vinculada al monitor
  - `list_by_monitor` retorna alertas en orden descendente
  - `list_unread_by_user` retorna solo las no leídas del usuario correcto
  - `mark_as_read` setea `visto=True`
  - Alerta con `acta_conflicto=None` se inserta sin error (SET NULL edge case)

**Checkpoint**: `uv run pytest tests/integration/ -v` verde completo.

---

## Phase 5: Validación Final

- [x] T007 Correr suite completa y confirmar que todos los tests pasan: `uv run pytest tests/integration/ -v --tb=short`
- [x] T008 Confirmar que `uv run pytest tests/unit/` también pasa (no hay regresiones)

---

## Dependencies & Execution Order

- **T001 → T002**: deben completarse antes que cualquier test
- **T003, T004**: secuenciales (mismo archivo)
- **T005, T006**: pueden correr en paralelo (archivos distintos), pero ambos dependen de T002
- **T007, T008**: al final, después de todos los anteriores

## Notas

- Los tests de integración requieren `TEST_DATABASE_URL` en `.env.local` — ya configurado.
- Cada test corre en una transacción que hace rollback al finalizar: aislamiento sin recrear tablas.
- No mockear la DB bajo ninguna circunstancia (Constitution V).
