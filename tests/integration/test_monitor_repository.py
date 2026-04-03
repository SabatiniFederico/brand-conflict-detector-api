"""
Integration tests for MonitorRepository.

Covers US3 — Monitor Lifecycle:
  - create, list_by_user, soft_delete, list_active, update_nombre
"""

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.monitor_repository import MonitorRepository
from app.repositories.user_repository import UserRepository

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def create_test_user(db: AsyncSession, email: str = "test@example.com"):
    repo = UserRepository(db)
    return await repo.create(email=email, name="Test User")


async def create_test_monitor(db: AsyncSession, user_id, **kwargs):
    repo = MonitorRepository(db)
    return await repo.create(
        user_id=user_id,
        nombre=kwargs.get("nombre", "Monitor Nike Clase 25"),
        clase=kwargs.get("clase", 25),
        tipo=kwargs.get("tipo", "denominativo"),
        valor=kwargs.get("valor", "NIKE"),
        grupo=kwargs.get("grupo", None),
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

async def test_create_monitor_stores_all_fields(db: AsyncSession):
    user = await create_test_user(db, "create@example.com")
    repo = MonitorRepository(db)

    monitor = await repo.create(
        user_id=user.id,
        nombre="Nike Clase 25",
        clase=25,
        tipo="denominativo",
        valor="NIKE",
        grupo="Cliente A",
    )
    await db.commit()

    assert monitor.id is not None
    assert monitor.nombre == "Nike Clase 25"
    assert monitor.clase == 25
    assert monitor.tipo == "denominativo"
    assert monitor.valor == "NIKE"
    assert monitor.grupo == "Cliente A"
    assert monitor.activo is True
    assert monitor.user_id == user.id


async def test_list_by_user_only_active_excludes_deleted(db: AsyncSession):
    user = await create_test_user(db, "list_active@example.com")
    repo = MonitorRepository(db)

    active = await create_test_monitor(db, user.id, nombre="Activo")
    inactive = await create_test_monitor(db, user.id, nombre="Inactivo")
    await repo.soft_delete(inactive)
    await db.commit()

    results = await repo.list_by_user(user.id, only_active=True)
    nombres = [m.nombre for m in results]
    assert "Activo" in nombres
    assert "Inactivo" not in nombres


async def test_list_by_user_all_includes_deleted(db: AsyncSession):
    user = await create_test_user(db, "list_all@example.com")
    repo = MonitorRepository(db)

    m = await create_test_monitor(db, user.id, nombre="SoftDeleted")
    await repo.soft_delete(m)
    await db.commit()

    results = await repo.list_by_user(user.id, only_active=False)
    nombres = [m.nombre for m in results]
    assert "SoftDeleted" in nombres


async def test_soft_delete_sets_activo_false_but_keeps_record(db: AsyncSession):
    user = await create_test_user(db, "softdelete@example.com")
    repo = MonitorRepository(db)

    monitor = await create_test_monitor(db, user.id)
    monitor_id = monitor.id
    await repo.soft_delete(monitor)
    await db.commit()

    fetched = await repo.get_by_id(monitor_id)
    assert fetched is not None
    assert fetched.activo is False


async def test_list_active_returns_only_active_across_all_users(db: AsyncSession):
    user_a = await create_test_user(db, "active_a@example.com")
    user_b = await create_test_user(db, "active_b@example.com")
    repo = MonitorRepository(db)

    m_active = await create_test_monitor(db, user_a.id, nombre="ActiveA")
    m_deleted = await create_test_monitor(db, user_b.id, nombre="DeletedB")
    await repo.soft_delete(m_deleted)
    await db.commit()

    results = await repo.list_active()
    ids = [m.id for m in results]
    assert m_active.id in ids
    assert m_deleted.id not in ids


async def test_update_nombre_persists(db: AsyncSession):
    user = await create_test_user(db, "update_nombre@example.com")
    repo = MonitorRepository(db)

    monitor = await create_test_monitor(db, user.id, nombre="Original")
    await repo.update_nombre(monitor, "Updated")
    await db.commit()

    fetched = await repo.get_by_id(monitor.id)
    assert fetched is not None
    assert fetched.nombre == "Updated"


async def test_get_by_id_and_user_returns_none_for_wrong_user(db: AsyncSession):
    user_a = await create_test_user(db, "owner@example.com")
    user_b = await create_test_user(db, "other@example.com")
    repo = MonitorRepository(db)

    monitor = await create_test_monitor(db, user_a.id)
    await db.commit()

    result = await repo.get_by_id_and_user(monitor.id, user_b.id)
    assert result is None
