# Feature Specification: Database Schema and DAO Layer

**Feature Branch**: `001-database-schema`
**Created**: 2026-04-03
**Status**: Implemented
**Input**: Database schema and data access layer for the Brand Conflict Detector API

## User Scenarios & Testing *(mandatory)*

### User Story 1 — Seed Historical Brand Data (Priority: P1)

As a developer setting up the system for the first time, I need to load 800k brand records scraped from INPI into the database so the conflict detection and brand search features have data to work with.

**Why this priority**: Without brand data, every other feature is non-functional. This unblocks all subsequent specs.

**Independent Test**: Run `seed_brands.py` against a single CSV class and verify brands appear in the `marcas` table with correct field mapping.

**Acceptance Scenarios**:

1. **Given** a valid class CSV file, **When** `seed_brands.py` runs, **Then** all rows are inserted into `marcas` and a count is reported.
2. **Given** `seed_brands.py` runs twice on the same data, **Then** no duplicate rows are created (idempotent upsert).
3. **Given** a brand row with a null `fecha_vencimiento`, **Then** it is stored without error (nullable field).

---

### User Story 2 — Brand Search (Priority: P2)

As an attorney using the system, I need to search the brand database quickly by name and filter by class so I can check existing registrations without waiting for the slow INPI portal.

**Why this priority**: Brand search is one of the three core product features. The full-text index directly supports this.

**Independent Test**: Insert sample brands, call `MarcaRepository.search(q="adidas", clase=25)`, verify relevant results are returned in under 1 second.

**Acceptance Scenarios**:

1. **Given** brands are loaded, **When** I search by partial name with a class filter, **Then** matching results are returned quickly.
2. **Given** a search with no filters, **Then** results are paginated and do not overload the system.
3. **Given** an invalid class number, **Then** the repository returns an empty list without errors.

---

### User Story 3 — Monitor Lifecycle (Priority: P3)

As an attorney, I need to create brand monitors, list them, and deactivate ones I no longer need, without permanently losing the historical alert data.

**Why this priority**: Monitors are the core business value. The schema must support their full lifecycle before the monitoring feature is built.

**Independent Test**: Create a monitor via `MonitorRepository.create`, soft-delete it, verify it no longer appears in `list_by_user(only_active=True)` but still exists in the DB.

**Acceptance Scenarios**:

1. **Given** a user exists, **When** a monitor is created, **Then** it appears in `list_by_user` with `activo=true`.
2. **Given** a monitor exists, **When** `soft_delete` is called, **Then** `activo` is set to `false` and the record is retained.
3. **Given** multiple monitors exist, **When** the weekly sync job calls `list_active`, **Then** only active monitors are returned.

---

### Edge Cases

- Brand record with all nullable fields null (except `acta`) must insert without error.
- `bulk_upsert` with an empty list returns 0 and does not error.
- Searching brands in a class with no data returns an empty list.
- Alertas with a deleted marca (`acta_conflicto` SET NULL) remain accessible and don't cascade-delete.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST store all INPI brand records with: `acta`, `denominacion`, `clase`, `titulares`, `estado`, `tipo`, `fecha_ingreso`, `fecha_vencimiento`, `numero_resolucion`.
- **FR-002**: System MUST support idempotent bulk upsert of brand records (re-running seed does not create duplicates).
- **FR-003**: System MUST support full-text brand search by name, filterable by `clase`, `tipo`, and `estado`.
- **FR-004**: System MUST store user records linked to Google identity with whitelist-compatible fields (`is_active`, `is_admin`).
- **FR-005**: System MUST support brand monitors per user with soft-delete (data is never hard-deleted).
- **FR-006**: System MUST store conflict alerts linking a monitor to a conflicting brand, including similarity score and risk level.
- **FR-007**: System MUST log each weekly INPI sync run with start time, finish time, status, and outcome counts.
- **FR-008**: System MUST support marking individual alerts as read.

### Key Entities

- **Marca**: An INPI-registered brand. Identified by `acta` (unique INPI registration number). Has name, class (1–45 Niza), owner(s), status, type, and relevant dates.
- **User**: An authenticated attorney or admin. Linked to a Google identity. Has a subscription plan tier.
- **Monitor**: A user's ongoing watch over a brand name + class combination. Can be grouped (e.g., by client). Active until explicitly deactivated.
- **Alerta**: A conflict flagged by the weekly job between a monitor's brand and a newly registered brand. Has a score, risk level, and read/unread status.
- **InpiSyncRun**: An audit record of each weekly data sync execution with outcome metrics.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Seeding all 800k brands across 45 classes completes without data loss or duplicates.
- **SC-002**: Brand search with name query and class filter returns results in under 1 second against the full dataset.
- **SC-003**: Running `seed_brands.py` twice against the same source produces identical database state (idempotent).
- **SC-004**: All repository methods are testable in isolation without requiring live routes or services.

## Assumptions

- Brand data source is the CSV files in `../brand-conflict-detector/data/denominative/` for local setup.
- INPI `acta` values are always positive integers; a large integer column is sufficient.
- `tipo` values are stored as received from INPI: `'Denominativa'`, `'Mixta'`, `'Figurativa'`, `'Auditiva'`.
- `estado` values are stored as received from INPI: `'C'` (Concedida), `'T'` (En Trámite).
- Figurative embeddings (vector search) are out of scope for this spec — deferred to the figurative search spec.
- The `grupo` field in monitors is a free-text label for client/matter organization; no referential integrity required.
