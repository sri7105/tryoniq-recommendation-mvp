"""Heuristic body-shape suggestions from user-entered measurements in cm."""
from dataclasses import dataclass
from schemas import BodyType, MeasurementInput


@dataclass
class BodyTypeResult:
    body_type: BodyType
    confidence: float
    explanation: str
    user_confirmed: bool = False


def classify_measurements(measurements: MeasurementInput) -> BodyTypeResult:
    c, w, h = measurements.chest_cm, measurements.waist_cm, measurements.hips_cm
    if c is None or w is None or h is None:
        raise ValueError("chest, waist, and hips measurements are required")
    # These are starter heuristics, not validated population standards.
    largest = max(c, h)
    diff = abs(c - h) / largest
    waist_ratio = w / h
    if w >= c and w >= h:
        candidate, margin = BodyType.APPLE, min((w / max(c, h) - 1) / 0.15, 1)
    elif diff <= 0.05 and waist_ratio <= 0.75:
        candidate, margin = BodyType.HOURGLASS, min((0.75 - waist_ratio) / 0.20, 1)
    elif diff <= 0.05:
        candidate, margin = BodyType.RECTANGLE, min((waist_ratio - 0.75) / 0.20, 1)
    elif h > c:
        candidate, margin = BodyType.PEAR, min((h / c - 1) / 0.15, 1)
    else:
        candidate, margin = BodyType.INVERTED_TRIANGLE, min((c / h - 1) / 0.15, 1)
    conf = round(0.5 + 0.45 * max(0, min(1, margin)), 2)
    return BodyTypeResult(candidate, conf,
        "A provisional shape-group suggestion from your measurements; you can change or turn it off.")
