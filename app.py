"""FastAPI backend for TryOnIQ user-centric style recommendation MVP.

Privacy & persistence:
- Consent metadata, derived attributes, overrides, catalog, and feedback persist
  via SQLAlchemy (PostgreSQL via DATABASE_URL, or SQLite demo fallback).
- Uploaded photos are decoded in memory, never written to disk, and never logged.
- Only derived skin metrics/seasons are stored when a consented user_id is linked.
"""
from contextlib import asynccontextmanager
from typing import Literal
from uuid import UUID

import cv2
import numpy as np
from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from body_type import classify_measurements
from database import engine, get_db
from feedback import update_taste_vector
from myntra_dataset_loader import load_myntra_styles_csv, parse_images_csv, persist_myntra_records
from init_db import ensure_schema, seed_database_catalog
from models import FeedbackEventORM, GarmentORM, TastePreferenceORM, UserProfileORM, utc_now
from palettes import PALETTE_REVIEW_NOTICE, SEASON_MAP, SEASON_PALETTES, seasons_for_selection
from schemas import (
    BodyType,
    Depth,
    FaceShape,
    Feedback,
    GarmentCategory,
    MeasurementInput,
    Occasion,
    Season,
    StrictSchema,
    Undertone,
    UserProfileCreate,
)
from scoring import rank_garments
from skin_analysis import analyze
from vton_client import VtonConfigurationError, VtonUpstreamError, get_vton_provider, run_tryon
from weather import CityNotFound, WeatherUnavailable, get_city_weather, weather_allows


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_schema(engine)
    with Session(engine) as db:
        seed_database_catalog(db)
    yield


