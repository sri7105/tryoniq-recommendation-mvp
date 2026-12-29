"""Database schema creation and idempotent catalog seeding."""
from sqlalchemy import inspect, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from catalog_seed import seed_catalog
from database import SessionLocal, engine
from models import Base, GarmentORM


def ensure_schema(target_engine: Engine | None = None) -> None:
    """Create all database tables if they do not exist and apply additive MVP columns."""
    eng = target_engine or engine
    Base.metadata.create_all(bind=eng)
    inspector = inspect(eng)
    if "garments" in inspector.get_table_names():
        cols = {c["name"] for c in inspector.get_columns("garments")}
        additive = {
            "image_url": "VARCHAR(500)",
            "product_url": "VARCHAR(500)",
            "brand": "VARCHAR(80)",
            "price_inr": "INTEGER",
            "weather_season": "VARCHAR(32)",
        }
        missing = [(col, col_type) for col, col_type in additive.items() if col not in cols]
        if missing:
            with eng.begin() as conn:
                for col, col_type in missing:
                    conn.execute(text(f"ALTER TABLE garments ADD COLUMN {col} {col_type}"))
    if "user_profiles" in inspector.get_table_names():
        ucols = {c["name"] for c in inspector.get_columns("user_profiles")}
        u_additive = {
            "face_shape": "VARCHAR(32)",
            "face_shape_confidence": "FLOAT",
            "face_ratios": "JSON",
        }
        u_missing = [(col, col_type) for col, col_type in u_additive.items() if col not in ucols]
        if u_missing:
            with eng.begin() as conn:
                for col, col_type in u_missing:
                    conn.execute(text(f"ALTER TABLE user_profiles ADD COLUMN {col} {col_type}"))


def seed_database_catalog(db: Session, source: str = "curated_demo") -> int:
    """Insert curated demo garments that are not yet in the garments table."""
    items = seed_catalog()
    existing_skus = set(db.scalars(select(GarmentORM.sku)).all())
    added = 0
    for item in items:
        if item.sku in existing_skus:
            continue
        db.add(
            GarmentORM(
                id=item.id,
                sku=item.sku,
                name=item.name,
                category=item.category.value,
                color_hex=item.color_hex,
                silhouette=item.silhouette.value,
                waistline=item.waistline.value,
                neckline=item.neckline.value,
                sleeve_type=item.sleeve_type.value,
                fabric_weight_gsm=item.fabric_weight_gsm,
                occasions=sorted(o.value for o in item.occasions),
                active=item.active,
                source=source,
                created_at=item.created_at,
            )
        )
        added += 1
    if added:
        db.commit()
    return added


def init_db(target_engine: Engine | None = None) -> int:
    """Ensure schema exists and curated catalog is seeded."""
    eng = target_engine or engine
    ensure_schema(eng)
    with Session(eng) as db:
        return seed_database_catalog(db)


if __name__ == "__main__":
    added = init_db()
    with SessionLocal() as session:
        total = len(session.scalars(select(GarmentORM.id)).all())
    print(f"Database initialized ({engine.dialect.name}); added {added} garments, total {total}.")
