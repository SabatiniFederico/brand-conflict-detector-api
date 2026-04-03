from datetime import date, datetime

from sqlalchemy import BigInteger, Date, DateTime, SmallInteger, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models import Base


class Marca(Base):
    """
    Brand record from INPI Argentina.

    Source: ../brand-conflict-detector/data/denominative/class_NN.csv
    Populated via scripts/seed_brands.py, updated weekly by inpi_sync worker.

    tipo values from INPI: 'Denominativa', 'Mixta', 'Figurativa', 'Auditiva'
    estado values: 'C' (Concedida/Granted), 'T' (En Trámite/Pending)
    """

    __tablename__ = "marcas"

    acta: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    denominacion: Mapped[str | None] = mapped_column(Text, nullable=True, index=True)
    clase: Mapped[int | None] = mapped_column(SmallInteger, nullable=True, index=True)
    titulares: Mapped[str | None] = mapped_column(Text, nullable=True)
    estado: Mapped[str | None] = mapped_column(String(10), nullable=True, index=True)
    tipo: Mapped[str | None] = mapped_column(String(30), nullable=True, index=True)
    fecha_ingreso: Mapped[date | None] = mapped_column(Date, nullable=True)
    fecha_vencimiento: Mapped[date | None] = mapped_column(Date, nullable=True)
    numero_resolucion: Mapped[str | None] = mapped_column(String(50), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    alertas: Mapped[list["Alerta"]] = relationship(back_populates="marca")  # noqa: F821
