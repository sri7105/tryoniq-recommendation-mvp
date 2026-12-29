"""Loader for the open-source Myntra Fashion Product Dataset (styles.csv + images.csv).

Expected source columns in styles.csv:
  id, gender, masterCategory, subCategory, articleType, baseColour, season, year, usage, productDisplayName
Optional images.csv:
  filename (e.g. "15970.jpg"), link (product image URL)

Note: styles.csv does NOT include silhouette, waistline, neckline, sleeve_type, or
fabric_weight_gsm. By default, missing structural attributes use category-safe
defaults and are explicitly recorded in `attribute_notes` (never presented as
lab-measured ground truth). Check Kaggle/dataset license terms before redistributing images.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from catalog_seed import deterministic_garment_id
from models import GarmentORM
from schemas import (
    Garment,
    GarmentCategory,
    GarmentCreate,
    Neckline,
    Occasion,
    Silhouette,
    SleeveType,
    Waistline,
)

ARTICLE_TYPE_TO_CATEGORY: dict[str, GarmentCategory] = {
    "tops": GarmentCategory.TOP,
    "top": GarmentCategory.TOP,
    "shirts": GarmentCategory.TOP,
    "tshirts": GarmentCategory.TOP,
    "kurtas": GarmentCategory.TOP,
    "kurtis": GarmentCategory.TOP,
    "tunics": GarmentCategory.TOP,
    "sweaters": GarmentCategory.TOP,
    "sweatshirts": GarmentCategory.TOP,
    "camisoles": GarmentCategory.TOP,
    "jeans": GarmentCategory.BOTTOM,
    "trousers": GarmentCategory.BOTTOM,
    "skirts": GarmentCategory.BOTTOM,
    "shorts": GarmentCategory.BOTTOM,
    "leggings": GarmentCategory.BOTTOM,
    "track pants": GarmentCategory.BOTTOM,
    "capris": GarmentCategory.BOTTOM,
    "palazzos": GarmentCategory.BOTTOM,
    "churidar": GarmentCategory.BOTTOM,
    "salwar": GarmentCategory.BOTTOM,
    "dresses": GarmentCategory.DRESS,
    "jumpsuit": GarmentCategory.DRESS,
    "rompers": GarmentCategory.DRESS,
    "sarees": GarmentCategory.DRESS,
    "jackets": GarmentCategory.OUTERWEAR,
    "blazers": GarmentCategory.OUTERWEAR,
    "coats": GarmentCategory.OUTERWEAR,
    "shrug": GarmentCategory.OUTERWEAR,
    "waistcoat": GarmentCategory.OUTERWEAR,
    "nehru jackets": GarmentCategory.OUTERWEAR,
}

BASE_COLOUR_TO_HEX: dict[str, str] = {
    "black": "#000000",
    "white": "#FFFFFF",
    "off white": "#F5F5F0",
    "cream": "#FFFDD0",
    "beige": "#F5F5DC",
    "grey": "#708090",
    "charcoal": "#36454F",
    "silver": "#C0C0C0",
    "blue": "#0F52BA",
    "navy blue": "#000080",
    "turquoise blue": "#40E0D0",
    "teal": "#008080",
    "green": "#50C878",
    "olive": "#808000",
    "sea green": "#2E8B57",
    "lime green": "#32CD32",
    "red": "#DC143C",
    "maroon": "#800000",
    "burgundy": "#800020",
    "rust": "#C1440E",
    "orange": "#FF7F50",
    "peach": "#F4A261",
    "coral": "#FF7F50",
    "pink": "#E8A0BF",
    "magenta": "#C71585",
    "rose": "#F4C2C2",
    "purple": "#4B0082",
    "lavender": "#C9A0DC",
    "mauve": "#D8BFD8",
    "yellow": "#F7DC6F",
    "mustard": "#E9C46A",
    "gold": "#B8860B",
    "brown": "#8B4513",
    "tan": "#CC7722",
    "coffee brown": "#5C3A21",
    "khaki": "#C3B091",
}

USAGE_TO_OCCASIONS: dict[str, set[Occasion]] = {
    "casual": {Occasion.CASUAL},
    "ethnic": {Occasion.FESTIVE},
    "formal": {Occasion.FORMAL, Occasion.WORK},
    "smart casual": {Occasion.CASUAL, Occasion.WORK},
    "party": {Occasion.PARTY},
    "sports": {Occasion.ACTIVE},
}


@dataclass
class MyntraLoadReport:
    total_rows: int = 0
    loaded_count: int = 0
    skipped_non_apparel: int = 0
    skipped_missing_fields: int = 0
    unmapped_colours: dict[str, int] = field(default_factory=dict)
    unmapped_usages: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_rows": self.total_rows,
            "loaded_count": self.loaded_count,
            "skipped_non_apparel": self.skipped_non_apparel,
            "skipped_missing_fields": self.skipped_missing_fields,
            "unmapped_colours": self.unmapped_colours,
            "unmapped_usages": self.unmapped_usages,
        }


def parse_images_csv(text: str) -> dict[str, str]:
    """Map product ID (from filename like '15970.jpg') -> image URL."""
    out: dict[str, str] = {}
    reader = csv.DictReader(io.StringIO(text))
    for row in reader:
        fname = (row.get("filename") or "").strip()
        link = (row.get("link") or "").strip()
        if fname and link:
            pid = fname.rsplit(".", 1)[0]
            out[pid] = link
    return out


def load_myntra_styles_csv(
    styles_csv_text: str,
    *,
    images_map: dict[str, str] | None = None,
    limit: int = 200,
) -> tuple[list[tuple[Garment, str]], MyntraLoadReport]:
    """Parse Myntra Fashion Product Dataset styles.csv into validated Garments."""
    images_map = images_map or {}
    reader = csv.DictReader(io.StringIO(styles_csv_text))
    report = MyntraLoadReport()
    loaded: list[tuple[Garment, str]] = []

    for row in reader:
        if len(loaded) >= limit:
            break
        report.total_rows += 1
        pid = str(row.get("id") or "").strip()
        article = str(row.get("articleType") or "").strip().lower()
        category = ARTICLE_TYPE_TO_CATEGORY.get(article)
        if category is None:
            report.skipped_non_apparel += 1
            continue

        raw_colour = str(row.get("baseColour") or "").strip().lower()
        color_hex = BASE_COLOUR_TO_HEX.get(raw_colour)
        if color_hex is None:
            if raw_colour:
                report.unmapped_colours[raw_colour] = report.unmapped_colours.get(raw_colour, 0) + 1
            report.skipped_missing_fields += 1
            continue

        raw_usage = str(row.get("usage") or "").strip().lower()
        occasions = USAGE_TO_OCCASIONS.get(raw_usage)
        if not occasions:
            if raw_usage:
                report.unmapped_usages[raw_usage] = report.unmapped_usages.get(raw_usage, 0) + 1
            report.skipped_missing_fields += 1
            continue

        name = str(row.get("productDisplayName") or f"{raw_colour} {article}").strip()[:160]
        if not pid or not name:
            report.skipped_missing_fields += 1
            continue

        sku = f"MYN-{pid}"[:80]
        raw_season = str(row.get("season") or "").strip()
        weather_season = raw_season[:32] if raw_season and raw_season.lower() != "na" else None
        silhouette = Silhouette.A_LINE if category == GarmentCategory.DRESS else Silhouette.STRAIGHT
        neckline = Neckline.NOT_APPLICABLE if category == GarmentCategory.BOTTOM else Neckline.CREW
        if category == GarmentCategory.BOTTOM:
            sleeve_type = SleeveType.NOT_APPLICABLE
        elif article in {"sweaters", "sweatshirts", "jackets", "coats", "blazers"}:
            sleeve_type = SleeveType.LONG
        else:
            sleeve_type = SleeveType.SHORT

        try:
            validated = GarmentCreate.model_validate(
                {
                    "sku": sku,
                    "name": name,
                    "category": category,
                    "color_hex": color_hex,
                    "silhouette": silhouette,
                    "waistline": Waistline.NONE,
                    "neckline": neckline,
                    "sleeve_type": sleeve_type,
                    "fabric_weight_gsm": None,
                    "weather_season": weather_season,
                    "occasions": occasions,
                    "image_url": images_map.get(pid),
                    "active": True,
                }
            )
        except ValidationError:
            report.skipped_missing_fields += 1
            continue

        garment = Garment.model_validate(
            {"id": deterministic_garment_id(validated.sku), **validated.model_dump()}
        )
        note = (
            f"Myntra dataset ({article}, {raw_colour}, {raw_usage}); "
            "structural defaults applied for unannotated silhouette/neckline/sleeve"
        )
        loaded.append((garment, note))

    report.loaded_count = len(loaded)
    return loaded, report


def persist_myntra_records(db: Session, records: list[tuple[Garment, str]]) -> dict[str, int]:
    """Upsert imported Myntra dataset garments into garments table."""
    existing = {g.sku: g for g in db.scalars(select(GarmentORM)).all()}
    inserted, updated = 0, 0
    for g, note in records:
        orm = existing.get(g.sku)
        if orm is None:
            db.add(
                GarmentORM(
                    id=g.id,
                    sku=g.sku,
                    name=g.name,
                    category=g.category.value,
                    color_hex=g.color_hex,
                    silhouette=g.silhouette.value,
                    waistline=g.waistline.value,
                    neckline=g.neckline.value,
                    sleeve_type=g.sleeve_type.value,
                    fabric_weight_gsm=g.fabric_weight_gsm,
                    weather_season=g.weather_season,
                    occasions=sorted(o.value for o in g.occasions),
                    image_url=g.image_url,
                    active=g.active,
                    source="myntra_dataset",
                    attribute_notes=note,
                    created_at=g.created_at,
                )
            )
            inserted += 1
        else:
            orm.name = g.name
            orm.color_hex = g.color_hex
            orm.sleeve_type = g.sleeve_type.value
            orm.weather_season = g.weather_season
            orm.occasions = sorted(o.value for o in g.occasions)
            if g.image_url:
                orm.image_url = g.image_url
            orm.attribute_notes = note
            updated += 1
    db.commit()
    return {"inserted": inserted, "updated": updated}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Path to styles.csv or a folder containing styles.csv / CSV files")
    parser.add_argument("--images-csv", type=Path, default=None, help="Optional images.csv (auto-detected if source is a folder)")
    parser.add_argument("--limit", type=int, default=200)
    parser.add_argument("--persist", action="store_true")
    args = parser.parse_args()

    source: Path = args.source
    if not source.exists():
        parser.error(f"Source not found: {source}")

    images_csv = args.images_csv
    if source.is_dir():
        if images_csv is None and (source / "images.csv").exists():
            images_csv = source / "images.csv"
        if (source / "styles.csv").exists():
            csv_files = [source / "styles.csv"]
        else:
            csv_files = sorted(
                p for p in source.glob("*.csv")
                if p.name.lower() not in {"images.csv", "calibration_report.csv"}
            )
        if not csv_files:
            parser.error(f"No styles.csv or catalog CSV files found in folder: {source}")
    else:
        csv_files = [source]

    images_map = parse_images_csv(images_csv.read_text(encoding="utf-8-sig", errors="replace")) if images_csv else {}
    all_records: list[tuple[Garment, str]] = []
    reports: list[dict[str, Any]] = []
    for csv_path in csv_files:
        remaining = max(0, args.limit - len(all_records))
        if remaining == 0:
            break
        records, report = load_myntra_styles_csv(
            csv_path.read_text(encoding="utf-8-sig", errors="replace"),
            images_map=images_map,
            limit=remaining,
        )
        all_records.extend(records)
        rep = report.to_dict()
        rep["file"] = csv_path.name
        reports.append(rep)

    out: dict[str, Any] = {"files": reports, "total_loaded": len(all_records)}
    if args.persist and all_records:
        from database import SessionLocal
        from init_db import ensure_schema

        ensure_schema()
        with SessionLocal() as db:
            out["db"] = persist_myntra_records(db, all_records)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
