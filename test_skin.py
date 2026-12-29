import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import numpy as np
from skimage.color import rgb2lab
import skin_analysis as S

def lab_of(hexc): return S.hex_to_lab(hexc)

def test_no_face_rejected():
    r = S.analyze(np.full((400, 400, 3), 128, np.uint8))
    assert not r.ok and "No face" in r.errors[0]

def test_classify_samples():
    # representative skin hexes (approx): (hex, expected undertone, expected depth)
    cases = [("#F1C9A5", None, "Fair"), ("#C68642", None, "Medium"), ("#5C3A21", None, "Deep")]
    for hx, _, depth in cases:
        L, a, b = lab_of(hx)
        _, ita, ut, d = S.classify(L, a, b)
        print(hx, round(L,1), round(a,1), round(b,1), "hue", round(np.degrees(np.arctan2(b,a)),1), ut, d)
        assert d == depth, (hx, d)

def test_gray_world_fixes_cast():
    base = np.full((100, 100, 3), (150, 170, 190), np.uint8)    # neutral-ish BGR
    cast = np.clip(base.astype(float) * (0.7, 1.0, 1.3), 0, 255).astype(np.uint8)  # yellow/orange cast
    out, gain = S.gray_world(cast)
    spread_before = cast.reshape(-1,3).mean(0).std(); spread_after = out.reshape(-1,3).mean(0).std()
    assert spread_after < spread_before and gain > 1

def test_color_score_ordering():
    warm_deep = [("Autumn", 1.0), ("Spring", 0.3)]
    s_good, _ = S.color_score("#C1440E", warm_deep)   # terracotta
    s_bad, _ = S.color_score("#00FFFF", warm_deep)    # neon cyan
    assert s_good > s_bad and s_good > 0.9, (s_good, s_bad)

if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"): f(); print("PASS", n)


def test_face_shape_ratios():
    from face_shape import (
        CHIN,
        FACE_LEFT,
        FACE_RIGHT,
        FOREHEAD_LEFT,
        FOREHEAD_RIGHT,
        FOREHEAD_TOP,
        JAW_LEFT,
        JAW_RIGHT,
        classify_face_mesh,
    )
    from schemas import FaceShape

    def make_pts(face_len, face_w, forehead_w, jaw_w):
        pts = np.zeros((468, 2), dtype=float)
        pts[FOREHEAD_TOP] = [200.0, 200.0 - face_len / 2]
        pts[CHIN] = [200.0, 200.0 + face_len / 2]
        pts[FACE_LEFT] = [200.0 - face_w / 2, 200.0]
        pts[FACE_RIGHT] = [200.0 + face_w / 2, 200.0]
        pts[FOREHEAD_LEFT] = [200.0 - forehead_w / 2, 160.0]
        pts[FOREHEAD_RIGHT] = [200.0 + forehead_w / 2, 160.0]
        pts[JAW_LEFT] = [200.0 - jaw_w / 2, 240.0]
        pts[JAW_RIGHT] = [200.0 + jaw_w / 2, 240.0]
        return pts

    assert classify_face_mesh(make_pts(130, 100, 100, 72)).face_shape == FaceShape.HEART
    assert classify_face_mesh(make_pts(105, 100, 95, 85)).face_shape == FaceShape.ROUND
    assert classify_face_mesh(make_pts(115, 100, 95, 95)).face_shape == FaceShape.SQUARE
    assert classify_face_mesh(make_pts(135, 100, 95, 86)).face_shape == FaceShape.OVAL
