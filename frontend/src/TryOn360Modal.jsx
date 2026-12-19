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

export default function TryOn360Modal({ data, onClose }) {
  const angles = data?.angles_deg?.length ? data.angles_deg : [0, 45, 90, 135, 180, 225, 270, 315];
  const frames = data?.frames_360 || [];
  const [frameIdx, setFrameIdx] = useState(0);
  const [autoRotate, setAutoRotate] = useState(false);
  const dragStartX = useRef(null);

  useEffect(() => {
    setFrameIdx(0);
    setAutoRotate(false);
  }, [data?.garment_id]);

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

  // Perspective scale simulates a 360-degree garment turntable in mock preview mode.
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
          <span className="score-pill">
            {isMock ? "Mock 360°" : "VTON360"}
          </span>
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
                <span className="mock-garment-label">
                  {isBackView ? "BACK" : "FRONT"}
                </span>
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

        <div className="notice">{data.message}</div>

        <div className="btn-row">
          <button className="btn primary" type="button" onClick={onClose}>
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
