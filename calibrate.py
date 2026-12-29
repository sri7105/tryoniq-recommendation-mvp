"""Report skin-pipeline measurements for a folder; does not infer labels."""
import argparse, csv
from pathlib import Path
import cv2
import numpy as np
import skin_analysis as S


def inspect_photo(path: Path) -> dict:
    img = cv2.imread(str(path))
    if img is None:
        return {"photo": path.name, "quality_ok": False, "errors": "unreadable image"}
    faces = S._landmarks(img)
    if len(faces) != 1:
        return {"photo": path.name, "quality_ok": False,
                "errors": "; ".join(["no face" if not faces else "multiple faces"])}
    errors, warnings, _diag = S.quality_gate(img, faces[0])
    patches = S.skin_pixels(img, faces[0])
    if not patches:
        return {"photo": path.name, "quality_ok": not errors,
                "errors": "; ".join(errors), "warnings": "; ".join(warnings),
                "patches_kept": 0, "patch_pixels": ""}
    med = np.median(np.array([np.median(p, axis=0) for p in patches]), axis=0)
    hue, ita, _, _ = S.classify(*med)
    _, gain = S.gray_world(img)
    return {"photo": path.name, "quality_ok": not errors, "errors": "; ".join(errors),
            "warnings": "; ".join(warnings), "hue_angle": round(hue, 2), "ita": round(ita, 2),
            "patches_kept": len(patches), "patch_pixels": ",".join(map(str, map(len, patches))),
            "wb_gain_whole_image_diagnostic": round(gain, 3)}


def terciles(values):
    values = np.asarray([x for x in values if x is not None], dtype=float)
    if not len(values): return None
    return [round(float(x), 2) for x in np.percentile(values, [33.333, 66.667])]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("photo_folder", type=Path)
    ap.add_argument("--output", type=Path, default=Path("calibration_report.csv"))
    args = ap.parse_args()
    rows = [inspect_photo(p) for p in sorted(args.photo_folder.iterdir())
            if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}]
    if not rows:
        ap.error("photo folder contains no supported images")
    with args.output.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=sorted(set().union(*(r.keys() for r in rows))))
        writer.writeheader(); writer.writerows(rows)
    print(f"Wrote {len(rows)} photo records to {args.output}")
    print("Relative sample terciles (not validated standards):")
    for key in ("hue_angle", "ita"):
        print(f"  {key}: {terciles([r.get(key) for r in rows])}")
    print("WB values are whole-image diagnostics; no calibration is applied automatically.")


if __name__ == "__main__": main()
