import pytest
from pydantic import ValidationError

from body_type import classify_measurements
from catalog_seed import seed_catalog
from feedback import update_taste_vector
from schemas import (
    BodyType,
    FaceShape,
    FeedbackType,
    GarmentCategory,
    MeasurementInput,
    Occasion,
    UserProfileCreate,
    categories_compatible,
)
from scoring import rank_garments


def test_measurements_required_together():
    with pytest.raises(ValidationError):
        MeasurementInput(chest_cm=90, waist_cm=70)


def test_body_type_suggestions():
    m = MeasurementInput(chest_cm=92, waist_cm=68, hips_cm=94)
    assert classify_measurements(m).body_type == BodyType.HOURGLASS


def test_age_confirmation_required():
    with pytest.raises(ValidationError):
        UserProfileCreate(
            consent_version="v1",
            consented_at="2026-12-18T12:00:00Z",
            age_18_or_over_confirmed=False,
        )


def test_curated_catalog_size_and_categories():
    catalog = seed_catalog()
    assert 30 <= len(catalog) <= 50
    cats = {g.category for g in catalog}
    assert cats == {
        GarmentCategory.TOP,
        GarmentCategory.BOTTOM,
        GarmentCategory.DRESS,
        GarmentCategory.OUTERWEAR,
    }


def test_category_filter_and_occasion():
    catalog = seed_catalog()
    result = rank_garments(
        catalog,
        target_category=GarmentCategory.TOP,
        occasion=Occasion.WORK,
        limit=50,
    )
    assert result
    assert all(categories_compatible(r.garment.category, GarmentCategory.TOP) for r in result)
    assert {r.garment.category for r in result} == {GarmentCategory.BOTTOM, GarmentCategory.OUTERWEAR}
    assert all(Occasion.WORK in r.garment.occasions for r in result)


def test_exact_category_filter_and_inactive_hard_filter():
    catalog = seed_catalog()
    inactive_top = catalog[0].model_copy(update={"active": False})
    modified = [inactive_top] + catalog[1:]
    result = rank_garments(
        modified,
        target_category=GarmentCategory.TOP,
        filter_mode="exact",
        occasion=Occasion.CASUAL,
        limit=50,
    )
    assert result
    assert all(r.garment.category == GarmentCategory.TOP for r in result)
    assert all(r.garment.id != inactive_top.id for r in result)
    assert all(Occasion.CASUAL in r.garment.occasions for r in result)


def test_category_compatibility_matrix():
    assert categories_compatible(GarmentCategory.BOTTOM, GarmentCategory.TOP)
    assert categories_compatible(GarmentCategory.OUTERWEAR, GarmentCategory.TOP)
    assert not categories_compatible(GarmentCategory.TOP, GarmentCategory.TOP)
    assert not categories_compatible(GarmentCategory.DRESS, GarmentCategory.TOP)
    assert categories_compatible(GarmentCategory.OUTERWEAR, GarmentCategory.DRESS)
    assert not categories_compatible(GarmentCategory.BOTTOM, GarmentCategory.DRESS)


def test_bad_fit_only_updates_fit_vector_and_is_clamped():
    garment = seed_catalog()[0]
    updated = {}
    for _ in range(15):
        updated = update_taste_vector(updated, FeedbackType.BAD_FIT, garment)
    assert list(updated) == [f"body_fit:{garment.silhouette.value}"]
    assert updated[f"body_fit:{garment.silhouette.value}"] == -1.0


def test_love_it_clamping_and_bottom_skips_not_applicable_neckline():
    catalog = seed_catalog()
    bottom = next(g for g in catalog if g.category == GarmentCategory.BOTTOM)
    vec = {}
    for _ in range(15):
        vec = update_taste_vector(vec, FeedbackType.LOVE_IT, bottom)
    assert f"neckline:not_applicable" not in vec
    assert vec[f"color:{bottom.color_hex}"] == 1.0
    assert vec[f"silhouette:{bottom.silhouette.value}"] == 1.0


def test_bad_fit_does_not_penalize_personal_taste_and_explanations_match_components():
    catalog = seed_catalog()
    target_top = next(g for g in catalog if g.category == GarmentCategory.TOP)
    vec = update_taste_vector({}, FeedbackType.LOVE_IT, target_top)
    vec = update_taste_vector(vec, FeedbackType.BAD_FIT, target_top)

    ranked = rank_garments(
        [target_top],
        target_category=GarmentCategory.TOP,
        filter_mode="exact",
        occasion=Occasion.CASUAL,
        seasons=None,
        body_type=None,
        face_shape=None,
        taste_vector=vec,
    )
    assert len(ranked) == 1
    res = ranked[0]
    assert res.components.color is None
    assert res.components.face_neckline is None
    assert res.components.personal_taste is not None and res.components.personal_taste > 0.5
    assert res.components.body_fit is not None and res.components.body_fit < 0.7
    joined = " | ".join(res.explanation)
    assert "Palette match" not in joined
    assert "Neckline suggestion" not in joined
    assert "Available for casual" in joined
    assert "Matches your style feedback" in joined


def test_weight_renormalization_and_determinism():
    catalog = seed_catalog()
    r1 = rank_garments(
        catalog,
        target_category=GarmentCategory.TOP,
        filter_mode="exact",
        occasion=Occasion.WORK,
        seasons=[("Winter", 1.0)],
        body_type=BodyType.HOURGLASS,
        face_shape=FaceShape.ROUND,
        limit=10,
    )
    r2 = rank_garments(
        catalog,
        target_category=GarmentCategory.TOP,
        filter_mode="exact",
        occasion=Occasion.WORK,
        seasons=[("Winter", 1.0)],
        body_type=BodyType.HOURGLASS,
        face_shape=FaceShape.ROUND,
        limit=10,
    )
    assert [x.model_dump() for x in r1] == [x.model_dump() for x in r2]

    # Single active component (occasion only) renormalizes weight to 1.0 -> score == 1.0
    occ_only = rank_garments(
        catalog,
        target_category=GarmentCategory.DRESS,
        filter_mode="exact",
        occasion=Occasion.FESTIVE,
        limit=5,
    )
    assert occ_only
    assert all(x.score == 1.0 for x in occ_only)
    assert all(len(x.explanation) == 1 for x in occ_only)


def test_store_links_generation_with_and_without_direct_url():
    from store_links import build_store_links

    garment = seed_catalog()[0]
    links = build_store_links(garment)
    assert links["myntra"].startswith("https://www.myntra.com/")
    assert "ajio.com/search" in links["ajio"]
    assert "flipkart.com/search" in links["flipkart"]
    assert "direct" not in links

    with_direct = garment.model_copy(update={"product_url": "https://store.example/item/1"})
    links2 = build_store_links(with_direct)
    assert links2["direct"] == "https://store.example/item/1"
