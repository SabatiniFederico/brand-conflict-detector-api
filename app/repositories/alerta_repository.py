import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.alerta import Alerta


class AlertaRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_id(self, alerta_id: uuid.UUID) -> Alerta | None:
        result = await self.db.execute(select(Alerta).where(Alerta.id == alerta_id))
        return result.scalar_one_or_none()

    async def list_by_monitor(
        self,
        monitor_id: uuid.UUID,
        offset: int = 0,
        limit: int = 50,
    ) -> list[Alerta]:
        result = await self.db.execute(
            select(Alerta)
            .where(Alerta.monitor_id == monitor_id)
            .order_by(Alerta.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_unread_by_user(
        self,
        user_id: uuid.UUID,
        offset: int = 0,
        limit: int = 50,
    ) -> list[Alerta]:
        """Unread alerts across all monitors for a user."""
        from app.models.monitor import Monitor

        result = await self.db.execute(
            select(Alerta)
            .join(Monitor, Alerta.monitor_id == Monitor.id)
            .where(Monitor.user_id == user_id)
            .where(Alerta.visto.is_(False))
            .order_by(Alerta.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def create(
        self,
        monitor_id: uuid.UUID,
        acta_conflicto: int | None,
        score: float | None,
        riesgo: str | None,
        algorithm_id: str | None = None,
    ) -> Alerta:
        alerta = Alerta(
            monitor_id=monitor_id,
            acta_conflicto=acta_conflicto,
            score=score,
            riesgo=riesgo,
            algorithm_id=algorithm_id,
        )
        self.db.add(alerta)
        await self.db.flush()
        return alerta

    async def mark_as_read(self, alerta: Alerta) -> Alerta:
        alerta.visto = True
        await self.db.flush()
        return alerta

    async def bulk_create(self, alertas: list[Alerta]) -> None:
        self.db.add_all(alertas)
        await self.db.flush()
