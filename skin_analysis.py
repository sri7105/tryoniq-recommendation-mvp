"""Skin tone pipeline: quality gate -> white balance -> skin patches -> CIELAB -> season."""
from dataclasses import dataclass, field, asdict
import math
import cv2
import numpy as np
import mediapipe as mp
from skimage.color import rgb2lab, deltaE_ciede2000

import config as C
from face_shape import classify_face_mesh
from palettes import SEASON_PALETTES, SEASON_MAP

# FaceMesh landmark ids
L_CHEEK, R_CHEEK = 50, 280
FOREHEAD_C, FOREHEAD_L, FOREHEAD_R = 151, 108, 337
FACE_LEFT, FACE_RIGHT, NOSE_TIP, CHIN, TOP = 234, 454, 1, 152, 10
PATCH_IDS = [L_CHEEK, R_CHEEK, FOREHEAD_C, FOREHEAD_L, FOREHEAD_R]

_mesh = mp.solutions.face_mesh.FaceMesh(
    static_image_mode=True, max_num_faces=2, refine_landmarks=True, min_detection_confidence=0.5)


@dataclass
class SkinResult:
    ok: bool
    errors: list = field(default_factory=list)      # reasons to ask for a retake
    warnings: list = field(default_factory=list)
    L: float = None; a: float = None; b: float = None
    hue_angle: float = None; ita: float = None
    undertone: str = None; depth: str = None
    seasons: list = field(default_factory=list)     # [(season, score)] top 2
    confidence: float = 0.0
    needs_user_confirmation: bool = True
    face_shape: str | None = None
    face_shape_confidence: float | None = None
    face_ratios: dict | None = None
    diagnostics: dict | None = None

    def to_dict(self): return asdict(self)


def _landmarks(img_bgr):
    res = _mesh.process(cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB))
    if not res.multi_face_landmarks: return []
    h, w = img_bgr.shape[:2]
    return [np.array([(p.x * w, p.y * h) for p in f.landmark]) for f in res.multi_face_landmarks]


def quality_gate(img_bgr, pts):
    """Return (errors, warnings, diagnostics). Errors = must retake."""
    errors, warnings = [], []
    h, w = img_bgr.shape[:2]
    face_w = float(np.linalg.norm(pts[FACE_RIGHT] - pts[FACE_LEFT]))
    face_width_frac = face_w / max(w, 1)
    if face_width_frac < C.MIN_FACE_WIDTH_FRAC:
        errors.append("Face is too small. Move closer to the camera.")
    x0, y0 = np.maximum(pts.min(0).astype(int), 0)
    x1, y1 = pts.max(0).astype(int)
    crop = img_bgr[y0:y1, x0:x1]
    if crop.size == 0:
        return ["Face is cut off. Keep your whole face in frame."], warnings, {
            "face_width_frac": round(face_width_frac, 3)
        }
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    resized = cv2.resize(gray, (C.BLUR_CROP_WIDTH, C.BLUR_CROP_WIDTH), interpolation=cv2.INTER_AREA)
    blur_var = float(cv2.Laplacian(resized, cv2.CV_64F).var())
    if blur_var < C.MIN_BLUR_VAR:
        errors.append("Photo is too blurry. Hold steady and retake.")
    elif blur_var < C.WARN_BLUR_VAR:
        warnings.append("Photo looks slightly soft; sharper daylight photos give more reliable results.")
    mid = (pts[FACE_LEFT][0] + pts[FACE_RIGHT][0]) / 2
    yaw_ratio = float(abs(pts[NOSE_TIP][0] - mid) / max(face_w, 1))
    if yaw_ratio > C.MAX_YAW_RATIO:
        errors.append("Face is turned sideways. Look straight at the camera.")
    diag = {
        "face_width_frac": round(face_width_frac, 3),
        "blur_var": round(blur_var, 2),
        "yaw_ratio": round(yaw_ratio, 3),
    }
    return errors, warnings, diag


