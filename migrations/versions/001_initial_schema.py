"""initial schema

Revision ID: 001
Revises:
Create Date: 2026-04-03

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=True),
        sa.Column("picture_url", sa.Text(), nullable=True),
        sa.Column("google_id", sa.String(128), nullable=True),
        sa.Column("plan", sa.String(20), nullable=False, server_default="free"),
        sa.Column("is_admin", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_google_id", "users", ["google_id"], unique=True)

    op.create_table(
        "marcas",
        sa.Column("acta", sa.BigInteger(), primary_key=True),
        sa.Column("denominacion", sa.Text(), nullable=True),
        sa.Column("clase", sa.SmallInteger(), nullable=True),
        sa.Column("titulares", sa.Text(), nullable=True),
        sa.Column("estado", sa.String(10), nullable=True),
        sa.Column("tipo", sa.String(30), nullable=True),
        sa.Column("fecha_ingreso", sa.Date(), nullable=True),
        sa.Column("fecha_vencimiento", sa.Date(), nullable=True),
        sa.Column("numero_resolucion", sa.String(50), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_marcas_clase", "marcas", ["clase"])
    op.create_index("ix_marcas_estado", "marcas", ["estado"])
    op.create_index("ix_marcas_tipo", "marcas", ["tipo"])
    op.create_index("ix_marcas_denominacion", "marcas", ["denominacion"])
    # Full-text search index on denominacion
    op.execute(
        "CREATE INDEX ix_marcas_denominacion_fts ON marcas "
        "USING gin(to_tsvector('simple', coalesce(denominacion, '')))"
    )

    op.create_table(
        "monitores",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("nombre", sa.Text(), nullable=False),
        sa.Column("clase", sa.SmallInteger(), nullable=False),
        sa.Column("tipo", sa.String(20), nullable=False),
        sa.Column("valor", sa.Text(), nullable=False),
        sa.Column("grupo", sa.Text(), nullable=True),
        sa.Column("activo", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_monitores_user_id", "monitores", ["user_id"])

    op.create_table(
        "alertas",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "monitor_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("monitores.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "acta_conflicto",
            sa.BigInteger(),
            sa.ForeignKey("marcas.acta", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("riesgo", sa.String(20), nullable=True),
        sa.Column("algorithm_id", sa.String(50), nullable=True),
        sa.Column("visto", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.create_index("ix_alertas_monitor_id", "alertas", ["monitor_id"])
    op.create_index("ix_alertas_acta_conflicto", "alertas", ["acta_conflicto"])

    op.create_table(
        "inpi_sync_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="running"),
        sa.Column("new_brands_found", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("monitors_evaluated", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("alerts_generated", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("inpi_sync_runs")
    op.drop_table("alertas")
    op.drop_table("monitores")
    op.execute("DROP INDEX IF EXISTS ix_marcas_denominacion_fts")
    op.drop_table("marcas")
    op.drop_table("users")
