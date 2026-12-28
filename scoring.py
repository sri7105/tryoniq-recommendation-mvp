"""Deterministic category/occasion filtering and explainable component ranking."""
from typing import Literal

import config as C
from schemas import (
    BodyType,
    FaceShape,
    Garment,
    GarmentCategory,
    Neckline,
    Occasion,
    RecommendationResult,
    ScoreComponents,
    categories_compatible,
)
from skin_analysis import color_score
from store_links import build_store_links


def compute_body_fit_score(
    garment: Garment,
    body_type: BodyType | None,
    taste_vector: dict[str, float] | None = None,
) -> float | None:
    """Optional shape-group silhouette suggestion + separate bad-fit signal."""
    taste_vector = taste_vector or {}
    fit_key = f"body_fit:{garment.silhouette.value}"
    has_fit_signal = fit_key in taste_vector
    if body_type is None and not has_fit_signal:
        return None
    base = (
        C.BODY_TYPE_SILHOUETTE_SCORES.get(body_type.value, {}).get(
            garment.silhouette.value, C.BODY_FIT_DEFAULT
        )
        if body_type is not None
        else 0.70
    )
    fit_nudge = C.FIT_FEEDBACK_SCALE * taste_vector.get(fit_key, 0.0)
    return round(max(0.0, min(1.0, base + fit_nudge)), 4)


def compute_face_neckline_score(garment: Garment, face_shape: FaceShape | None) -> float | None:
    """Optional face-shape/neckline suggestion; returns None when inapplicable."""
    if face_shape is None or garment.neckline == Neckline.NOT_APPLICABLE:
        return None
    val = C.FACE_SHAPE_NECKLINE_SCORES.get(face_shape.value, {}).get(
        garment.neckline.value, C.FACE_NECKLINE_DEFAULT
    )
    return round(max(0.0, min(1.0, val)), 4)


def compute_personal_taste_score(
    garment: Garment,
    taste_vector: dict[str, float] | None = None,
) -> float | None:
    """Compute personal style score from color/silhouette/neckline feedback only (never bad_fit)."""
    if not taste_vector:
        return None
    keys = [f"color:{garment.color_hex}", f"silhouette:{garment.silhouette.value}"]
    if garment.neckline != Neckline.NOT_APPLICABLE:
        keys.append(f"neckline:{garment.neckline.value}")
    present = [taste_vector[k] for k in keys if k in taste_vector]
    if not present:
        return None
    mean_weight = sum(present) / len(present)
    return round(max(0.0, min(1.0, 0.5 + 0.5 * mean_weight)), 4)


def rank_garments(
    catalog: list[Garment],
    *,
    target_category: GarmentCategory,
    filter_mode: Literal["compatible", "exact"] = "compatible",
    occasion: Occasion | None = None,
    seasons=None,
    body_type: BodyType | None = None,
    face_shape: FaceShape | None = None,
    taste_vector: dict[str, float] | None = None,
    body_fit_scores=None,
    face_neckline_scores=None,
    taste_scores=None,
    limit: int = 10,
) -> list[RecommendationResult]:
    """Rank garments deterministically. Active, category, and occasion are hard filters."""
    body_fit_scores = body_fit_scores or {}
    face_neckline_scores = face_neckline_scores or {}
    taste_scores = taste_scores or {}
    taste_vector = taste_vector or {}
    rows: list[RecommendationResult] = []

    for g in catalog:
        if not g.active:
            continue
        if filter_mode == "exact":
            if g.category != target_category:
                continue
        elif not categories_compatible(g.category, target_category):
            continue
        if occasion is not None and occasion not in g.occasions:
            continue

        best_season = None
        color_val = None
        if seasons:
            color_val, best_season = color_score(g.color_hex, seasons)

        body_val = (
            body_fit_scores[g.id]
            if g.id in body_fit_scores
            else compute_body_fit_score(g, body_type, taste_vector)
        )
        face_val = (
            face_neckline_scores[g.id]
            if g.id in face_neckline_scores
            else compute_face_neckline_score(g, face_shape)
        )
        taste_val = (
            taste_scores[g.id]
            if g.id in taste_scores
            else compute_personal_taste_score(g, taste_vector)
        )

        parts = {
            "color": color_val,
            "body_fit": body_val,
            "face_neckline": face_val,
            "occasion": 1.0 if occasion is not None else None,
            "personal_taste": taste_val,
        }
        available = [(C.SCORE_WEIGHTS[k], v) for k, v in parts.items() if v is not None]
        if not available:
            raise ValueError(
                "At least one active signal (occasion, seasonal palette, body shape, "
                "face shape, or feedback) is required to score recommendations"
            )
        denom = sum(w for w, _ in available)
        score = sum(w * v for w, v in available) / denom

        reasons = []
        if parts["color"] is not None:
            season_note = f"{best_season} palette" if best_season else "selected palette"
            reasons.append(f"Palette match ({season_note}, {parts['color']:.2f})")
        if parts["body_fit"] is not None:
            reasons.append(f"Shape-group silhouette suggestion ({g.silhouette.value}, {parts['body_fit']:.2f})")
        if parts["face_neckline"] is not None:
            reasons.append(
                f"Neckline suggestion ({g.neckline.value.replace('_', ' ')}, {parts['face_neckline']:.2f})"
            )
        if parts["occasion"] is not None and occasion is not None:
            reasons.append(f"Available for {occasion.value}")
        if parts["personal_taste"] is not None:
            reasons.append(f"Matches your style feedback ({parts['personal_taste']:.2f})")

        rows.append(
            RecommendationResult(
                garment=g,
                score=round(score, 4),
                components=ScoreComponents(**parts),
                explanation=reasons,
                store_links=build_store_links(g),
            )
        )

    return sorted(rows, key=lambda x: (-x.score, x.garment.sku, str(x.garment.id)))[: max(0, limit)]
