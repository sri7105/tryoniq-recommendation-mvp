"""Clamped taste-vector updates; bad-fit feedback is kept strictly separate from style taste."""
import config as C
from schemas import FeedbackType, Garment, Neckline


def update_taste_vector(vector: dict[str, float], event: FeedbackType, garment: Garment) -> dict[str, float]:
    """Return updated clamped garment-attribute preferences; bad fit is separate."""
    out = dict(vector)
    if event == FeedbackType.BAD_FIT:
        key = f"body_fit:{garment.silhouette.value}"
        out[key] = round(max(C.TASTE_MIN, min(C.TASTE_MAX, out.get(key, 0.0) - C.FEEDBACK_RATE)), 4)
        return out

    delta = C.FEEDBACK_RATE if event == FeedbackType.LOVE_IT else -C.FEEDBACK_RATE
    keys = [f"color:{garment.color_hex}", f"silhouette:{garment.silhouette.value}"]
    if garment.neckline != Neckline.NOT_APPLICABLE:
        keys.append(f"neckline:{garment.neckline.value}")
    for key in keys:
        out[key] = round(max(C.TASTE_MIN, min(C.TASTE_MAX, out.get(key, 0.0) + delta)), 4)
    return out
