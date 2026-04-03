"""
Integration tests for AlertaRepository.

Covers US3 — Alertas:
  - create, list_by_monitor, list_unread_by_user, mark_as_read
  - Edge case: null acta_conflicto (SET NULL behaviour)
"""

from datetime import date

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.alerta_repository import AlertaRepository
from app.repositories.marca_repository import MarcaRepository
from app.repositories.monitor_repository import MonitorRepository
from app.repositories.user_repository import UserRepository

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def setup_user_and_monitor(db: AsyncSession, email: str):
    user = await UserRepository(db).create(email=email, name="Test")
    monitor = await MonitorRepository(db).create(
        user_id=user.id,
        nombre="Test Monitor",
        clase=25,
        tipo="denominativo",
        valor="TESTBRAND",
    )
    return user, monitor


async def seed_marca(db: AsyncSession, acta: int):
    await MarcaRepository(db).bulk_upsert([{
        "acta": acta,
        "denominacion": f"MARCA{acta}",
        "clase": 25,
        "titulares": "Titular S.A.",
        "estado": "C",
        "tipo": "Denominativa",
        "fecha_ingreso": date(2020, 1, 1),
        "fecha_vencimiento": None,
        "numero_resolucion": None,
    }])


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

async def test_create_alerta_stores_all_fields(db: AsyncSession):
    user, monitor = await setup_user_and_monitor(db, "alerta_create@example.com")
    await seed_marca(db, 80001)
    await db.commit()

    repo = AlertaRepository(db)
    alerta = await repo.create(
        monitor_id=monitor.id,
        acta_conflicto=80001,
        score=0.92,
        riesgo="alto",
        algorithm_id="jaro_winkler",
    )
    await db.commit()

    assert alerta.id is not None
    assert alerta.monitor_id == monitor.id
    assert alerta.acta_conflicto == 80001
    assert alerta.score == pytest.approx(0.92)
    assert alerta.riesgo == "alto"
    assert alerta.algorithm_id == "jaro_winkler"
    assert alerta.visto is False


async def test_create_alerta_with_null_acta_conflicto(db: AsyncSession):
    """Alerta should be insertable even when the conflicting brand is unknown / deleted."""
    _, monitor = await setup_user_and_monitor(db, "alerta_null@example.com")
    repo = AlertaRepository(db)

    alerta = await repo.create(
        monitor_id=monitor.id,
        acta_conflicto=None,
        score=0.75,
        riesgo="moderado",
    )
    await db.commit()

    assert alerta.id is not None
    assert alerta.acta_conflicto is None


async def test_list_by_monitor_returns_in_descending_order(db: AsyncSession):
    _, monitor = await setup_user_and_monitor(db, "list_monitor@example.com")
    await seed_marca(db, 81001)
    await seed_marca(db, 81002)
    await seed_marca(db, 81003)
    await db.commit()

    repo = AlertaRepository(db)
    for acta in [81001, 81002, 81003]:
        await repo.create(monitor_id=monitor.id, acta_conflicto=acta, score=0.8, riesgo="alto")
    await db.commit()

    results = await repo.list_by_monitor(monitor.id)
    assert len(results) == 3
    # Descending order: most recent first
    dates = [a.created_at for a in results]
    assert dates == sorted(dates, reverse=True)


async def test_list_unread_by_user_returns_only_unread(db: AsyncSession):
    user, monitor = await setup_user_and_monitor(db, "unread@example.com")
    await seed_marca(db, 82001)
    await seed_marca(db, 82002)
    await db.commit()

    repo = AlertaRepository(db)
    unread = await repo.create(monitor_id=monitor.id, acta_conflicto=82001, score=0.9, riesgo="alto")
    read = await repo.create(monitor_id=monitor.id, acta_conflicto=82002, score=0.7, riesgo="moderado")
    await repo.mark_as_read(read)
    await db.commit()

    results = await repo.list_unread_by_user(user.id)
    ids = [a.id for a in results]
    assert unread.id in ids
    assert read.id not in ids


async def test_list_unread_by_user_excludes_other_users(db: AsyncSession):
    user_a, monitor_a = await setup_user_and_monitor(db, "owner_a@example.com")
    _, monitor_b = await setup_user_and_monitor(db, "owner_b@example.com")
    await seed_marca(db, 83001)
    await seed_marca(db, 83002)
    await db.commit()

    repo = AlertaRepository(db)
    alerta_a = await repo.create(monitor_id=monitor_a.id, acta_conflicto=83001, score=0.9, riesgo="alto")
    await repo.create(monitor_id=monitor_b.id, acta_conflicto=83002, score=0.8, riesgo="alto")
    await db.commit()

    results = await repo.list_unread_by_user(user_a.id)
    ids = [a.id for a in results]
    assert alerta_a.id in ids
    assert all(a.monitor_id == monitor_a.id for a in results)


async def test_mark_as_read_sets_visto_true(db: AsyncSession):
    _, monitor = await setup_user_and_monitor(db, "mark_read@example.com")
    await seed_marca(db, 84001)
    await db.commit()

    repo = AlertaRepository(db)
    alerta = await repo.create(monitor_id=monitor.id, acta_conflicto=84001, score=0.85, riesgo="alto")
    await db.commit()

    assert alerta.visto is False
    await repo.mark_as_read(alerta)
    await db.commit()

    fetched = await repo.get_by_id(alerta.id)
    assert fetched is not None
    assert fetched.visto is True
