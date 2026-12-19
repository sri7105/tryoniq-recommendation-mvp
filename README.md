# TryOnIQ User-Centric Recommendation MVP

Demo-ready MVP for TryOnIQ's explainable style recommendation layer. It combines
consent-gated user sessions, in-memory skin-tone and draft seasonal-palette
suggestions, optional measurement-based body-shape and face-shape suggestions,
a curated 36-item demo catalog (plus a Fashionpedia CSV/JSON loader),
deterministic component-weighted ranking, separate style vs. bad-fit feedback,
durable relational persistence, and a React demo frontend.

## Local Setup

### 1. Python Backend (Python 3.12 recommended)

The pinned `mediapipe==0.10.21` / `numpy<2` dependencies require Python 3.11 or
3.12 (not Python 3.14).

```powershell
# Create and activate a Python 3.12 virtual environment (example path on Windows):
C:\Users\srira\AppData\Local\Python\pythoncore-3.12-64\python.exe -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. Database Configuration (PostgreSQL or Local SQLite Demo Fallback)

- **PostgreSQL (recommended for persistence beyond local demo):**
  1. Start PostgreSQL (for example with `docker compose up -d` using `docker-compose.yml`).
  2. Set `DATABASE_URL` (see `.env.example`):
     ```powershell
     $env:DATABASE_URL="postgresql+psycopg://tryoniq:tryoniq_dev_password@localhost:5432/tryoniq"
     ```
  3. Initialize tables and seed the curated 36-item catalog (or apply
     `migrations/001_initial_postgresql.sql`):
     ```powershell
     .\.venv\Scripts\python.exe init_db.py
     ```
- **SQLite demo fallback:** If `DATABASE_URL` is unset, `database.py` defaults to
  `sqlite:///./tryoniq_demo.db` with `PRAGMA foreign_keys=ON` so schema creation,
  cascading deletion, and local demos work without a running PostgreSQL server.
  Check `GET /health` to verify `database_dialect` (`postgresql` vs `sqlite`).

### 3. Run the Backend API

```powershell
.\.venv\Scripts\python.exe -m uvicorn app:app --reload --port 8000
```

Interactive OpenAPI docs are available at `http://127.0.0.1:8000/docs`.

### 4. Run the React Demo Frontend

```powershell
cd frontend
npm install
npm run dev
```

Vite serves the demo at `http://localhost:5173` and proxies `/api/*` requests to
`http://127.0.0.1:8000`. To build a production bundle, run `npm run build` inside
`frontend/`.

## Curated Demo Catalog & Fashionpedia Loader

- `catalog_seed.py` provides **36 illustrative demo garments** (`top`, `bottom`,
  `dress`, `outerwear`) with deterministic UUID5 IDs derived from SKU. They are
  manually authored examples, not reviewed retail products.
- `catalog_loader.py` imports user-supplied Fashionpedia CSV or JSON files
  (including COCO-style `images`/`annotations`/`categories`/`attributes` JSON):
  ```powershell
  .\.venv\Scripts\python.exe catalog_loader.py path\to\fashionpedia.json --manual-tags path\to\tags.json --persist
  ```
  - Garment parts and non-garment categories (e.g. `pocket`, `sleeve`, `shoe`)
    are skipped and reported under `incompatible_categories`.
  - Fashionpedia does **not** include `occasions`, `color_hex`, or
    `fabric_weight_gsm`. By default (`allow_estimated_defaults=False`), rows
    missing required `color_hex`, `occasions`, or `silhouette` are skipped and
    listed in the audit report rather than fabricated. Pass
    `--allow-estimated-defaults` only if you want clearly marked fallback
    estimates (`ESTIMATED` in `attribute_notes`).
  - **Dataset terms:** Verify Fashionpedia dataset terms and per-image
    licenses before storing, displaying, or redistributing any dataset images.

## API Overview

### Optional local weather filter

In the recommendations screen, enable **Filter by local weather**, enter a city
in India, and refresh. The backend resolves the city through Open-Meteo and
checks current modeled temperature and precipitation. `GET /weather?city=Palakkad`
returns the resolved location and conditions. `POST /recommendations` accepts
an optional `weather_city` field.

The provisional filter excludes known fabric weights above 220 gsm at 30°C or
above, and below 160 gsm at 18°C or below. Items with unknown fabric weight stay
eligible. Precipitation is displayed for context and does not establish water
resistance. These thresholds are configurable in `config.py` and are simple
style heuristics. If the service is unavailable, disable the filter to continue.

