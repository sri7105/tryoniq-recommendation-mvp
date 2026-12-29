"""Provisional face-shape suggestion from MediaPipe FaceMesh landmark ratios."""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np

from schemas import FaceShape

# MediaPipe FaceMesh landmark indices
FOREHEAD_TOP = 10
CHIN = 152
FACE_LEFT = 234
FACE_RIGHT = 454
FOREHEAD_LEFT = 54
FOREHEAD_RIGHT = 284
JAW_LEFT = 172
JAW_RIGHT = 397


@dataclass
class FaceShapeResult:
    face_shape: FaceShape
    confidence: float
    length_to_width: float
    jaw_to_forehead: float


def classify_face_mesh(pts: np.ndarray) -> FaceShapeResult:
    """Estimate provisional face shape from length/width and jaw/forehead ratios.

    These are geometric starter heuristics (not validated biometric standards);
    users can always override or disable face-shape neckline suggestions.
    """
    face_len = float(np.linalg.norm(pts[CHIN] - pts[FOREHEAD_TOP]))
    face_w = max(float(np.linalg.norm(pts[FACE_RIGHT] - pts[FACE_LEFT])), 1e-3)
    forehead_w = max(float(np.linalg.norm(pts[FOREHEAD_RIGHT] - pts[FOREHEAD_LEFT])), 1e-3)
    jaw_w = float(np.linalg.norm(pts[JAW_RIGHT] - pts[JAW_LEFT]))

    length_to_width = face_len / face_w
    jaw_to_forehead = jaw_w / forehead_w

    if jaw_to_forehead <= 0.80:
        shape = FaceShape.HEART
        margin = min((0.80 - jaw_to_forehead) / 0.15, 1.0)
    elif length_to_width < 1.18 and jaw_to_forehead < 0.96:
        shape = FaceShape.ROUND
        margin = min((1.18 - length_to_width) / 0.18, 1.0)
    elif length_to_width < 1.24 and jaw_to_forehead >= 0.94:
        shape = FaceShape.SQUARE
        margin = min((jaw_to_forehead - 0.94) / 0.15, 1.0)
    else:
        shape = FaceShape.OVAL
        margin = min(abs(length_to_width - 1.24) / 0.20, 1.0)

    conf = round(0.50 + 0.40 * max(0.0, min(1.0, margin)), 2)
    return FaceShapeResult(
        face_shape=shape,
        confidence=conf,
        length_to_width=round(length_to_width, 3),
        jaw_to_forehead=round(jaw_to_forehead, 3),
    )
