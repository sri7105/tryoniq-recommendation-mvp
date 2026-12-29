"""Validated API/data-transfer schemas for the recommendation MVP.

These models validate incoming and outgoing data; persistence is intentionally
kept separate so the API can start before PostgreSQL is configured.
"""
from datetime import datetime, timezone
from enum import Enum
from typing import Annotated
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class StrictSchema(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class GarmentCategory(str, Enum):
    TOP = "top"
    DRESS = "dress"  # Dresses and one-piece garments share one category.
    BOTTOM = "bottom"
    OUTERWEAR = "outerwear"


class Undertone(str, Enum):
    COOL = "Cool"
    NEUTRAL = "Neutral"
    WARM = "Warm"


class Depth(str, Enum):
    FAIR = "Fair"
    MEDIUM = "Medium"
    DEEP = "Deep"


class Season(str, Enum):
    SPRING = "Spring"
    SUMMER = "Summer"
    AUTUMN = "Autumn"
    WINTER = "Winter"


class BodyType(str, Enum):
    HOURGLASS = "Hourglass"
    PEAR = "Pear"
    INVERTED_TRIANGLE = "Inverted Triangle"
    RECTANGLE = "Rectangle"
    APPLE = "Apple"


class FaceShape(str, Enum):
    OVAL = "Oval"
    ROUND = "Round"
    SQUARE = "Square"
    HEART = "Heart"


class FeedbackType(str, Enum):
    LOVE_IT = "love_it"
    NOT_MY_STYLE = "not_my_style"
    BAD_FIT = "bad_fit"


# Compatibility is for outfit slots: candidate category -> categories it can
# pair with. Same-slot candidates are excluded by the caller before ranking.
CATEGORY_COMPATIBILITY = {
    GarmentCategory.TOP: {GarmentCategory.BOTTOM},
    GarmentCategory.BOTTOM: {GarmentCategory.TOP},
    GarmentCategory.DRESS: set(),
    GarmentCategory.OUTERWEAR: {GarmentCategory.TOP, GarmentCategory.DRESS},
}


def categories_compatible(candidate: GarmentCategory, selected: GarmentCategory) -> bool:
    """Whether candidate can complete an outfit containing selected."""
    return (selected in CATEGORY_COMPATIBILITY[candidate]
            or candidate in CATEGORY_COMPATIBILITY[selected])


class Silhouette(str, Enum):
    FITTED = "fitted"
    A_LINE = "a_line"
    STRAIGHT = "straight"
    RELAXED = "relaxed"
    WRAP = "wrap"
    FLARED = "flared"
    STRUCTURED = "structured"


class Waistline(str, Enum):
    NATURAL = "natural"
    HIGH = "high"
    EMPIRE = "empire"
    DROP = "drop"
    NONE = "none"


class Neckline(str, Enum):
    CREW = "crew"
    V_NECK = "v_neck"
    SCOOP = "scoop"
    SQUARE = "square"
    BOAT = "boat"
    COLLARED = "collared"
    OFF_SHOULDER = "off_shoulder"
    TURTLENECK = "turtleneck"
    NOT_APPLICABLE = "not_applicable"


class SleeveType(str, Enum):
    SLEEVELESS = "sleeveless"
    SHORT = "short"
    THREE_QUARTER = "three_quarter"
    LONG = "long"
    PUFF = "puff"
    NOT_APPLICABLE = "not_applicable"


class Occasion(str, Enum):
    CASUAL = "casual"
    WORK = "work"
    FORMAL = "formal"
    FESTIVE = "festive"
    PARTY = "party"
    ACTIVE = "active"


class GarmentCreate(StrictSchema):
    sku: Annotated[str, Field(min_length=1, max_length=80)]
    name: Annotated[str, Field(min_length=1, max_length=160)]
    category: GarmentCategory
    color_hex: str
    silhouette: Silhouette
    waistline: Waistline = Waistline.NONE
    neckline: Neckline = Neckline.NOT_APPLICABLE
    sleeve_type: SleeveType = SleeveType.NOT_APPLICABLE
    fabric_weight_gsm: int | None = Field(default=None, ge=30, le=1000)
    weather_season: str | None = Field(default=None, max_length=32)
    occasions: set[Occasion] = Field(min_length=1)
    image_url: str | None = Field(default=None, max_length=500)
    product_url: str | None = Field(default=None, max_length=500)
    brand: str | None = Field(default=None, max_length=80)
    price_inr: int | None = Field(default=None, ge=0)
    active: bool = True

    @field_validator("color_hex")
    @classmethod
    def normalize_hex(cls, value: str) -> str:
        value = value.strip()
        if not value.startswith("#"):
            value = "#" + value
        if len(value) != 7 or any(c not in "0123456789abcdefABCDEF" for c in value[1:]):
            raise ValueError("color_hex must be a six-digit RGB hex value, e.g. #C1440E")
        return value.upper()

    @model_validator(mode="after")
    def check_applicability(self):
        if self.category in {GarmentCategory.BOTTOM} and self.neckline != Neckline.NOT_APPLICABLE:
            raise ValueError("bottoms must use neckline='not_applicable'")
        if self.category in {GarmentCategory.BOTTOM} and self.sleeve_type != SleeveType.NOT_APPLICABLE:
            raise ValueError("bottoms must use sleeve_type='not_applicable'")
        return self


class Garment(GarmentCreate):
    id: UUID = Field(default_factory=uuid4)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class MeasurementInput(StrictSchema):
    """Optional body measurements in centimetres; never inferred from photos."""
    chest_cm: float | None = Field(default=None, gt=30, le=250)
    waist_cm: float | None = Field(default=None, gt=30, le=250)
    hips_cm: float | None = Field(default=None, gt=30, le=250)

    @model_validator(mode="after")
    def all_or_none(self):
        values = (self.chest_cm, self.waist_cm, self.hips_cm)
        if any(v is not None for v in values) and not all(v is not None for v in values):
            raise ValueError("provide chest, waist, and hips together, or leave all blank")
        return self


class UserProfileCreate(StrictSchema):
    """Minimal, pseudonymous profile. Do not put names/emails or photos here."""
    preferred_occasions: set[Occasion] = Field(default_factory=set)
    preferred_colors: list[str] = Field(default_factory=list, max_length=30)
    measurements: MeasurementInput = Field(default_factory=MeasurementInput)
    body_type_override: BodyType | None = None
    undertone_override: Undertone | None = None
    depth_override: Depth | None = None
    season_override: Season | None = None
    face_shape_override: FaceShape | None = None
    age_18_or_over_confirmed: bool
    consent_version: Annotated[str, Field(min_length=1, max_length=40)]
    consented_at: datetime

    @field_validator("preferred_colors")
    @classmethod
    def normalize_colors(cls, values: list[str]) -> list[str]:
        normalized = []
        for value in values:
            value = value.strip()
            if not value.startswith("#"):
                value = "#" + value
            if len(value) != 7 or any(c not in "0123456789abcdefABCDEF" for c in value[1:]):
                raise ValueError("preferred colors must be six-digit RGB hex values")
            normalized.append(value.upper())
        return normalized

    @field_validator("consented_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("consented_at must include a timezone")
        return value

    @model_validator(mode="after")
    def require_adult_confirmation(self):
        if not self.age_18_or_over_confirmed:
            raise ValueError("this MVP requires confirmation that the user is 18 or older")
        return self


class UserProfile(UserProfileCreate):
    id: UUID = Field(default_factory=uuid4)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class UserProfilePublic(StrictSchema):
    """Public-safe profile representation, excluding measurements and consent metadata."""
    id: UUID
    preferred_occasions: set[Occasion]
    preferred_colors: list[str]
    body_type_override: BodyType | None
    undertone_override: Undertone | None
    depth_override: Depth | None
    season_override: Season | None
    face_shape_override: FaceShape | None


class Feedback(StrictSchema):
    user_id: UUID
    garment_id: UUID
    feedback: FeedbackType
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @field_validator("created_at")
    @classmethod
    def feedback_timestamp_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("created_at must include a timezone")
        return value


class ScoreComponents(StrictSchema):
    color: float | None = Field(default=None, ge=0, le=1)
    body_fit: float | None = Field(default=None, ge=0, le=1)
    face_neckline: float | None = Field(default=None, ge=0, le=1)
    occasion: float | None = Field(default=None, ge=0, le=1)
    personal_taste: float | None = Field(default=None, ge=0, le=1)


class RecommendationResult(StrictSchema):
    garment: Garment
    score: float = Field(ge=0, le=1)
    components: ScoreComponents
    explanation: list[str] = Field(default_factory=list)
    store_links: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def needs_a_contributing_component(self):
        if all(value is None for value in self.components.model_dump().values()):
            raise ValueError("at least one score component must contribute")
        return self

