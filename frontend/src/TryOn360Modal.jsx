import { useEffect, useRef, useState } from "react";

const ANGLE_LABELS = {
  0: "Front",
  45: "Front-Right",
  90: "Right",
  135: "Back-Right",
  180: "Back",
  225: "Back-Left",
  270: "Left",
  315: "Front-Left",
};

function angleLabel(deg) {
  return ANGLE_LABELS[deg] || `${deg}°`;
}

function fileToBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const result = String(reader.result || "");
      const idx = result.indexOf(",");
      resolve(idx >= 0 ? result.slice(idx + 1) : result);
    };
    reader.onerror = () => reject(new Error("Could not read selected photo."));
    reader.readAsDataURL(file);
  });
}

function overlayStyleForCategory(category, colorHex, widthScale, isBackView) {
  const base = {
    background: colorHex,
    opacity: isBackView ? 0.68 : 0.78,
    transform: `translateX(-50%) scaleX(${widthScale})`,
  };
  if (category === "bottom") {
    return { ...base, top: "48%", height: "38%", width: "36%", borderRadius: "8px 8px 14px 14px" };
  }
  if (category === "dress") {
    return { ...base, top: "22%", height: "62%", width: "40%", borderRadius: "16px 16px 26px 26px" };
  }
  if (category === "outerwear") {
    return { ...base, top: "20%", height: "40%", width: "44%", borderRadius: "18px 18px 10px 10px" };
  }
  // top
  return { ...base, top: "22%", height: "32%", width: "38%", borderRadius: "16px 16px 8px 8px" };
}