app = FastAPI(title="TryOnIQ recommendation MVP", version="0.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ConsentRequest(UserProfileCreate):
    pass


class ProfilePreferencesUpdate(StrictSchema):
    preferred_occasions: set[Occasion] | None = None
    preferred_colors: list[str] | None = Field(default=None, max_length=30)
    measurements: MeasurementInput | None = None
    skin_confirmed: bool | None = None
    palette_enabled: bool | None = None
    undertone_override: Undertone | None = None
    depth_override: Depth | None = None
    season_override: Season | None = None
    body_type_confirmed: bool | None = None
    body_shape_enabled: bool | None = None
    body_type_override: BodyType | None = None
    face_shape_override: FaceShape | None = None
    face_shape_enabled: bool | None = None
    clear_skin_overrides: bool = False
    clear_body_type_override: bool = False
    clear_face_shape_override: bool = False


class RecommendationRequest(BaseModel):
    target_category: GarmentCategory
    filter_mode: Literal["compatible", "exact"] = "compatible"
    occasion: Occasion | None = None
    seasons: list[tuple[str, float]] | None = None
    user_id: UUID | None = None
    body_type: BodyType | None = None
    face_shape: FaceShape | None = None
    use_palette: bool | None = None
    use_body_shape: bool | None = None
    use_face_shape: bool | None = None
    weather_city: str | None = Field(default=None, min_length=2, max_length=100)
    limit: int = Field(default=10, ge=1, le=50)


def resolve_weather(city: str):
    try:
        return get_city_weather(city)
    except CityNotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except WeatherUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc


@app.get("/weather")
def weather(city: str = Query(min_length=2, max_length=100)):
    return resolve_weather(city)


class TryOnRequest(BaseModel):
    garment_id: UUID
    user_id: UUID | None = None
    person_image_base64: str | None = None
    angles: int = Field(default=8, ge=4, le=36)


def _load_taste_vector(db: Session, user_id: UUID) -> dict[str, float]:
    rows = db.scalars(select(TastePreferenceORM).where(TastePreferenceORM.user_id == user_id)).all()
    return {row.feature_key: row.weight for row in rows}


def _resolve_profile_seasons(profile: UserProfileORM) -> list[tuple[str, float]] | None:
    if profile.season_override or profile.undertone_override or profile.depth_override:
        eff_undertone = profile.undertone_override or profile.skin_undertone
        eff_depth = profile.depth_override or profile.skin_depth
        resolved = seasons_for_selection(
            undertone=eff_undertone,
            depth=eff_depth,
            season_override=profile.season_override,
        )
        if resolved:
            return resolved
    if profile.skin_seasons:
        return [(str(name), float(weight)) for name, weight in profile.skin_seasons]
    return None


def _serialize_profile(db: Session, profile: UserProfileORM) -> dict:
    taste_vector = _load_taste_vector(db, profile.id)
    feedback_count = db.scalar(
        select(func.count()).select_from(FeedbackEventORM).where(FeedbackEventORM.user_id == profile.id)
    ) or 0
    effective_seasons = _resolve_profile_seasons(profile) if profile.palette_enabled else None
    effective_body_type = (
        (profile.body_type_override or profile.body_type) if profile.body_shape_enabled else None
    )
    effective_face_shape = (
        (profile.face_shape_override or profile.face_shape) if profile.face_shape_enabled else None
    )
    return {
        "user_id": str(profile.id),
        "age_18_or_over_confirmed": profile.age_18_or_over_confirmed,
        "consent_version": profile.consent_version,
        "consented_at": profile.consented_at.isoformat(),
        "preferred_occasions": profile.preferred_occasions or [],
        "preferred_colors": profile.preferred_colors or [],
        "measurements": {
            "chest_cm": profile.chest_cm,
            "waist_cm": profile.waist_cm,
            "hips_cm": profile.hips_cm,
        },
        "skin": {
            "undertone": profile.skin_undertone,
            "depth": profile.skin_depth,
            "seasons": profile.skin_seasons,
            "confidence": profile.skin_confidence,
            "confirmed": profile.skin_confirmed,
            "palette_enabled": profile.palette_enabled,
            "undertone_override": profile.undertone_override,
            "depth_override": profile.depth_override,
            "season_override": profile.season_override,
            "effective_seasons": effective_seasons,
        },
        "body": {
            "body_type": profile.body_type,
            "confidence": profile.body_type_confidence,
            "confirmed": profile.body_type_confirmed,
            "body_shape_enabled": profile.body_shape_enabled,
            "body_type_override": profile.body_type_override,
            "effective_body_type": effective_body_type,
        },
        "face_shape": {
            "face_shape": profile.face_shape,
            "confidence": profile.face_shape_confidence,
            "ratios": profile.face_ratios,
            "face_shape_override": profile.face_shape_override,
            "face_shape_enabled": profile.face_shape_enabled,
            "effective_face_shape": effective_face_shape,
        },
        "taste_vector": taste_vector,
        "feedback_count": int(feedback_count),
    }


@app.get("/health")
def health(db: Session = Depends(get_db)):
    catalog_count = db.scalar(select(func.count()).select_from(GarmentORM).where(GarmentORM.active.is_(True))) or 0
    return {
        "status": "ok",
        "database_dialect": db.bind.dialect.name if db.bind is not None else "unknown",
        "durable": True,
        "catalog_count": int(catalog_count),
        "vton_provider": get_vton_provider(),
        "palette_notice": PALETTE_REVIEW_NOTICE,
    }


@app.get("/palettes")
def get_palettes():
    return {
        "draft": True,
        "notice": PALETTE_REVIEW_NOTICE,
        "season_palettes": SEASON_PALETTES,
        "season_map": {f"{k[0]}|{k[1]}": v for k, v in SEASON_MAP.items()},
    }


@app.get("/catalog")
def list_catalog(
    category: GarmentCategory | None = None,
    occasion: Occasion | None = None,
    db: Session = Depends(get_db),
):
    rows = db.scalars(select(GarmentORM).where(GarmentORM.active.is_(True)).order_by(GarmentORM.sku)).all()
    items = []
    for row in rows:
        schema = row.to_schema()
        if category is not None and schema.category != category:
            continue
        if occasion is not None and occasion not in schema.occasions:
            continue
        data = schema.model_dump(mode="json")
        data["source"] = row.source
        data["attribute_notes"] = row.attribute_notes
        items.append(data)
    return {"count": len(items), "items": items}


@app.post("/catalog/import-myntra-csv")
async def import_myntra_csv(
    styles_csv: UploadFile = File(...),
    images_csv: UploadFile | None = File(default=None),
    limit: int = Query(default=200, ge=1, le=2000),
    db: Session = Depends(get_db),
):
    """Import real apparel records from Myntra Fashion Product Dataset (styles.csv + optional images.csv)."""
    styles_raw = await styles_csv.read()
    if not styles_raw:
        raise HTTPException(422, "styles.csv must be non-empty")
    images_map: dict[str, str] = {}
    if images_csv is not None:
        images_raw = await images_csv.read()
        if images_raw:
            images_map = parse_images_csv(images_raw.decode("utf-8-sig", errors="replace"))
    records, report = load_myntra_styles_csv(
        styles_raw.decode("utf-8-sig", errors="replace"),
        images_map=images_map,
        limit=limit,
    )
    db_stats = persist_myntra_records(db, records) if records else {"inserted": 0, "updated": 0}
    return {"report": report.to_dict(), "db": db_stats}


@app.post("/consent")
def consent(payload: ConsentRequest, db: Session = Depends(get_db)):
    body_type_val = None
    body_conf = None
    if payload.measurements.chest_cm is not None:
        bt = classify_measurements(payload.measurements)
        body_type_val = bt.body_type.value
        body_conf = bt.confidence

    derived_seasons = seasons_for_selection(
        undertone=payload.undertone_override.value if payload.undertone_override else None,
        depth=payload.depth_override.value if payload.depth_override else None,
        season_override=payload.season_override.value if payload.season_override else None,
    )

    profile = UserProfileORM(
        age_18_or_over_confirmed=payload.age_18_or_over_confirmed,
        consent_version=payload.consent_version,
        consented_at=payload.consented_at,
        preferred_occasions=sorted(o.value for o in payload.preferred_occasions),
        preferred_colors=list(payload.preferred_colors),
        chest_cm=payload.measurements.chest_cm,
        waist_cm=payload.measurements.waist_cm,
        hips_cm=payload.measurements.hips_cm,
        body_type=body_type_val,
        body_type_confidence=body_conf,
        body_type_override=payload.body_type_override.value if payload.body_type_override else None,
        undertone_override=payload.undertone_override.value if payload.undertone_override else None,
        depth_override=payload.depth_override.value if payload.depth_override else None,
        season_override=payload.season_override.value if payload.season_override else None,
        skin_seasons=[[s, w] for s, w in derived_seasons] if derived_seasons else None,
        face_shape_override=payload.face_shape_override.value if payload.face_shape_override else None,
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return {
        "user_id": str(profile.id),
        "consent_recorded": True,
        "durable": True,
        "consent_version": profile.consent_version,
        "consented_at": profile.consented_at.isoformat(),
    }


@app.get("/me/{user_id}")
def get_me(user_id: UUID, db: Session = Depends(get_db)):
    profile = db.get(UserProfileORM, user_id)
    if profile is None:
        raise HTTPException(404, "Consent/profile not found")
    return _serialize_profile(db, profile)


@app.patch("/me/{user_id}/preferences")
def update_preferences(user_id: UUID, payload: ProfilePreferencesUpdate, db: Session = Depends(get_db)):
    profile = db.get(UserProfileORM, user_id)
    if profile is None:
        raise HTTPException(404, "Consent/profile not found")

    if payload.preferred_occasions is not None:
        profile.preferred_occasions = sorted(o.value for o in payload.preferred_occasions)
    if payload.preferred_colors is not None:
        normalized_colors = UserProfileCreate.normalize_colors(payload.preferred_colors)
        profile.preferred_colors = normalized_colors
    if payload.measurements is not None:
        profile.chest_cm = payload.measurements.chest_cm
        profile.waist_cm = payload.measurements.waist_cm
        profile.hips_cm = payload.measurements.hips_cm
        if payload.measurements.chest_cm is not None:
            bt = classify_measurements(payload.measurements)
            profile.body_type = bt.body_type.value
            profile.body_type_confidence = bt.confidence
        else:
            profile.body_type = None
            profile.body_type_confidence = None

    if payload.clear_skin_overrides:
        profile.undertone_override = None
        profile.depth_override = None
        profile.season_override = None
    if payload.undertone_override is not None:
        profile.undertone_override = payload.undertone_override.value
    if payload.depth_override is not None:
        profile.depth_override = payload.depth_override.value
    if payload.season_override is not None:
        profile.season_override = payload.season_override.value
    if payload.skin_confirmed is not None:
        profile.skin_confirmed = payload.skin_confirmed
    if payload.palette_enabled is not None:
        profile.palette_enabled = payload.palette_enabled

    if payload.clear_body_type_override:
        profile.body_type_override = None
    if payload.body_type_override is not None:
        profile.body_type_override = payload.body_type_override.value
    if payload.body_type_confirmed is not None:
        profile.body_type_confirmed = payload.body_type_confirmed
    if payload.body_shape_enabled is not None:
        profile.body_shape_enabled = payload.body_shape_enabled

    if payload.clear_face_shape_override:
        profile.face_shape_override = None
    if payload.face_shape_override is not None:
        profile.face_shape_override = payload.face_shape_override.value
    if payload.face_shape_enabled is not None:
        profile.face_shape_enabled = payload.face_shape_enabled

    profile.updated_at = utc_now()
    db.commit()
    db.refresh(profile)
    return _serialize_profile(db, profile)


@app.post("/analyze-skin")
async def analyze_skin(
    image: UploadFile = File(...),
    user_id: UUID | None = Query(default=None),
    db: Session = Depends(get_db),
):
    profile = None
    if user_id is not None:
        profile = db.get(UserProfileORM, user_id)
        if profile is None:
            raise HTTPException(404, "Consent/profile not found")

    raw = await image.read()
    if not raw or len(raw) > 12 * 1024 * 1024:
        raise HTTPException(413, "Image must be non-empty and at most 12 MB")
    arr = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
    del raw
    if arr is None:
        raise HTTPException(422, "Could not decode image")
    try:
        res = analyze(arr)
    finally:
        del arr

    if profile is not None and res.ok:
        profile.skin_undertone = res.undertone
        profile.skin_depth = res.depth
        profile.skin_seasons = [[s, float(w)] for s, w in res.seasons]
        profile.skin_confidence = res.confidence
        profile.skin_confirmed = False
        profile.face_shape = res.face_shape
        profile.face_shape_confidence = res.face_shape_confidence
        profile.face_ratios = res.face_ratios
        profile.updated_at = utc_now()
        db.commit()

    out = res.to_dict()
    out["photo_retained"] = False
    out["manual_fallback_available"] = True
    out["palette_notice"] = PALETTE_REVIEW_NOTICE
    return out


@app.post("/body-type")
def body_type(
    measurements: MeasurementInput,
    user_id: UUID | None = Query(default=None),
    db: Session = Depends(get_db),
):
    profile = None
    if user_id is not None:
        profile = db.get(UserProfileORM, user_id)
        if profile is None:
            raise HTTPException(404, "Consent/profile not found")

    try:
        result = classify_measurements(measurements)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e

    if profile is not None:
        profile.chest_cm = measurements.chest_cm
        profile.waist_cm = measurements.waist_cm
        profile.hips_cm = measurements.hips_cm
        profile.body_type = result.body_type.value
        profile.body_type_confidence = result.confidence
        profile.body_type_confirmed = False
        profile.updated_at = utc_now()
        db.commit()

    return {
        "body_type": result.body_type.value,
        "confidence": result.confidence,
        "explanation": result.explanation,
        "user_confirmed": result.user_confirmed,
    }


@app.post("/recommendations")
def recommendations(request: RecommendationRequest, db: Session = Depends(get_db)):
    if request.seasons:
        for season, weight in request.seasons:
            if season not in SEASON_PALETTES or not 0 <= weight <= 1:
                raise HTTPException(422, "Invalid season candidate")

    seasons = request.seasons
    body_type_val = request.body_type
    face_shape_val = request.face_shape
    taste_vector: dict[str, float] = {}

    if request.user_id is not None:
        profile = db.get(UserProfileORM, request.user_id)
        if profile is None:
            raise HTTPException(404, "Consent/profile not found")
        taste_vector = _load_taste_vector(db, profile.id)

        palette_on = profile.palette_enabled if request.use_palette is None else request.use_palette
        if not palette_on:
            seasons = None
        elif seasons is None:
            seasons = _resolve_profile_seasons(profile)

        body_on = profile.body_shape_enabled if request.use_body_shape is None else request.use_body_shape
        if not body_on:
            body_type_val = None
        elif body_type_val is None:
            raw_bt = profile.body_type_override or profile.body_type
            body_type_val = BodyType(raw_bt) if raw_bt else None

        face_on = profile.face_shape_enabled if request.use_face_shape is None else request.use_face_shape
        if not face_on:
            face_shape_val = None
        elif face_shape_val is None:
            raw_fs = profile.face_shape_override or profile.face_shape
            face_shape_val = FaceShape(raw_fs) if raw_fs else None
    else:
        if request.use_palette is False:
            seasons = None
        if request.use_body_shape is False:
            body_type_val = None
        if request.use_face_shape is False:
            face_shape_val = None

    catalog = [row.to_schema() for row in db.scalars(select(GarmentORM)).all()]
    conditions = resolve_weather(request.weather_city) if request.weather_city else None
    if conditions:
        catalog = [g for g in catalog if weather_allows(g, conditions)]
    try:
        ranked = rank_garments(
            catalog,
            target_category=request.target_category,
            filter_mode=request.filter_mode,
            occasion=request.occasion,
            seasons=seasons,
            body_type=body_type_val,
            face_shape=face_shape_val,
            taste_vector=taste_vector,
            limit=request.limit,
        )
    except ValueError as e:
        raise HTTPException(422, str(e)) from e

    if conditions:
        for result in ranked:
            result.explanation.append(
                f"Weather filter applied for {conditions.location} ({conditions.temperature_c:.1f}°C); "
                + ("fabric weight unknown" if result.garment.fabric_weight_gsm is None else "fabric weight checked")
            )

    return [r.model_dump(mode="json") for r in ranked]


@app.post("/feedback")
def feedback(payload: Feedback, db: Session = Depends(get_db)):
    profile = db.get(UserProfileORM, payload.user_id)
    if profile is None:
        raise HTTPException(404, "Consent/profile not found")
    garment_orm = db.get(GarmentORM, payload.garment_id)
    if garment_orm is None:
        raise HTTPException(404, "Unknown garment")

    garment = garment_orm.to_schema()
    current_vector = _load_taste_vector(db, payload.user_id)
    updated_vector = update_taste_vector(current_vector, payload.feedback, garment)

    existing_rows = {
        row.feature_key: row
        for row in db.scalars(
            select(TastePreferenceORM).where(TastePreferenceORM.user_id == payload.user_id)
        ).all()
    }
    for key, val in updated_vector.items():
        if key in existing_rows:
            existing_rows[key].weight = val
            existing_rows[key].updated_at = utc_now()
        else:
            db.add(TastePreferenceORM(user_id=payload.user_id, feature_key=key, weight=val))

    db.add(
        FeedbackEventORM(
            user_id=payload.user_id,
            garment_id=payload.garment_id,
            feedback_type=payload.feedback.value,
            created_at=payload.created_at,
        )
    )
    db.commit()
    return {"stored": True, "durable": True, "taste_vector": updated_vector}


def _delete_user_impl(user_id: UUID, db: Session) -> dict:
    profile = db.get(UserProfileORM, user_id)
    if profile is None:
        return {"deleted": False, "user_id": str(user_id)}
    db.execute(delete(FeedbackEventORM).where(FeedbackEventORM.user_id == user_id))
    db.execute(delete(TastePreferenceORM).where(TastePreferenceORM.user_id == user_id))
    db.delete(profile)
    db.commit()
    return {"deleted": True, "user_id": str(user_id)}


@app.delete("/me/{user_id}")
def delete_user(user_id: UUID, db: Session = Depends(get_db)):
    return _delete_user_impl(user_id, db)


@app.delete("/me")
def delete_me(user_id: UUID = Query(...), db: Session = Depends(get_db)):
    return _delete_user_impl(user_id, db)


@app.post("/tryon")
def tryon(request: TryOnRequest, db: Session = Depends(get_db)):
    garment_orm = db.get(GarmentORM, request.garment_id)
    if garment_orm is None:
        raise HTTPException(404, "Unknown garment")
    garment = garment_orm.to_schema()
    try:
        return run_tryon(
            garment,
            user_id=request.user_id,
            person_image_base64=request.person_image_base64,
            angles=request.angles,
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except VtonConfigurationError as exc:
        raise HTTPException(503, str(exc)) from exc
    except VtonUpstreamError as exc:
        raise HTTPException(502, str(exc)) from exc
