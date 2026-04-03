import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.monitor import Monitor


class MonitorRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_id(self, monitor_id: uuid.UUID) -> Monitor | None:
        result = await self.db.execute(select(Monitor).where(Monitor.id == monitor_id))
        return result.scalar_one_or_none()

    async def get_by_id_and_user(
        self, monitor_id: uuid.UUID, user_id: uuid.UUID
    ) -> Monitor | None:
        result = await self.db.execute(
            select(Monitor)
            .where(Monitor.id == monitor_id)
            .where(Monitor.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def list_by_user(
        self,
        user_id: uuid.UUID,
        only_active: bool = True,
        offset: int = 0,
        limit: int = 50,
    ) -> list[Monitor]:
        stmt = select(Monitor).where(Monitor.user_id == user_id)
        if only_active:
            stmt = stmt.where(Monitor.activo.is_(True))
        stmt = stmt.order_by(Monitor.created_at.desc()).offset(offset).limit(limit)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def list_active(self, offset: int = 0, limit: int = 500) -> list[Monitor]:
        """Used by the weekly sync worker to iterate over all active monitors."""
        result = await self.db.execute(
            select(Monitor)
            .where(Monitor.activo.is_(True))
            .offset(offset)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def create(
        self,
        user_id: uuid.UUID,
        nombre: str,
        clase: int,
        tipo: str,
        valor: str,
        grupo: str | None = None,
    ) -> Monitor:
        monitor = Monitor(
            user_id=user_id,
            nombre=nombre,
            clase=clase,
            tipo=tipo,
            valor=valor,
            grupo=grupo,
        )
        self.db.add(monitor)
        await self.db.flush()
        return monitor

    async def soft_delete(self, monitor: Monitor) -> None:
        monitor.activo = False
        await self.db.flush()

    async def update_nombre(self, monitor: Monitor, nombre: str) -> Monitor:
        monitor.nombre = nombre
        await self.db.flush()
        return monitor