Weather data by [Open-Meteo](https://open-meteo.com/). Review its usage terms
before commercial use.

- `GET /health`: returns active database dialect, durability status, catalog
  count, and draft palette notice.
- `GET /palettes`: returns draft four-season palettes (`SEASON_PALETTES`) and
  `(undertone, depth)` mappings.
- `GET /catalog`: lists active catalog garments (filterable by `category`,
  `occasion`).
- `POST /consent`: requires `age_18_or_over_confirmed=true` and timezone-aware
  `consented_at`; persists consent metadata and returns `user_id`.
- `GET /me/{user_id}` and `PATCH /me/{user_id}/preferences`: view or update
  derived attributes, manual overrides (`undertone_override`, `depth_override`,
  `season_override`, `body_type_override`, `face_shape_override`), measurements,
  and feature toggles (`palette_enabled`, `body_shape_enabled`,
  `face_shape_enabled`).
- `POST /analyze-skin`: decodes an uploaded photo strictly in memory (`del raw`,
  `del arr` in `finally`; never written to disk or logged). When `user_id` is
  supplied and analysis succeeds, stores only derived undertone/depth/seasons/confidence.
  Always provides manual fallback when detection fails.
- `POST /body-type`: computes a provisional measurement-based shape-group
  suggestion (never inferred from photos).
- `POST /recommendations`: hard-filters inactive items, category compatibility
  (`filter_mode="compatible"` for outfit slot pairing or `"exact"` for browsing
  a single category), and `occasion`; renormalizes weights over contributing
  components (`color`, `body_fit`, `face_neckline`, `occasion`, `personal_taste`);
  returns deterministic scores and component-aligned explanations.
- `POST /feedback`: records `FeedbackEventORM` and updates clamped
  `TastePreferenceORM` weights (`[-1.0, 1.0]`). `bad_fit` updates
  `body_fit:{silhouette}` separately and does **not** penalize `personal_taste`.
- `DELETE /me/{user_id}` (and `DELETE /me?user_id=...`): deletes the user
  profile, taste preferences, and feedback events from the database.
- `POST /tryon`: mock VTON endpoint (`status: "mock"`, `image_url: null`).

## Calibration & Evaluation Tooling

`calibrate.py` remains a non-tuning diagnostic tool until consenting real-world
test photos (10-15 diverse photos, including one subject under 3 lighting
conditions) are evaluated:

```powershell
.\.venv\Scripts\python.exe calibrate.py <photo-folder> --output calibration_report.csv
```

Do not commit real photos or calibration CSV outputs containing identifiable
metadata.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

- `test_skin.py`: synthetic skin pipeline unit tests (no-face rejection, sample
  depth classification, Gray World cast reduction, CIEDE2000 color scoring).
- `test_mvp.py`: schema validation, category compatibility matrix, hard filters,
  weight renormalization, explanation alignment, determinism, and clamped/isolated
  `bad_fit` feedback.
- `test_catalog_loader.py`: Fashionpedia COCO JSON & CSV loading, missing/incompatible
  field reporting, and DB upsert.
- `test_api.py`: end-to-end FastAPI `TestClient` tests covering consent,
  in-memory skin fallback, preferences/overrides/toggles, recommendations,
  feedback, mock try-on, and `DELETE /me` cleanup.

## Known Limitations & What Is Not Yet Validated

- **Skin analysis & palettes:** Hue/ITA/blur/confidence thresholds in
  `config.py` and hex swatches in `palettes.py` are **uncalibrated drafts**.
  Head-roll/pitch checks are deferred until real-photo validation data is
  available. Have a qualified stylist/color-analysis reviewer review palettes
  and evaluate real photos before launch.
- **PostgreSQL live verification:** PostgreSQL ORM models, `psycopg[binary]`,
  `docker-compose.yml`, and `migrations/001_initial_postgresql.sql` are
  implemented, but automated tests in this environment ran against SQLite because
  no local PostgreSQL server or running Docker daemon was available.
- **Body-shape rules & catalog:** `body_type.py` and `BODY_TYPE_SILHOUETTE_SCORES`
  are starter heuristics, not validated population standards. The 36 seeded
  garments are illustrative examples.
- **Out of scope for MVP:** Real VTON/VTON360 image synthesis, CLIP visual
  similarity, authentication/session tokens, and formal DPDP legal compliance
  review (confirm notice, retention, and child-data controls with your project
  guide).
