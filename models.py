"""SQLAlchemy ORM models for consent, derived user profiles, catalog, and feedback.

Stores only consent metadata, derived skin/body attributes, user overrides,
and feedback/taste signals. Never stores uploaded photos or raw image pixels.
"""
from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from schemas import Garment


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class GarmentORM(Base):
    __tablename__ = "garments"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    sku: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    color_hex: Mapped[str] = mapped_column(String(7), nullable=False)
    silhouette: Mapped[str] = mapped_column(String(32), nullable=False)
    waistline: Mapped[str] = mapped_column(String(32), nullable=False)
    neckline: Mapped[str] = mapped_column(String(32), nullable=False)
    sleeve_type: Mapped[str] = mapped_column(String(32), nullable=False)
    fabric_weight_gsm: Mapped[int | None] = mapped_column(Integer, nullable=True)
    weather_season: Mapped[str | None] = mapped_column(String(32), nullable=True)
    occasions: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    product_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    brand: Mapped[str | None] = mapped_column(String(80), nullable=True)
    price_inr: Mapped[int | None] = mapped_column(Integer, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    source: Mapped[str] = mapped_column(String(64), nullable=False, default="curated_demo")
    attribute_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    def to_schema(self) -> Garment:
        return Garment.model_validate(
            {
                "id": self.id,
                "sku": self.sku,
                "name": self.name,
                "category": self.category,
                "color_hex": self.color_hex,
                "silhouette": self.silhouette,
                "waistline": self.waistline,
                "neckline": self.neckline,
                "sleeve_type": self.sleeve_type,
                "fabric_weight_gsm": self.fabric_weight_gsm,
                "weather_season": self.weather_season,
                "occasions": set(self.occasions or []),
                "image_url": self.image_url,
                "product_url": self.product_url,
                "brand": self.brand,
                "price_inr": self.price_inr,
                "active": self.active,
                "created_at": self.created_at,
            }
        )


class UserProfileORM(Base):
    __tablename__ = "user_profiles"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    age_18_or_over_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    consent_version: Mapped[str] = mapped_column(String(40), nullable=False)
    consented_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    preferred_occasions: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    preferred_colors: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)

    chest_cm: Mapped[float | None] = mapped_column(Float, nullable=True)
    waist_cm: Mapped[float | None] = mapped_column(Float, nullable=True)
    hips_cm: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Derived skin analysis fields (no images/pixels stored).
    skin_undertone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    skin_depth: Mapped[str | None] = mapped_column(String(32), nullable=True)
    skin_seasons: Mapped[list | None] = mapped_column(JSON, nullable=True)
    skin_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    skin_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    palette_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # Derived measurement-based body shape fields.
    body_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    body_type_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    body_type_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    body_shape_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # Explicit user overrides & optional face shape.
    body_type_override: Mapped[str | None] = mapped_column(String(40), nullable=True)
    undertone_override: Mapped[str | None] = mapped_column(String(32), nullable=True)
    depth_override: Mapped[str | None] = mapped_column(String(32), nullable=True)
    season_override: Mapped[str | None] = mapped_column(String(32), nullable=True)
    face_shape: Mapped[str | None] = mapped_column(String(32), nullable=True)
    face_shape_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    face_ratios: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    face_shape_override: Mapped[str | None] = mapped_column(String(32), nullable=True)
    face_shape_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    taste_preferences: Mapped[list["TastePreferenceORM"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )
    feedback_events: Mapped[list["FeedbackEventORM"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", passive_deletes=True
    )


class TastePreferenceORM(Base):
    __tablename__ = "taste_preferences"
    __table_args__ = (UniqueConstraint("user_id", "feature_key", name="uq_taste_user_feature"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    feature_key: Mapped[str] = mapped_column(String(120), nullable=False)
    weight: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    user: Mapped["UserProfileORM"] = relationship(back_populates="taste_preferences")


class FeedbackEventORM(Base):
    __tablename__ = "feedback_events"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("user_profiles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    garment_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("garments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    feedback_type: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    user: Mapped["UserProfileORM"] = relationship(back_populates="feedback_events")
