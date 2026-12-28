from pathlib import Path
from uuid import uuid4

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

import app as app_module
from weather import Weather
from database import create_db_engine
from init_db import ensure_schema, seed_database_catalog
from models import FeedbackEventORM, TastePreferenceORM, UserProfileORM


@pytest.fixture()
def client(tmp_path: Path, monkeypatch):
    db_path = tmp_path / "api_test.db"
    test_engine = create_db_engine(f"sqlite:///{db_path}")
    TestingSessionLocal = sessionmaker(
        bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    ensure_schema(test_engine)
    with TestingSessionLocal() as db:
        seed_database_catalog(db)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    monkeypatch.setattr(app_module, "engine", test_engine)
    app_module.app.dependency_overrides[app_module.get_db] = override_get_db
    app_module.app.state.test_session_factory = TestingSessionLocal

    with TestClient(app_module.app) as c:
        yield c

    app_module.app.dependency_overrides.clear()
    test_engine.dispose()


def test_health_palettes_and_catalog(client: TestClient):
    h = client.get("/health")
    assert h.status_code == 200
    body = h.json()
    assert body["status"] == "ok"
    assert body["durable"] is True
    assert body["catalog_count"] == 36

    pal = client.get("/palettes")
    assert pal.status_code == 200
    assert pal.json()["draft"] is True
    assert set(pal.json()["season_palettes"]) == {"Spring", "Summer", "Autumn", "Winter"}

    cat = client.get("/catalog", params={"category": "top"})
    assert cat.status_code == 200
    assert cat.json()["count"] == 10


def test_optional_weather_filter(client: TestClient, monkeypatch):
    monkeypatch.setattr(app_module, "get_city_weather", lambda city: Weather(city, 35, 0))
    response = client.get("/weather", params={"city": "Palakkad"})
    assert response.status_code == 200
    assert response.json()["temperature_c"] == 35
    ranked = client.post("/recommendations", json={
        "target_category": "top", "filter_mode": "exact", "occasion": "casual",
        "weather_city": "Palakkad",
    })
    assert ranked.status_code == 200
    assert all(r["garment"]["fabric_weight_gsm"] is None or
               r["garment"]["fabric_weight_gsm"] <= 220 for r in ranked.json())


def test_consent_age_gate_and_full_user_flow_with_delete(client: TestClient):
    # Under-18 rejected
    bad_consent = client.post(
        "/consent",
        json={
            "age_18_or_over_confirmed": False,
            "consent_version": "mvp-v1",
            "consented_at": "2026-12-18T12:00:00Z",
        },
    )
    assert bad_consent.status_code == 422

    # Valid consent persisted
    consent_res = client.post(
        "/consent",
        json={
            "age_18_or_over_confirmed": True,
            "consent_version": "mvp-v1",
            "consented_at": "2026-12-18T12:00:00Z",
            "preferred_occasions": ["work", "casual"],
        },
    )
    assert consent_res.status_code == 200
    user_id = consent_res.json()["user_id"]
    assert consent_res.json()["durable"] is True

    # Body type persisted when user_id provided
    bt = client.post(
        "/body-type",
        params={"user_id": user_id},
        json={"chest_cm": 92, "waist_cm": 68, "hips_cm": 94},
    )
    assert bt.status_code == 200
    assert bt.json()["body_type"] == "Hourglass"

    # Skin upload in memory: blank gray image -> no face detected, manual fallback preserved
    blank = np.full((300, 300, 3), 128, dtype=np.uint8)
    ok_enc, encoded = cv2.imencode(".png", blank)
    assert ok_enc
    skin_res = client.post(
        "/analyze-skin",
        params={"user_id": user_id},
        files={"image": ("blank.png", encoded.tobytes(), "image/png")},
    )
    assert skin_res.status_code == 200
    skin_body = skin_res.json()
    assert skin_body["ok"] is False
    assert skin_body["photo_retained"] is False
    assert skin_body["manual_fallback_available"] is True

    # User overrides manual undertone/depth + face shape and confirms
    pref_res = client.patch(
        f"/me/{user_id}/preferences",
        json={
            "undertone_override": "Warm",
            "depth_override": "Deep",
            "skin_confirmed": True,
            "body_type_confirmed": True,
            "face_shape_override": "Round",
        },
    )
    assert pref_res.status_code == 200
    pref = pref_res.json()
    assert pref["skin"]["effective_seasons"][0][0] == "Autumn"
    assert pref["body"]["effective_body_type"] == "Hourglass"
    assert pref["face_shape"]["effective_face_shape"] == "Round"

    # Recommendations with all components active
    rec_res = client.post(
        "/recommendations",
        json={
            "user_id": user_id,
            "target_category": "top",
            "filter_mode": "exact",
            "occasion": "work",
            "limit": 5,
        },
    )
    assert rec_res.status_code == 200
    recs = rec_res.json()
    assert recs
    top_item = recs[0]
    assert top_item["garment"]["category"] == "top"
    assert top_item["components"]["color"] is not None
    assert top_item["components"]["body_fit"] is not None
    assert top_item["components"]["face_neckline"] is not None
    assert top_item["components"]["occasion"] == 1.0
    assert top_item["store_links"]["myntra"].startswith("https://www.myntra.com/")
    assert "ajio.com/search" in top_item["store_links"]["ajio"]

    # Turn off palette and body shape suggestions -> only occasion + face_neckline contribute
    toggle_res = client.patch(
        f"/me/{user_id}/preferences",
        json={"palette_enabled": False, "body_shape_enabled": False},
    )
    assert toggle_res.status_code == 200
    rec_off = client.post(
        "/recommendations",
        json={
            "user_id": user_id,
            "target_category": "top",
            "filter_mode": "exact",
            "occasion": "work",
        },
    )
    assert rec_off.status_code == 200
    first_off = rec_off.json()[0]
    assert first_off["components"]["color"] is None
    assert first_off["components"]["body_fit"] is None
    assert all("Palette match" not in line for line in first_off["explanation"])
    assert all("Shape-group" not in line for line in first_off["explanation"])

    # Submit feedback: LOVE_IT and BAD_FIT
    garment_id = top_item["garment"]["id"]
    fb1 = client.post(
        "/feedback",
        json={"user_id": user_id, "garment_id": garment_id, "feedback": "love_it"},
    )
    assert fb1.status_code == 200
    assert fb1.json()["durable"] is True

    fb2 = client.post(
        "/feedback",
        json={"user_id": user_id, "garment_id": garment_id, "feedback": "bad_fit"},
    )
    assert fb2.status_code == 200
    taste_vec = fb2.json()["taste_vector"]
    assert f"color:{top_item['garment']['color_hex']}" in taste_vec
    assert f"body_fit:{top_item['garment']['silhouette']}" in taste_vec

    # Mock 360 try-on
    tryon_res = client.post("/tryon", json={"garment_id": garment_id, "user_id": user_id})
    assert tryon_res.status_code == 200
    tryon_body = tryon_res.json()
    assert tryon_body["status"] == "mock"
    assert tryon_body["provider"] == "mock"
    assert tryon_body["image_url"] is None
    assert tryon_body["frames_360"] == []
    assert tryon_body["angles_deg"] == [0, 45, 90, 135, 180, 225, 270, 315]

    # DELETE /me/{user_id} deletes profile, taste preferences, and feedback events
    del_res = client.delete(f"/me/{user_id}")
    assert del_res.status_code == 200
    assert del_res.json()["deleted"] is True

    assert client.get(f"/me/{user_id}").status_code == 404
    SessionFactory = app_module.app.state.test_session_factory
    with SessionFactory() as db:
        uid = app_module.UUID(user_id)
        assert db.get(UserProfileORM, uid) is None
        assert db.scalars(select(TastePreferenceORM).where(TastePreferenceORM.user_id == uid)).all() == []
        assert db.scalars(select(FeedbackEventORM).where(FeedbackEventORM.user_id == uid)).all() == []


def test_delete_me_query_alias_and_zero_signal_422(client: TestClient):
    consent_res = client.post(
        "/consent",
        json={
            "age_18_or_over_confirmed": True,
            "consent_version": "mvp-v1",
            "consented_at": "2026-12-18T12:00:00Z",
        },
    )
    uid = consent_res.json()["user_id"]

    # Zero scoring signals -> clean 422 instead of 500
    rec_res = client.post(
        "/recommendations",
        json={"user_id": uid, "target_category": "top", "filter_mode": "exact"},
    )
    assert rec_res.status_code == 422

    # DELETE /me?user_id=... also deletes user
    del_res = client.delete("/me", params={"user_id": uid})
    assert del_res.status_code == 200
    assert del_res.json()["deleted"] is True
    assert client.delete("/me", params={"user_id": str(uuid4())}).json()["deleted"] is False


def test_vton360_adapter_configuration_and_mocked_upstream(client: TestClient, monkeypatch):
    import httpx
    import vton_client

    cat = client.get("/catalog").json()
    garment_id = cat["items"][0]["id"]

    # Missing VTON360_API_URL -> 503
    monkeypatch.setenv("VTON_PROVIDER", "vton360")
    monkeypatch.delenv("VTON360_API_URL", raising=False)
    res_missing = client.post("/tryon", json={"garment_id": garment_id})
    assert res_missing.status_code == 503

    # Mocked upstream VTON360 HTTP worker returning 4 angle frames
    monkeypatch.setenv("VTON360_API_URL", "http://vton360.local")
    monkeypatch.setenv("VTON360_API_KEY", "test-secret-token")

    def fake_handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/tryon"
        assert request.headers.get("Authorization") == "Bearer test-secret-token"
        return httpx.Response(
            200,
            json={
                "status": "ready",
                "frames_360": [
                    "https://cdn.example/0.png",
                    "https://cdn.example/90.png",
                    "https://cdn.example/180.png",
                    "https://cdn.example/270.png",
                ],
                "angles_deg": [0, 90, 180, 270],
            },
        )

    transport = httpx.MockTransport(fake_handler)
    orig_client = vton_client.httpx.Client
    monkeypatch.setattr(
        vton_client.httpx,
        "Client",
        lambda **kwargs: orig_client(transport=transport, **{k: v for k, v in kwargs.items() if k != "transport"}),
    )

    res_live = client.post("/tryon", json={"garment_id": garment_id, "angles": 4})
    assert res_live.status_code == 200
    body = res_live.json()
    assert body["status"] == "ready"
    assert body["provider"] == "vton360"
    assert body["image_url"] == "https://cdn.example/0.png"
    assert len(body["frames_360"]) == 4
