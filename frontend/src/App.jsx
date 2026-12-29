import { useEffect, useState } from "react";
import { api } from "./api";
import TryOn360Modal from "./TryOn360Modal";
import GarmentIllustration from "./GarmentIllustration";

const STORAGE_KEY = "tryoniq_user_id";
const CATEGORIES = ["top", "bottom", "dress", "outerwear"];
const OCCASIONS = ["", "casual", "work", "formal", "festive", "party", "active"];
const UNDERTONES = ["", "Warm", "Neutral", "Cool"];
const DEPTHS = ["", "Fair", "Medium", "Deep"];
const SEASONS = ["", "Spring", "Summer", "Autumn", "Winter"];
const BODY_TYPES = ["", "Hourglass", "Pear", "Inverted Triangle", "Rectangle", "Apple"];
const FACE_SHAPES = ["", "Oval", "Round", "Square", "Heart"];

export default function App() {
  const [step, setStep] = useState(1);
  const [userId, setUserId] = useState(() => localStorage.getItem(STORAGE_KEY) || "");
  const [profile, setProfile] = useState(null);
  const [palettes, setPalettes] = useState(null);
  const [health, setHealth] = useState(null);
  const [error, setError] = useState("");
  const [statusMsg, setStatusMsg] = useState("");
  const [busy, setBusy] = useState(false);

  // Step 1: Consent
  const [ageConfirmed, setAgeConfirmed] = useState(false);
  const [privacyConsent, setPrivacyConsent] = useState(false);

  // Step 2: Skin
  const [skinResult, setSkinResult] = useState(null);
  const [photoPreview, setPhotoPreview] = useState("");
  const [paletteEnabled, setPaletteEnabled] = useState(true);
  const [undertoneOverride, setUndertoneOverride] = useState("");
  const [depthOverride, setDepthOverride] = useState("");
  const [seasonOverride, setSeasonOverride] = useState("");

  // Step 3: Body & Face
  const [bodyShapeEnabled, setBodyShapeEnabled] = useState(true);
  const [chestCm, setChestCm] = useState("");
  const [waistCm, setWaistCm] = useState("");
  const [hipsCm, setHipsCm] = useState("");
  const [bodyTypeOverride, setBodyTypeOverride] = useState("");
  const [bodyResult, setBodyResult] = useState(null);
  const [faceShapeEnabled, setFaceShapeEnabled] = useState(true);
  const [faceShapeOverride, setFaceShapeOverride] = useState("");

  // Step 4: Recommendations
  const [filterMode, setFilterMode] = useState("exact");
  const [targetCategory, setTargetCategory] = useState("top");
  const [occasion, setOccasion] = useState("casual");
  const [weatherEnabled, setWeatherEnabled] = useState(false);
  const [weatherCity, setWeatherCity] = useState("Palakkad");
  const [weatherInfo, setWeatherInfo] = useState(null);
  const [recs, setRecs] = useState([]);
  const [catalogItems, setCatalogItems] = useState([]);
  const [catalogOpen, setCatalogOpen] = useState(false);
  const [catalogError, setCatalogError] = useState("");
  const [tryOnModal, setTryOnModal] = useState(null);

  async function browseCatalog() {
    if (catalogOpen) { setCatalogOpen(false); return; }
    setCatalogOpen(true);
    setCatalogError("");
    try { setCatalogItems((await api.catalog()).items); }
    catch (err) { setCatalogError(err.message); }
  }

  useEffect(() => {
    api.health().then(setHealth).catch(() => {});
    api.palettes().then(setPalettes).catch(() => {});
  }, []);

  useEffect(() => {
    if (!userId) return;
    api
      .getMe(userId)
      .then((data) => {
        syncFromProfile(data);
        setStep(2);
      })
      .catch(() => {
        localStorage.removeItem(STORAGE_KEY);
        setUserId("");
      });
  }, [userId]);

  useEffect(() => {
    return () => {
      if (photoPreview) URL.revokeObjectURL(photoPreview);
    };
  }, [photoPreview]);

  function syncFromProfile(data) {
    setProfile(data);
    setPaletteEnabled(data.skin.palette_enabled);
    setUndertoneOverride(data.skin.undertone_override || "");
    setDepthOverride(data.skin.depth_override || "");
    setSeasonOverride(data.skin.season_override || "");

    setBodyShapeEnabled(data.body.body_shape_enabled);
    setBodyTypeOverride(data.body.body_type_override || "");
    setChestCm(data.measurements.chest_cm ?? "");
    setWaistCm(data.measurements.waist_cm ?? "");
    setHipsCm(data.measurements.hips_cm ?? "");

    setFaceShapeEnabled(data.face_shape.face_shape_enabled);
    setFaceShapeOverride(data.face_shape.face_shape_override || "");
  }

  async function handleConsent(e) {
    e.preventDefault();
    setError("");
    setStatusMsg("");
    if (!ageConfirmed || !privacyConsent) {
      setError("Please confirm you are 18+ and accept the in-memory processing notice.");
      return;
    }
    setBusy(true);
    try {
      const res = await api.consent({
        age_18_or_over_confirmed: true,
        consent_version: "mvp-v1",
        consented_at: new Date().toISOString(),
      });
      localStorage.setItem(STORAGE_KEY, res.user_id);
      setUserId(res.user_id);
      const prof = await api.getMe(res.user_id);
      syncFromProfile(prof);
      setStatusMsg("Consent recorded. Session profile initialized.");
      setStep(2);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handlePhotoUpload(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    setError("");
    setStatusMsg("");
    if (photoPreview) URL.revokeObjectURL(photoPreview);
    setPhotoPreview(URL.createObjectURL(file));
    setBusy(true);
    try {
      const res = await api.analyzeSkin(userId, file);
      setSkinResult(res);
      const prof = await api.getMe(userId);
      syncFromProfile(prof);
      setStatusMsg(
        res.ok
          ? "In-memory skin analysis finished; photo was discarded immediately."
          : "Photo could not be analyzed automatically — use manual fallback below."
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function saveSkinStep(confirmSuggestion = true) {
    setError("");
    setStatusMsg("");
    setBusy(true);
    try {
      const updated = await api.updatePreferences(userId, {
        palette_enabled: paletteEnabled,
        skin_confirmed: confirmSuggestion,
        undertone_override: undertoneOverride || null,
        depth_override: depthOverride || null,
        season_override: seasonOverride || null,
        clear_skin_overrides: !undertoneOverride && !depthOverride && !seasonOverride,
      });
      syncFromProfile(updated);
      setStatusMsg("Palette preferences saved.");
      setStep(3);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function estimateBodyType() {
    setError("");
    setStatusMsg("");
    setBusy(true);
    try {
      const payload = {
        chest_cm: chestCm === "" ? 92 : Number(chestCm),
        waist_cm: waistCm === "" ? 72 : Number(waistCm),
        hips_cm: hipsCm === "" ? 96 : Number(hipsCm),
      };
      const res = await api.bodyType(userId, payload);
      setBodyResult(res);
      const prof = await api.getMe(userId);
      syncFromProfile(prof);
      setStatusMsg(`Provisional shape suggestion: ${res.body_type}`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function saveShapeStep() {
    setError("");
    setStatusMsg("");
    setBusy(true);
    try {
      const updated = await api.updatePreferences(userId, {
        body_shape_enabled: bodyShapeEnabled,
        body_type_confirmed: true,
        body_type_override: bodyTypeOverride || null,
        clear_body_type_override: !bodyTypeOverride,
        face_shape_enabled: faceShapeEnabled,
        face_shape_override: faceShapeOverride || null,
        clear_face_shape_override: !faceShapeOverride,
      });
      syncFromProfile(updated);
      setStatusMsg("Shape preferences saved.");
      setStep(4);
      await fetchRecommendations(updated);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function fetchRecommendations(overrideProfile) {
    setError("");
    setBusy(true);
    try {
      const activeProf = overrideProfile || profile;
      if (weatherEnabled) {
        if (weatherCity.trim().length < 2) throw new Error("Enter a city in India.");
        setWeatherInfo(await api.weather(weatherCity.trim()));
      }
      const items = await api.recommendations({
        user_id: userId,
        target_category: targetCategory,
        filter_mode: filterMode,
        occasion: occasion || null,
        weather_city: weatherEnabled ? weatherCity.trim() : null,
        use_palette: activeProf ? activeProf.skin.palette_enabled : paletteEnabled,
        use_body_shape: activeProf ? activeProf.body.body_shape_enabled : bodyShapeEnabled,
        use_face_shape: activeProf ? activeProf.face_shape.face_shape_enabled : faceShapeEnabled,
        limit: 12,
      });
      setRecs(items);
    } catch (err) {
      setRecs([]);
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleQuickToggle(field, value) {
    setError("");
    setBusy(true);
    try {
      const updated = await api.updatePreferences(userId, { [field]: value });
      syncFromProfile(updated);
      await fetchRecommendations(updated);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function sendFeedback(garmentId, feedbackType) {
    setError("");
    setStatusMsg("");
    try {
      await api.feedback({
        user_id: userId,
        garment_id: garmentId,
        feedback: feedbackType,
      });
      const prof = await api.getMe(userId);
      syncFromProfile(prof);
      await fetchRecommendations(prof);
      setStatusMsg(
        feedbackType === "bad_fit"
          ? "Recorded fit feedback separately (style taste unchanged)."
          : "Updated style taste preferences and re-ranked recommendations."
      );
    } catch (err) {
      setError(err.message);
    }
  }

  async function openTryOn(garmentId, options = {}) {
    setError("");
    try {
      const res = await api.tryOn(garmentId, userId, options);
      setTryOnModal(res);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDeleteAll() {
    if (!userId) return;
    setError("");
    setBusy(true);
    try {
      await api.deleteMe(userId);
      localStorage.removeItem(STORAGE_KEY);
      setUserId("");
      setProfile(null);
      setSkinResult(null);
      setBodyResult(null);
      setRecs([]);
      setAgeConfirmed(false);
      setPrivacyConsent(false);
      setPhotoPreview("");
      setStep(1);
      setStatusMsg("All profile, consent, and feedback data deleted.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const effectiveSeasons = profile?.skin?.effective_seasons || [];

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <h1>TryOnIQ Style Recommendation MVP</h1>
          <p>
            Explainable suggestions with user overrides{" "}
            {health ? `· DB: ${health.database_dialect} · Catalog: ${health.catalog_count}` : ""}
          </p>
        </div>
        <div className="top-actions">
          {userId && (
            <button className="btn danger" onClick={handleDeleteAll} disabled={busy}>
              Delete my data
            </button>
          )}
        </div>
      </header>

      <nav className="stepper" aria-label="Setup steps">
        {[
          [1, "1. Consent (18+)"],
          [2, "2. Skin & Palette"],
          [3, "3. Fit & Shape"],
          [4, "4. Recommendations"],
        ].map(([num, label]) => (
          <button
            key={num}
            className={`step-btn ${step === num ? "active" : ""}`}
            disabled={num > 1 && !userId}
            onClick={() => setStep(num)}
          >
            {label}
          </button>
        ))}
      </nav>

      {error && <div className="alert error">{error}</div>}
      {statusMsg && <div className="alert ok">{statusMsg}</div>}

      {step === 1 && (
        <section className="card">
          <h2>Privacy Notice &amp; 18+ Confirmation</h2>
          <p className="muted">
            This demo suggests garment colors and silhouettes from optional inputs. Before you start:
          </p>
          <ul>
            <li>
              <strong>Purpose:</strong> Generate explainable garment recommendations using seasonal
              palettes, optional body/face shape preferences, occasion, and feedback.
            </li>
            <li>
              <strong>In-memory photos:</strong> If you upload a photo for skin analysis, it is
              decoded in memory and discarded immediately. No photos or raw pixels are stored or logged.
            </li>
            <li>
              <strong>Stored data &amp; withdrawal:</strong> Only your consent timestamp, derived
              attributes, overrides, and feedback weights are saved. Click <em>Delete my data</em>{" "}
              at any time to delete everything.
            </li>
          </ul>
          <div className="notice">
            MVP engineering controls: palette hexes and shape rules are uncalibrated demo drafts, not
            prescriptive standards or a formal DPDP legal determination.
          </div>

          <form onSubmit={handleConsent}>
            <label className="checkbox-row">
              <input
                type="checkbox"
                checked={ageConfirmed}
                onChange={(e) => setAgeConfirmed(e.target.checked)}
              />
              <span>I confirm that I am 18 years of age or older.</span>
            </label>
            <label className="checkbox-row">
              <input
                type="checkbox"
                checked={privacyConsent}
                onChange={(e) => setPrivacyConsent(e.target.checked)}
              />
              <span>
                I consent to in-memory photo analysis (if uploaded) and storage of my derived style
                preferences and feedback.
              </span>
            </label>
            <div className="btn-row">
              <button className="btn primary" type="submit" disabled={busy}>
                Agree &amp; Continue
              </button>
            </div>
          </form>
        </section>
      )}

      {step === 2 && (
        <section className="card">
          <h2>Skin Tone &amp; Seasonal Palette (Optional)</h2>
          <p className="muted">
            Upload a well-lit selfie for an uncalibrated draft suggestion, or skip directly to manual
            undertone/season selection—or turn palette scoring off.
          </p>

          <div className="grid-2">
            <div>
              <label className="field">
                In-memory photo upload (never saved)
                <input type="file" accept="image/*" onChange={handlePhotoUpload} disabled={busy} />
              </label>
              {photoPreview && (
                <div style={{ marginTop: 10 }}>
                  <img
                    src={photoPreview}
                    alt="Local preview only"
                    style={{ maxWidth: 180, borderRadius: 10, border: "1px solid var(--border)" }}
                  />
                </div>
              )}

              {skinResult && (
                <div style={{ marginTop: 12 }}>
                  {!skinResult.ok ? (
                    <div className="alert warn">
                      <strong>Detection failed:</strong> {skinResult.errors.join(" ")} Use manual
                      selection on the right.
                      {skinResult.diagnostics && (
                        <div className="muted" style={{ marginTop: 4 }}>
                          Metrics: blur={skinResult.diagnostics.blur_var}, face_width=
                          {skinResult.diagnostics.face_width_frac}, yaw=
                          {skinResult.diagnostics.yaw_ratio}
                          {skinResult.diagnostics.patches_kept !== undefined
                            ? `, patches=${skinResult.diagnostics.patches_kept}`
                            : ""}
                        </div>
                      )}
                    </div>
                  ) : (
                    <div className="alert ok">
                      <div>
                        <strong>Suggested:</strong> {skinResult.undertone} undertone ·{" "}
                        {skinResult.depth} depth (confidence {skinResult.confidence})
                      </div>
                      <div>
                        Top candidates:{" "}
                        {skinResult.seasons.map(([s, w]) => `${s} (${w})`).join(", ")}
                      </div>
                      {skinResult.face_shape && (
                        <div>
                          Face shape suggestion: <strong>{skinResult.face_shape}</strong>{" "}
                          (L/W {skinResult.face_ratios?.length_to_width}, Jaw/Forehead{" "}
                          {skinResult.face_ratios?.jaw_to_forehead})
                        </div>
                      )}
                    </div>
                  )}
                  {skinResult.warnings?.length > 0 && (
                    <div className="alert warn">{skinResult.warnings.join(" ")}</div>
                  )}
                </div>
              )}
            </div>

            <div>
              <label className="checkbox-row">
                <input
                  type="checkbox"
                  checked={paletteEnabled}
                  onChange={(e) => setPaletteEnabled(e.target.checked)}
                />
                <span>Use seasonal palette scoring in recommendations</span>
              </label>

              <div className="grid-3">
                <label className="field">
                  Undertone override
                  <select
                    value={undertoneOverride}
                    onChange={(e) => setUndertoneOverride(e.target.value)}
                    disabled={!paletteEnabled}
                  >
                    {UNDERTONES.map((u) => (
                      <option key={u} value={u}>
                        {u || "Auto / None"}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="field">
                  Depth override
                  <select
                    value={depthOverride}
                    onChange={(e) => setDepthOverride(e.target.value)}
                    disabled={!paletteEnabled}
                  >
                    {DEPTHS.map((d) => (
                      <option key={d} value={d}>
                        {d || "Auto / None"}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="field">
                  Direct season override
                  <select
                    value={seasonOverride}
                    onChange={(e) => setSeasonOverride(e.target.value)}
                    disabled={!paletteEnabled}
                  >
                    {SEASONS.map((s) => (
                      <option key={s} value={s}>
                        {s || "Auto / None"}
                      </option>
                    ))}
                  </select>
                </label>
              </div>

              {palettes && (seasonOverride || effectiveSeasons[0]?.[0]) && paletteEnabled && (
                <div style={{ marginTop: 12 }}>
                  <div className="muted">
                    Draft swatches for{" "}
                    <strong>{seasonOverride || effectiveSeasons[0]?.[0]}</strong> (pending stylist
                    review):
                  </div>
                  <div className="swatches">
                    {(
                      palettes.season_palettes[seasonOverride || effectiveSeasons[0]?.[0]] || []
                    ).map((hex) => (
                      <div key={hex} className="swatch" style={{ background: hex }} title={hex} />
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>

          <div className="btn-row">
            <button className="btn primary" onClick={() => saveSkinStep(true)} disabled={busy}>
              Confirm &amp; Continue to Fit
            </button>
            <button
              className="btn"
              onClick={() => {
                setPaletteEnabled(false);
                saveSkinStep(false);
              }}
              disabled={busy}
            >
              Skip / Turn Off Palette
            </button>
          </div>
        </section>
      )}

      {step === 3 && (
        <section className="card">
          <h2>Body &amp; Face Shape Suggestions (Optional)</h2>
          <p className="muted">
            Measurements are never estimated from photos. Enter cm measurements for a provisional
            shape-group suggestion, pick one manually, or turn shape guidance off.
          </p>

          <label className="checkbox-row">
            <input
              type="checkbox"
              checked={bodyShapeEnabled}
              onChange={(e) => setBodyShapeEnabled(e.target.checked)}
            />
            <span>Use body-shape silhouette suggestions</span>
          </label>

          <div className="grid-3">
            <label className="field">
              Chest: {chestCm || 92} cm
              <input
                type="range"
                min={65}
                max={145}
                value={chestCm || 92}
                onChange={(e) => setChestCm(e.target.value)}
                disabled={!bodyShapeEnabled}
              />
              <input
                type="number"
                value={chestCm}
                onChange={(e) => setChestCm(e.target.value)}
                placeholder="e.g. 92"
                disabled={!bodyShapeEnabled}
              />
            </label>
            <label className="field">
              Waist: {waistCm || 72} cm
              <input
                type="range"
                min={50}
                max={130}
                value={waistCm || 72}
                onChange={(e) => setWaistCm(e.target.value)}
                disabled={!bodyShapeEnabled}
              />
              <input
                type="number"
                value={waistCm}
                onChange={(e) => setWaistCm(e.target.value)}
                placeholder="e.g. 68"
                disabled={!bodyShapeEnabled}
              />
            </label>
            <label className="field">
              Hips: {hipsCm || 96} cm
              <input
                type="range"
                min={70}
                max={155}
                value={hipsCm || 96}
                onChange={(e) => setHipsCm(e.target.value)}
                disabled={!bodyShapeEnabled}
              />
              <input
                type="number"
                value={hipsCm}
                onChange={(e) => setHipsCm(e.target.value)}
                placeholder="e.g. 94"
                disabled={!bodyShapeEnabled}
              />
            </label>
          </div>

          <div className="btn-row">
            <button
              className="btn"
              type="button"
              onClick={() => {
                if (!chestCm) setChestCm("92");
                if (!waistCm) setWaistCm("72");
                if (!hipsCm) setHipsCm("96");
                estimateBodyType();
              }}
              disabled={busy || !bodyShapeEnabled}
            >
              Compute Provisional Shape
            </button>
          </div>

          {(bodyResult || profile?.body?.body_type) && (
            <div className="notice">
              Derived suggestion:{" "}
              <strong>{bodyResult?.body_type || profile?.body?.body_type}</strong> (confidence{" "}
              {bodyResult?.confidence ?? profile?.body?.confidence}).{" "}
              {bodyResult?.explanation || "You can override or disable this anytime."}
            </div>
          )}

          <div className="grid-2" style={{ marginTop: 14 }}>
            <label className="field">
              Manual body-shape override
              <select
                value={bodyTypeOverride}
                onChange={(e) => setBodyTypeOverride(e.target.value)}
                disabled={!bodyShapeEnabled}
              >
                {BODY_TYPES.map((b) => (
                  <option key={b} value={b}>
                    {b || "Use measurement suggestion / None"}
                  </option>
                ))}
              </select>
            </label>

            <div>
              <label className="checkbox-row" style={{ marginTop: 0 }}>
                <input
                  type="checkbox"
                  checked={faceShapeEnabled}
                  onChange={(e) => setFaceShapeEnabled(e.target.checked)}
                />
                <span>Include optional face-shape neckline suggestion</span>
              </label>
              <label className="field">
                Face shape (manual)
                <select
                  value={faceShapeOverride}
                  onChange={(e) => setFaceShapeOverride(e.target.value)}
                  disabled={!faceShapeEnabled}
                >
                  {FACE_SHAPES.map((f) => (
                    <option key={f} value={f}>
                      {f ||
                        (profile?.face_shape?.face_shape
                          ? `Auto (from photo: ${profile.face_shape.face_shape})`
                          : "None")}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          </div>

          <div className="btn-row">
            <button className="btn primary" onClick={saveShapeStep} disabled={busy}>
              Save &amp; View Recommendations
            </button>
          </div>
        </section>
      )}

      {step === 4 && (
        <>
          <section className="card">
            <h2>Ranked Recommendations</h2>
            <div className="grid-3">
              <label className="field">
                Filter mode
                <select value={filterMode} onChange={(e) => setFilterMode(e.target.value)}>
                  <option value="exact">Show selected category</option>
                  <option value="compatible">Pair with selected item</option>
                </select>
              </label>

              <label className="field">
                Category
                <select
                  value={targetCategory}
                  onChange={(e) => setTargetCategory(e.target.value)}
                >
                  {CATEGORIES.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </label>

              <label className="field">
                Occasion (hard filter)
                <select value={occasion} onChange={(e) => setOccasion(e.target.value)}>
                  {OCCASIONS.map((o) => (
                    <option key={o} value={o}>
                      {o || "Any occasion"}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            <div className="btn-row">
              <label className="checkbox-row">
                <input type="checkbox" checked={weatherEnabled} onChange={(e) => {
                  setWeatherEnabled(e.target.checked);
                  setWeatherInfo(null);
                }} />
                <span>Filter by local weather</span>
              </label>
              {weatherEnabled && <label className="field">
                City in India
                <input value={weatherCity} maxLength={100} onChange={(e) => {
                  setWeatherCity(e.target.value);
                  setWeatherInfo(null);
                }} />
              </label>}
            </div>
            {weatherEnabled && <p>Weather data by <a href="https://open-meteo.com/" target="_blank" rel="noreferrer">Open-Meteo</a>. Refresh recommendations to check conditions.
              {weatherInfo && ` ${weatherInfo.location}: ${weatherInfo.temperature_c.toFixed(1)}°C, ${weatherInfo.precipitation_mm} mm precipitation.`}
            </p>}

            <div className="btn-row" style={{ alignItems: "center" }}>
              <button className="btn" onClick={browseCatalog}>
                {catalogOpen ? "Close catalog" : "Browse garment catalog"}
              </button>
              <button
                className="btn primary"
                onClick={() => fetchRecommendations()}
                disabled={busy}
              >
                Refresh Recommendations
              </button>
              <label className="btn" style={{ cursor: "pointer" }}>
                Import Myntra styles.csv
                <input
                  type="file"
                  accept=".csv"
                  style={{ display: "none" }}
                  onChange={async (e) => {
                    const file = e.target.files?.[0];
                    if (!file) return;
                    setError("");
                    setStatusMsg("");
                    setBusy(true);
                    try {
                      const res = await api.importMyntraCsv(file);
                      setStatusMsg(
                        `Imported ${res.report.loaded_count} items from ${file.name} (${res.db.inserted} new, ${res.db.updated} updated).`
                      );
                      await fetchRecommendations();
                    } catch (err) {
                      setError(err.message);
                    } finally {
                      setBusy(false);
                      e.target.value = "";
                    }
                  }}
                />
              </label>
              <label className="checkbox-row" style={{ margin: 0 }}>
                <input
                  type="checkbox"
                  checked={Boolean(profile?.skin?.palette_enabled)}
                  onChange={(e) => handleQuickToggle("palette_enabled", e.target.checked)}
                />
                <span>Palette</span>
              </label>
              <label className="checkbox-row" style={{ margin: 0 }}>
                <input
                  type="checkbox"
                  checked={Boolean(profile?.body?.body_shape_enabled)}
                  onChange={(e) => handleQuickToggle("body_shape_enabled", e.target.checked)}
                />
                <span>Body Shape</span>
              </label>
            </div>
          </section>

          {catalogOpen && <section className="card">
            <h2>Garment catalog</h2>
            <p className="muted">Demo illustrations show garment attributes and colors. Product photos appear when supplied by the catalog.</p>
            {catalogError && <p role="alert">{catalogError}</p>}
            <div className="rec-grid">
              {catalogItems.map((g) => <article className="rec-card" key={g.id}>
                {g.image_url ? <img className="catalog-photo" src={g.image_url} alt={g.name} /> : <GarmentIllustration garment={g} />}
                <strong>{g.name}</strong>
                <div className="muted">{g.category} · {g.silhouette} · {g.color_hex}</div>
                <div className="muted">{g.occasions.join(", ")}</div>
              </article>)}
            </div>
          </section>}

          <div className="rec-grid">
            {recs.map((item) => {
              const g = item.garment;
              const comps = Object.entries(item.components).filter(([, v]) => v !== null);
              return (
                <article className="rec-card" key={g.id}>
                  {g.image_url ? <img className="catalog-photo" src={g.image_url} alt={g.name} /> : <GarmentIllustration garment={g} />}
                  <div className="rec-header">
                    {g.image_url ? (
                      <img
                        src={g.image_url}
                        alt={g.name}
                        className="rec-color"
                        style={{ objectFit: "cover" }}
                      />
                    ) : (
                      <div
                        className="rec-color"
                        style={{ background: g.color_hex }}
                        title={g.color_hex}
                      />
                    )}
                    <div>
                      <strong>{g.name}</strong>
                      <div className="muted">
                        {g.category} · {g.silhouette} · {g.neckline.replace("_", " ")}
                      </div>
                    </div>
                    <span className="score-pill">{Math.round(item.score * 100)}%</span>
                  </div>

                  <div className="muted">
                    SKU: {g.sku} · Sleeve: {g.sleeve_type.replace("_", " ")}
                    {g.fabric_weight_gsm ? ` · ${g.fabric_weight_gsm} gsm` : ""}
                    {g.brand ? ` · ${g.brand}` : ""}
                    {g.price_inr != null ? ` · ₹${g.price_inr}` : ""}
                  </div>

                  <div className="badges">
                    {item.explanation.map((exp, idx) => (
                      <span className="badge" key={idx}>
                        {exp}
                      </span>
                    ))}
                  </div>

                  <div className="comp-table">
                    {comps.map(([k, v]) => (
                      <div key={k}>
                        {k}: <strong>{v.toFixed(2)}</strong>
                      </div>
                    ))}
                  </div>

                  {item.store_links && (
                    <div className="store-links">
                      <span className="muted">Shop similar:</span>
                      {item.store_links.direct && (
                        <a
                          className="store-chip primary"
                          href={item.store_links.direct}
                          target="_blank"
                          rel="noopener noreferrer"
                        >
                          Buy on Store ↗
                        </a>
                      )}
                      <a
                        className="store-chip"
                        href={item.store_links.myntra}
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        Myntra ↗
                      </a>
                      <a
                        className="store-chip"
                        href={item.store_links.ajio}
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        Ajio ↗
                      </a>
                      <a
                        className="store-chip"
                        href={item.store_links.flipkart}
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        Flipkart ↗
                      </a>
                    </div>
                  )}

                  <div className="btn-row" style={{ marginTop: "auto" }}>
                    <button
                      className="btn"
                      onClick={() => sendFeedback(g.id, "love_it")}
                      disabled={busy}
                    >
                      Love it
                    </button>
                    <button
                      className="btn"
                      onClick={() => sendFeedback(g.id, "not_my_style")}
                      disabled={busy}
                    >
                      Not my style
                    </button>
                    <button
                      className="btn"
                      onClick={() => sendFeedback(g.id, "bad_fit")}
                      disabled={busy}
                    >
                      Bad fit
                    </button>
                    <button
                      className="btn primary"
                      onClick={() => openTryOn(g.id)}
                      disabled={busy}
                    >
                      360° Try-On ({health?.vton_provider === "vton360" ? "Live" : "Mock"})
                    </button>
                  </div>
                </article>
              );
            })}
          </div>

          {recs.length === 0 && !error && (
            <div className="card muted">
              No active catalog garments matched that category and occasion combination.
            </div>
          )}
        </>
      )}

      <TryOn360Modal
        data={tryOnModal}
        onRenderWithPhoto={(garmentId, personImageBase64) =>
          openTryOn(garmentId, { personImageBase64 })
        }
        onClose={() => setTryOnModal(null)}
      />
    </div>
  );
}
