from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.marca import Marca


class MarcaRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_acta(self, acta: int) -> Marca | None:
        result = await self.db.execute(select(Marca).where(Marca.acta == acta))
        return result.scalar_one_or_none()

    async def search(
        self,
        q: str | None = None,
        clase: int | None = None,
        tipo: str | None = None,
        estado: str | None = None,
        offset: int = 0,
        limit: int = 20,
    ) -> list[Marca]:
        """
        Full-text + filter search over marcas.
        When q is provided, uses PostgreSQL FTS (simple dictionary, unaccented).
        """
        stmt = select(Marca)

        if clase is not None:
            stmt = stmt.where(Marca.clase == clase)
        if tipo is not None:
            stmt = stmt.where(Marca.tipo == tipo)
        if estado is not None:
            stmt = stmt.where(Marca.estado == estado)
        if q:
            # Use the GIN FTS index created in the migration
            stmt = stmt.where(
                text("to_tsvector('simple', coalesce(marcas.denominacion, '')) "
                     "@@ plainto_tsquery('simple', :q)")
            ).params(q=q)

        stmt = stmt.offset(offset).limit(limit)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def get_by_clase(self, clase: int, offset: int = 0, limit: int = 1000) -> list[Marca]:
        """Fetch brands for a given INPI class — used by the conflict detection algorithms."""
        result = await self.db.execute(
            select(Marca)
            .where(Marca.clase == clase)
            .where(Marca.estado.in_(["C", "T"]))
            .offset(offset)
            .limit(limit)
        )
        return list(result.scalars().all())

    async def bulk_upsert(self, rows: list[dict]) -> int:
        """
        Insert or update brand records. Used by seed_brands.py and inpi_sync worker.
        Returns number of rows processed.
        """
        if not rows:
            return 0

        stmt = text("""
            INSERT INTO marcas
                (acta, denominacion, clase, titulares, estado, tipo,
                 fecha_ingreso, fecha_vencimiento, numero_resolucion, updated_at)
            VALUES
                (:acta, :denominacion, :clase, :titulares, :estado, :tipo,
                 :fecha_ingreso, :fecha_vencimiento, :numero_resolucion, now())
            ON CONFLICT (acta) DO UPDATE SET
                denominacion      = EXCLUDED.denominacion,
                clase             = EXCLUDED.clase,
                titulares         = EXCLUDED.titulares,
                estado            = EXCLUDED.estado,
                tipo              = EXCLUDED.tipo,
                fecha_ingreso     = EXCLUDED.fecha_ingreso,
                fecha_vencimiento = EXCLUDED.fecha_vencimiento,
                numero_resolucion = EXCLUDED.numero_resolucion,
                updated_at        = now()
        """)

        await self.db.execute(stmt, rows)
        return len(rows)
