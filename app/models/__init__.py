from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


# Import all models so Alembic autogenerate can detect them
from app.models.alerta import Alerta  # noqa: E402, F401
from app.models.inpi_sync_run import InpiSyncRun  # noqa: E402, F401
from app.models.marca import Marca  # noqa: E402, F401
from app.models.monitor import Monitor  # noqa: E402, F401
from app.models.user import User  # noqa: E402, F401