export default function TryOn360Modal({ data, onRenderWithPhoto, onClose }) {
  const angles = data?.angles_deg?.length ? data.angles_deg : [0, 45, 90, 135, 180, 225, 270, 315];
  const frames = data?.frames_360 || [];
  const [frameIdx, setFrameIdx] = useState(0);
  const [autoRotate, setAutoRotate] = useState(false);
  const [personBase64, setPersonBase64] = useState("");
  const [personPreviewUrl, setPersonPreviewUrl] = useState("");
  const [vtonConsent, setVtonConsent] = useState(false);
  const [rendering, setRendering] = useState(false);
  const [localError, setLocalError] = useState("");
  const dragStartX = useRef(null);

  useEffect(() => {
    setFrameIdx(0);
    setAutoRotate(false);
    setLocalError("");
  }, [data?.garment_id]);

  useEffect(() => {
    return () => {
      if (personPreviewUrl) URL.revokeObjectURL(personPreviewUrl);
    };
  }, [personPreviewUrl]);

  useEffect(() => {
    if (!autoRotate) return undefined;
    const timer = setInterval(() => {
      setFrameIdx((idx) => (idx + 1) % angles.length);
    }, 650);
    return () => clearInterval(timer);
  }, [autoRotate, angles.length]);

  if (!data) return null;

  const currentDeg = angles[frameIdx] ?? 0;
  const activeFrameUrl = frames[frameIdx] || null;
  const isMock = data.status === "mock" || !activeFrameUrl;

  const rad = (currentDeg * Math.PI) / 180;
  const widthScale = Math.max(0.32, Math.abs(Math.cos(rad)));
  const isBackView = currentDeg > 90 && currentDeg < 270;

  function stepAngle(delta) {
    setFrameIdx((idx) => (idx + delta + angles.length) % angles.length);
  }

  function handlePointerDown(e) {
    dragStartX.current = e.clientX;
  }

  function handlePointerMove(e) {
    if (dragStartX.current === null) return;
    const dx = e.clientX - dragStartX.current;
    if (Math.abs(dx) >= 28) {
      stepAngle(dx > 0 ? 1 : -1);
      dragStartX.current = e.clientX;
    }
  }

  function handlePointerUp() {
    dragStartX.current = null;
  }

  async function handleFileSelect(e) {
    const file = e.target.files?.[0];
    setLocalError("");
    if (personPreviewUrl) URL.revokeObjectURL(personPreviewUrl);
    if (!file) {
      setPersonBase64("");
      setPersonPreviewUrl("");
      return;
    }
    setPersonPreviewUrl(URL.createObjectURL(file));
    try {
      const b64 = await fileToBase64(file);
      setPersonBase64(b64);
    } catch (err) {
      setLocalError(err.message);
    }
  }

  async function handleRender() {
    if (!onRenderWithPhoto) return;
    setLocalError("");
    if (personBase64 && !vtonConsent) {
      setLocalError("Please confirm consent to send your photo to the VTON360 service.");
      return;
    }
    setRendering(true);
    try {
      await onRenderWithPhoto(data.garment_id, personBase64 || null);
    } catch (err) {
      setLocalError(err.message);
    } finally {
      setRendering(false);
    }
  }

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal modal-wide" onClick={(e) => e.stopPropagation()}>
        <div className="rec-header" style={{ marginBottom: 10 }}>
          <div className="rec-color" style={{ background: data.color_hex }} />
          <div>
            <strong>{data.garment_name}</strong>
            <div className="muted">
              {data.category} · {data.silhouette} · {data.color_hex}
            </div>
          </div>
          <span className="score-pill">{isMock ? "Mock 360°" : "VTON360"}</span>
        </div>

        <div
          className="turntable-stage"
          onPointerDown={handlePointerDown}
          onPointerMove={handlePointerMove}
          onPointerUp={handlePointerUp}
          onPointerLeave={handlePointerUp}
          title="Drag left or right to rotate"
        >
          {activeFrameUrl ? (
            <img
              src={activeFrameUrl}
              alt={`${data.garment_name} at ${currentDeg} degrees`}
              className="turntable-img"
            />
          ) : personPreviewUrl ? (
            <div className="turntable-overlay-wrap">
              <img
                src={personPreviewUrl}
                alt="Uploaded local preview"
                className="turntable-person-img"
                style={{ transform: `scaleX(${isBackView ? -1 : 1})` }}
              />
              <div
                className="mock-garment-overlay"
                style={overlayStyleForCategory(
                  data.category,
                  data.color_hex,
                  widthScale,
                  isBackView
                )}
              >
                <span className="mock-garment-label">
                  {data.category.toUpperCase()} · {currentDeg}°
                </span>
              </div>
              <div className="muted" style={{ marginTop: 8 }}>
                Mock 360° overlay preview on your local photo (not real VTON360 synthesis)
              </div>
            </div>
          ) : (
            <div className="turntable-mock">
              <div
                className="mock-garment-card"
                style={{
                  transform: `scaleX(${widthScale})`,
                  background: data.color_hex,
                  opacity: isBackView ? 0.85 : 1,
                }}
              >
                <span className="mock-garment-label">{isBackView ? "BACK" : "FRONT"}</span>
              </div>
              <div className="muted" style={{ marginTop: 10 }}>
                Drag or scrub to inspect {angles.length}-angle 360° layout (mock preview)
              </div>
            </div>
          )}
        </div>

        <div className="turntable-controls">
          <button className="btn" type="button" onClick={() => stepAngle(-1)}>
            ◀ Prev
          </button>
          <input
            type="range"
            min={0}
            max={angles.length - 1}
            value={frameIdx}
            onChange={(e) => setFrameIdx(Number(e.target.value))}
            aria-label="360 angle selector"
            style={{ flex: 1 }}
          />
          <button className="btn" type="button" onClick={() => stepAngle(1)}>
            Next ▶
          </button>
          <button
            className={`btn ${autoRotate ? "primary" : ""}`}
            type="button"
            onClick={() => setAutoRotate((v) => !v)}
          >
            {autoRotate ? "Pause 360°" : "Auto-rotate"}
          </button>
        </div>

        <div className="muted" style={{ textAlign: "center", marginTop: 6 }}>
          Angle: <strong>{currentDeg}°</strong> ({angleLabel(currentDeg)})
        </div>

        <div style={{ marginTop: 12, paddingTop: 10, borderTop: "1px solid var(--border)" }}>
          <label className="field">
            Full-body photo (local 360° mock overlay; sent to VTON360 GPU worker when configured)
            <input type="file" accept="image/*" onChange={handleFileSelect} disabled={rendering} />
          </label>
          {personBase64 && (
            <label className="checkbox-row">
              <input
                type="checkbox"
                checked={vtonConsent}
                onChange={(e) => setVtonConsent(e.target.checked)}
              />
              <span>
                I consent to forwarding this photo in memory to the configured VTON360 GPU
                inference service for 360° rendering.
              </span>
            </label>
          )}
        </div>

        {localError && <div className="alert error">{localError}</div>}
        <div className="notice">{data.message}</div>

        <div className="btn-row">
          {onRenderWithPhoto && (
            <button
              className="btn"
              type="button"
              onClick={handleRender}
              disabled={rendering}
            >
              {rendering ? "Rendering..." : "Render 360° Try-On"}
            </button>
          )}
          <button className="btn primary" type="button" onClick={onClose}>
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
