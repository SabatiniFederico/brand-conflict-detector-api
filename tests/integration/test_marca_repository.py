"""
Integration tests for MarcaRepository.

Covers:
  US1 — bulk_upsert: insertion, idempotency, empty-list edge case, nullable fields
  US2 — search: FTS + filters, empty results, pagination
"""

from datetime import date

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.marca_repository import MarcaRepository

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_marca(acta: int, denominacion: str = "TESTBRAND", clase: int = 25, **kwargs) -> dict:
    return {
        "acta": acta,
        "denominacion": denominacion,
        "clase": clase,
        "titulares": kwargs.get("titulares", "Titular S.A."),
        "estado": kwargs.get("estado", "C"),
        "tipo": kwargs.get("tipo", "Denominativa"),
        "fecha_ingreso": kwargs.get("fecha_ingreso", date(2020, 1, 15)),
        "fecha_vencimiento": kwargs.get("fecha_vencimiento", date(2030, 1, 15)),
        "numero_resolucion": kwargs.get("numero_resolucion", "RES-001"),
    }


# ---------------------------------------------------------------------------
# US1 — bulk_upsert
# ---------------------------------------------------------------------------

async def test_bulk_upsert_inserts_rows_and_returns_count(db: AsyncSession):
    repo = MarcaRepository(db)
    rows = [make_marca(1001), make_marca(1002), make_marca(1003)]

    count = await repo.bulk_upsert(rows)
    await db.commit()

    assert count == 3
    marca = await repo.get_by_acta(1001)
    assert marca is not None
    assert marca.denominacion == "TESTBRAND"


async def test_bulk_upsert_empty_list_returns_zero(db: AsyncSession):
    repo = MarcaRepository(db)
    count = await repo.bulk_upsert([])
    assert count == 0


async def test_bulk_upsert_is_idempotent(db: AsyncSession):
    repo = MarcaRepository(db)
    rows = [make_marca(2001, denominacion="ORIGINAL")]

    await repo.bulk_upsert(rows)
    await db.commit()

    # Run again with updated denominacion — should update, not duplicate
    rows_updated = [make_marca(2001, denominacion="UPDATED")]
    await repo.bulk_upsert(rows_updated)
    await db.commit()

    marca = await repo.get_by_acta(2001)
    assert marca is not None
    assert marca.denominacion == "UPDATED"


async def test_bulk_upsert_nullable_fecha_vencimiento(db: AsyncSession):
    repo = MarcaRepository(db)
    rows = [make_marca(3001, fecha_vencimiento=None, estado="T")]

    count = await repo.bulk_upsert(rows)
    await db.commit()

    assert count == 1
    marca = await repo.get_by_acta(3001)
    assert marca is not None
    assert marca.fecha_vencimiento is None


async def test_get_by_acta_returns_none_for_missing(db: AsyncSession):
    repo = MarcaRepository(db)
    result = await repo.get_by_acta(999999)
    assert result is None


# ---------------------------------------------------------------------------
# US2 — search
# ---------------------------------------------------------------------------

async def test_search_by_clase_returns_matching_brands(db: AsyncSession):
    repo = MarcaRepository(db)
    await repo.bulk_upsert([
        make_marca(4001, denominacion="ADIDAS", clase=25),
        make_marca(4002, denominacion="NIKE", clase=25),
        make_marca(4003, denominacion="COCA COLA", clase=32),
    ])
    await db.commit()

    results = await repo.search(clase=25)
    actas = [r.acta for r in results]
    assert 4001 in actas
    assert 4002 in actas
    assert 4003 not in actas


async def test_search_fts_returns_matching_brand(db: AsyncSession):
    repo = MarcaRepository(db)
    await repo.bulk_upsert([
        make_marca(5001, denominacion="PATAGONIA", clase=25),
        make_marca(5002, denominacion="MONTAGNA", clase=25),
    ])
    await db.commit()

    results = await repo.search(q="patagonia", clase=25)
    actas = [r.acta for r in results]
    assert 5001 in actas
    assert 5002 not in actas


async def test_search_no_match_returns_empty_list(db: AsyncSession):
    repo = MarcaRepository(db)
    results = await repo.search(q="xzqwxzqw", clase=25)
    assert results == []


async def test_search_invalid_clase_returns_empty_list(db: AsyncSession):
    repo = MarcaRepository(db)
    results = await repo.search(clase=99)
    assert results == []


async def test_search_respects_limit(db: AsyncSession):
    repo = MarcaRepository(db)
    rows = [make_marca(6000 + i, denominacion=f"BRAND{i}", clase=3) for i in range(10)]
    await repo.bulk_upsert(rows)
    await db.commit()

    results = await repo.search(clase=3, limit=5)
    assert len(results) <= 5


async def test_get_by_clase_filters_estado(db: AsyncSession):
    repo = MarcaRepository(db)
    await repo.bulk_upsert([
        make_marca(7001, clase=10, estado="C"),
        make_marca(7002, clase=10, estado="T"),
        make_marca(7003, clase=10, estado="X"),  # unknown — should be excluded
    ])
    await db.commit()

    results = await repo.get_by_clase(10)
    actas = [r.acta for r in results]
    assert 7001 in actas
    assert 7002 in actas
    assert 7003 not in actas
