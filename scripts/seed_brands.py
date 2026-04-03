"""
Load INPI brand data from CSV files into the marcas table.

Source: ../brand-conflict-detector/data/denominative/class_NN.csv
Usage:
    uv run python scripts/seed_brands.py [--class 25] [--batch-size 5000]

CSV columns expected:
    acta, denominacion, tipo_marca, clase, estado, titulares,
    fecha_ingreso, fecha_vencimiento, numero_resolucion
"""

import argparse
import asyncio
import sys
from datetime import date
from pathlib import Path

import pandas as pd
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Allow running from project root
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.config import settings  # noqa: E402


def parse_date(value) -> date | None:
    if pd.isna(value) or value == "" or value is None:
        return None
    try:
        # CSV dates come as ISO 8601 strings with timezone: 1995-07-07T03:00:00
        return pd.to_datetime(value, utc=True).date()
    except Exception:
        return None


def csv_to_rows(df: pd.DataFrame) -> list[dict]:
    rows = []
    for _, row in df.iterrows():
        acta = row.get("acta")
        if pd.isna(acta):
            continue
        rows.append({
            "acta": int(acta),
            "denominacion": row.get("denominacion") or None,
            "clase": int(row["clase"]) if not pd.isna(row.get("clase")) else None,
            "titulares": row.get("titulares") or None,
            "estado": row.get("estado") or None,
            # CSV column is 'tipo_marca', stored in DB as 'tipo'
            "tipo": row.get("tipo_marca") or None,
            "fecha_ingreso": parse_date(row.get("fecha_ingreso")),
            "fecha_vencimiento": parse_date(row.get("fecha_vencimiento")),
            "numero_resolucion": row.get("numero_resolucion") or None,
        })
    return rows


async def seed_class(
    session: AsyncSession,
    csv_path: Path,
    batch_size: int,
    class_num: int,
) -> int:
    from app.repositories.marca_repository import MarcaRepository

    try:
        df = pd.read_csv(csv_path, low_memory=False)
    except Exception as e:
        print(f"  [!] Could not read {csv_path}: {e}")
        return 0

    rows = csv_to_rows(df)
    if not rows:
        print(f"  Class {class_num:02d}: empty file, skipping")
        return 0

    repo = MarcaRepository(session)
    total = 0
    for i in range(0, len(rows), batch_size):
        batch = rows[i : i + batch_size]
        await repo.bulk_upsert(batch)
        await session.commit()
        total += len(batch)

    return total


async def main(only_class: int | None, batch_size: int) -> None:
    data_dir = Path(settings.brand_data_dir)
    if not data_dir.exists():
        print(f"[!] brand_data_dir not found: {data_dir}")
        print("    Set BRAND_DATA_DIR in .env.local pointing to the denominative CSV directory.")
        sys.exit(1)

    engine = create_async_engine(settings.database_url, echo=False)
    SessionLocal = async_sessionmaker(bind=engine, expire_on_commit=False)

    classes = range(1, 46) if only_class is None else [only_class]
    grand_total = 0

    async with SessionLocal() as session:
        for class_num in classes:
            csv_path = data_dir / f"class_{class_num:02d}.csv"
            if not csv_path.exists():
                print(f"  Class {class_num:02d}: file not found, skipping")
                continue
            print(f"  Class {class_num:02d}: loading {csv_path.name} ...", end=" ", flush=True)
            count = await seed_class(session, csv_path, batch_size, class_num)
            print(f"{count:,} rows")
            grand_total += count

    await engine.dispose()
    print(f"\nDone. {grand_total:,} total rows upserted into marcas.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed INPI brand data into PostgreSQL")
    parser.add_argument("--class", dest="only_class", type=int, default=None,
                        help="Seed only this INPI class number (1-45)")
    parser.add_argument("--batch-size", type=int, default=5000,
                        help="Rows per batch insert (default: 5000)")
    args = parser.parse_args()
    asyncio.run(main(args.only_class, args.batch_size))