def gray_world(img_bgr):
    """Partial Gray World correction. Returns (corrected, max_gain)."""
    f = img_bgr.astype(np.float32)
    means = f.reshape(-1, 3).mean(0)
    gains = means.mean() / np.maximum(means, 1e-3)
    gains = 1 + C.WB_STRENGTH * (gains - 1)
    out = np.clip(f * gains, 0, 255).astype(np.uint8)
    return out, float(max(gains.max(), 1 / gains.min()))


def gray_world_non_skin(img_bgr, pts):
    """Estimate channel balance from non-face pixels; skip if reference is weak."""
    h, w = img_bgr.shape[:2]
    face_mask = np.zeros((h, w), np.uint8)
    hull = cv2.convexHull(pts.astype(np.int32))
    cv2.fillConvexPoly(face_mask, hull, 255)
    ycc = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2YCrCb)
    skin = cv2.inRange(ycc, (0, 133, 77), (255, 173, 127))
    valid = (face_mask == 0) & (skin == 0)
    # Require a reasonably large and non-extreme reference region.
    if valid.mean() < 0.10:
        return img_bgr.copy(), 1.0, False
    pixels = img_bgr[valid].astype(np.float32)
    pixels = pixels[(pixels.min(axis=1) > 12) & (pixels.max(axis=1) < 245)]
    if len(pixels) < max(100, int(h * w * 0.05)):
        return img_bgr.copy(), 1.0, False
    means = np.median(pixels, axis=0)
    gains = means.mean() / np.maximum(means, 1e-3)
    gains = 1 + C.WB_STRENGTH * (gains - 1)
    out = np.clip(img_bgr.astype(np.float32) * gains, 0, 255).astype(np.uint8)
    return out, float(max(gains.max(), 1 / gains.min())), True


def skin_pixels(img_bgr, pts):
    """Median-friendly set of RGB (0-1) skin pixels from cheeks + forehead patches."""
    h, w = img_bgr.shape[:2]
    face_w = np.linalg.norm(pts[FACE_RIGHT] - pts[FACE_LEFT])
    r = max(int(C.PATCH_RADIUS_FRAC * face_w), 3)
    rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
    ycc = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2YCrCb)
    per_patch = []
    for pid in PATCH_IDS:
        mask = np.zeros((h, w), np.uint8)
        cv2.circle(mask, tuple(pts[pid].astype(int)), r, 255, -1)
        # YCrCb skin range removes hair / glasses / brows
        skin = cv2.inRange(ycc, (0, 133, 77), (255, 173, 127))
        sel = (mask > 0) & (skin > 0)
        px = rgb[sel].astype(np.float32) / 255.0
        if len(px) < 30: continue
        lab = rgb2lab(px.reshape(-1, 1, 3)).reshape(-1, 3)
        lo, hi = np.percentile(lab[:, 0], C.L_PERCENTILE_KEEP)
        keep = (lab[:, 0] >= lo) & (lab[:, 0] <= hi)
        if keep.sum() >= 20: per_patch.append(lab[keep])
    return per_patch


def classify(L, a, b):
    hue = math.degrees(math.atan2(b, a))
    ita = math.degrees(math.atan2(L - 50.0, b))
    undertone = "Cool" if hue < C.HUE_COOL_MAX else "Warm" if hue > C.HUE_WARM_MIN else "Neutral"
    depth = "Fair" if ita > C.ITA_FAIR_MIN else "Medium" if ita > C.ITA_MEDIUM_MIN else "Deep"
    return hue, ita, undertone, depth


def _margin_conf(v, edges):
    """0..1: how far v is from the nearest decision edge (scaled)."""
    return min(1.0, min(abs(v - e) for e in edges) / 4.0)


