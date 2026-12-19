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