def analyze(img_bgr) -> SkinResult:
    if img_bgr is None or not isinstance(img_bgr, np.ndarray) or img_bgr.size == 0 or img_bgr.ndim != 3:
        return SkinResult(False, ["Could not decode image."])
    faces = _landmarks(img_bgr)
    if not faces:
        return SkinResult(False, ["No face detected. Face the camera in good light."])
    if len(faces) > 1:
        return SkinResult(False, ["Multiple faces detected. Upload a photo with only you."])
    pts = faces[0]
    errors, warnings, diag = quality_gate(img_bgr, pts)
    if errors:
        return SkinResult(False, errors, warnings, diagnostics=diag)

    corrected, gain, wb_reliable = gray_world_non_skin(img_bgr, pts)
    if not wb_reliable:
        warnings.append("White balance could not be estimated from the background. Use daylight without colored lighting.")
    patches = skin_pixels(corrected, pts)
    diag["patches_kept"] = len(patches)
    diag["wb_reliable"] = wb_reliable
    diag["wb_gain"] = round(float(gain), 3)
    if len(patches) < 2:
        return SkinResult(
            False,
            ["Couldn't read enough skin. Remove glasses/hair from face and retake."],
            warnings,
            diagnostics=diag,
        )

    meds = np.array([np.median(p, axis=0) for p in patches])   # per-patch median
    skin_l = np.concatenate([p[:, 0] for p in patches])
    if float((skin_l < 12).mean()) > 0.25:
        warnings.append("Skin patches are underexposed. Retake in brighter daylight if possible.")
    if float((skin_l > 96).mean()) > 0.10:
        warnings.append("Skin patches contain strong highlights. Avoid direct flash or sun.")
    L, a, b = np.median(meds, axis=0)
    hue, ita, undertone, depth = classify(L, a, b)

    # confidence = decision margin x patch agreement x white-balance sanity
    margin = 0.5 * _margin_conf(hue, [C.HUE_COOL_MAX, C.HUE_WARM_MIN]) + \
             0.5 * _margin_conf(ita, [C.ITA_FAIR_MIN, C.ITA_MEDIUM_MIN])
    spread = float(np.linalg.norm(meds.std(0)))
    agree = max(0.0, 1 - spread / 8.0)
    wb = (1.0 if gain <= C.MAX_WB_GAIN else max(0.3, C.MAX_WB_GAIN / gain)) if wb_reliable else 0.6
    if gain > C.MAX_WB_GAIN:
        warnings.append("Lighting looks strongly coloured (e.g. yellow bulbs). Retake in daylight for best accuracy.")
    conf = round(float(0.2 + 0.8 * margin) * agree * wb, 2)

    face_res = classify_face_mesh(pts)
    seasons = sorted(SEASON_MAP[(undertone, depth)], key=lambda s: -s[1])[:2]
    return SkinResult(
        True,
        [],
        warnings,
        float(L),
        float(a),
        float(b),
        float(hue),
        float(ita),
        undertone,
        depth,
        seasons,
        conf,
        needs_user_confirmation=conf < 0.75,
        face_shape=face_res.face_shape.value,
        face_shape_confidence=face_res.confidence,
        face_ratios={
            "length_to_width": face_res.length_to_width,
            "jaw_to_forehead": face_res.jaw_to_forehead,
        },
        diagnostics=diag,
    )


# ---------- Garment scoring ----------
def hex_to_lab(h):
    h = h.lstrip("#")
    rgb = np.array([[[int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]]])
    return rgb2lab(rgb)[0, 0]


def color_score(garment_hex, seasons):
    """0..1. seasons = [(name, weight)]. Best-matching palette colour, season-weighted."""
    g = hex_to_lab(garment_hex)
    best, best_season = 0.0, None
    for name, wgt in seasons:
        for p in SEASON_PALETTES[name]:
            de = float(deltaE_ciede2000(g[None, None], hex_to_lab(p)[None, None])[0, 0])
            s = math.exp(-de / C.DELTA_E_SCALE) * (0.6 + 0.4 * wgt)
            if s > best: best, best_season = s, name
    return round(best, 3), best_season


if __name__ == "__main__":
    import sys, json
    img = cv2.imread(sys.argv[1])
    print(json.dumps(analyze(img).to_dict(), indent=2))
