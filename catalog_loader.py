"""Fashionpedia (CSV or JSON) catalog loader with explicit missing-field reporting.

DATASET TERMS NOTICE:
Fashionpedia annotations are released for academic/research use (check the official
Fashionpedia license and per-image Flickr/source licenses before storing, displaying,
or redistributing any dataset images). This loader imports structured garment metadata
only and NEVER invents missing occasion, fabric weight, or color values silently.
"""
from __future__ import annotations

import argparse
import csv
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

# Fashionpedia main garment categories -> TryOnIQ GarmentCategory.
# Garment parts (sleeve, pocket, collar, etc.) and accessories (shoe, bag, hat, etc.)
# are intentionally excluded and reported under incompatible_categories.
FASHIONPEDIA_CATEGORY_MAP: dict[str, GarmentCategory] = {
    "shirt, blouse": GarmentCategory.TOP,
    "top, t-shirt, sweatshirt": GarmentCategory.TOP,
    "sweater": GarmentCategory.TOP,
    "top": GarmentCategory.TOP,
    "blouse": GarmentCategory.TOP,
    "t-shirt": GarmentCategory.TOP,
    "pants": GarmentCategory.BOTTOM,
    "shorts": GarmentCategory.BOTTOM,
    "skirt": GarmentCategory.BOTTOM,
    "bottom": GarmentCategory.BOTTOM,
    "dress": GarmentCategory.DRESS,
    "jumpsuit": GarmentCategory.DRESS,  # One-piece garment mapped to DRESS per schemas.py
    "cardigan": GarmentCategory.OUTERWEAR,
    "jacket": GarmentCategory.OUTERWEAR,
    "vest": GarmentCategory.OUTERWEAR,
    "coat": GarmentCategory.OUTERWEAR,
    "cape": GarmentCategory.OUTERWEAR,
    "outerwear": GarmentCategory.OUTERWEAR,
}

# Fashionpedia attribute name -> TryOnIQ schema field value.
SILHOUETTE_ATTR_MAP: dict[str, Silhouette] = {
    "a-line": Silhouette.A_LINE,
    "a_line": Silhouette.A_LINE,
    "fitted": Silhouette.FITTED,
    "tight": Silhouette.FITTED,
    "slim": Silhouette.FITTED,
    "straight": Silhouette.STRAIGHT,
    "regular (fit)": Silhouette.STRAIGHT,
    "regular": Silhouette.STRAIGHT,
    "relaxed": Silhouette.RELAXED,
    "loose": Silhouette.RELAXED,
    "oversized": Silhouette.RELAXED,
    "baggy": Silhouette.RELAXED,
    "wrap": Silhouette.WRAP,
    "flared": Silhouette.FLARED,
    "fit and flare": Silhouette.FLARED,
    "peplum": Silhouette.FLARED,
    "structured": Silhouette.STRUCTURED,
    "tailored": Silhouette.STRUCTURED,
}

WAISTLINE_ATTR_MAP: dict[str, Waistline] = {
    "normal waist": Waistline.NATURAL,
    "natural": Waistline.NATURAL,
    "high waist": Waistline.HIGH,
    "high": Waistline.HIGH,
    "empire waistline": Waistline.EMPIRE,
    "empire": Waistline.EMPIRE,
    "drop waist": Waistline.DROP,
    "drop": Waistline.DROP,
    "no waistline": Waistline.NONE,
    "none": Waistline.NONE,
}

NECKLINE_ATTR_MAP: dict[str, Neckline] = {
    "crew": Neckline.CREW,
    "round": Neckline.CREW,
    "v-neck": Neckline.V_NECK,
    "v_neck": Neckline.V_NECK,
    "scoop": Neckline.SCOOP,
    "u-neck": Neckline.SCOOP,
    "square": Neckline.SQUARE,
    "boat": Neckline.BOAT,
    "boat neck": Neckline.BOAT,
    "collared": Neckline.COLLARED,
    "collar": Neckline.COLLARED,
    "shirt collar": Neckline.COLLARED,
    "off-the-shoulder": Neckline.OFF_SHOULDER,
    "off_shoulder": Neckline.OFF_SHOULDER,
    "turtleneck": Neckline.TURTLENECK,
    "high neck": Neckline.TURTLENECK,
    "not_applicable": Neckline.NOT_APPLICABLE,
}

SLEEVE_ATTR_MAP: dict[str, SleeveType] = {
    "sleeveless": SleeveType.SLEEVELESS,
    "short": SleeveType.SHORT,
    "short sleeve": SleeveType.SHORT,
    "three-quarter": SleeveType.THREE_QUARTER,
    "three_quarter": SleeveType.THREE_QUARTER,
    "3/4 sleeve": SleeveType.THREE_QUARTER,
    "long": SleeveType.LONG,
    "long sleeve": SleeveType.LONG,
    "puff": SleeveType.PUFF,
    "puff sleeve": SleeveType.PUFF,
    "not_applicable": SleeveType.NOT_APPLICABLE,
}


@dataclass
class SkippedRecord:
    source_id: str
    reason: str
    missing_fields: list[str] = field(default_factory=list)


@dataclass
class ImportedGarmentRecord:
    garment: Garment
    estimated_fields: list[str] = field(default_factory=list)
    unmapped_attributes: list[str] = field(default_factory=list)
    attribute_notes: str | None = None


@dataclass
class CatalogLoadReport:
    source_path: str
    source_format: str
    total_rows: int = 0
    loaded_count: int = 0
    skipped_rows: list[SkippedRecord] = field(default_factory=list)
    incompatible_categories: dict[str, int] = field(default_factory=dict)
    missing_optional_fields: dict[str, int] = field(default_factory=dict)
    estimated_fields_summary: dict[str, int] = field(default_factory=dict)
    unmapped_attributes: dict[str, int] = field(default_factory=dict)
    license_notice: str = (
        "Verify Fashionpedia dataset terms and per-image licenses before using or "
        "redistributing images. Fashionpedia lacks occasion, color_hex, and "
        "fabric_weight_gsm; provide explicit manual tags rather than inventing values."
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_path": self.source_path,
            "source_format": self.source_format,
            "total_rows": self.total_rows,
            "loaded_count": self.loaded_count,
            "skipped_count": len(self.skipped_rows),
            "skipped_rows": [
                {"source_id": s.source_id, "reason": s.reason, "missing_fields": s.missing_fields}
                for s in self.skipped_rows
            ],
            "incompatible_categories": self.incompatible_categories,
            "missing_optional_fields": self.missing_optional_fields,
            "estimated_fields_summary": self.estimated_fields_summary,
            "unmapped_attributes": self.unmapped_attributes,
            "license_notice": self.license_notice,
        }


def _parse_list_field(raw: Any) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, (list, tuple, set)):
        return [str(x).strip() for x in raw if str(x).strip()]
    text = str(raw).strip()
    if not text:
        return []
    if text.startswith("["):
        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):
                return [str(x).strip() for x in parsed if str(x).strip()]
        except json.JSONDecodeError:
            pass
    sep = ";" if ";" in text else "|" if "|" in text else ","
    return [part.strip() for part in text.split(sep) if part.strip()]


def _load_manual_tags(path: Path | None) -> dict[str, dict[str, Any]]:
    if path is None:
        return {}
    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return {str(k): v for k, v in data.items() if isinstance(v, dict)}
        if isinstance(data, list):
            out = {}
            for row in data:
                if isinstance(row, dict) and (row.get("sku") or row.get("id")):
                    out[str(row.get("sku") or row.get("id"))] = row
            return out
        raise ValueError("manual_tags JSON must be a dict keyed by sku/id or a list of dicts")
    if path.suffix.lower() == ".csv":
        out = {}
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                key = (row.get("sku") or row.get("id") or "").strip()
                if key:
                    out[key] = dict(row)
        return out
    raise ValueError(f"Unsupported manual_tags format: {path.suffix}")


def _extract_attributes(
    raw_attrs: list[str], category: GarmentCategory
) -> tuple[dict[str, Any], list[str]]:
    mapped: dict[str, Any] = {}
    unmapped: list[str] = []
    for attr in raw_attrs:
        key = attr.strip().lower()
        if not key:
            continue
        if key in SILHOUETTE_ATTR_MAP and "silhouette" not in mapped:
            mapped["silhouette"] = SILHOUETTE_ATTR_MAP[key]
        elif key in WAISTLINE_ATTR_MAP and "waistline" not in mapped:
            mapped["waistline"] = WAISTLINE_ATTR_MAP[key]
        elif key in NECKLINE_ATTR_MAP and category != GarmentCategory.BOTTOM and "neckline" not in mapped:
            mapped["neckline"] = NECKLINE_ATTR_MAP[key]
        elif key in SLEEVE_ATTR_MAP and category != GarmentCategory.BOTTOM and "sleeve_type" not in mapped:
            mapped["sleeve_type"] = SLEEVE_ATTR_MAP[key]
        else:
            unmapped.append(attr)
    return mapped, unmapped


def _convert_row(
    row: dict[str, Any],
    *,
    manual_tags: dict[str, dict[str, Any]],
    allow_estimated_defaults: bool,
    report: CatalogLoadReport,
) -> ImportedGarmentRecord | None:
    source_id = str(row.get("sku") or row.get("annotation_id") or row.get("id") or f"row-{report.total_rows}")
    tags = manual_tags.get(source_id) or manual_tags.get(str(row.get("id", ""))) or {}

    raw_cat = str(row.get("category_name") or row.get("category") or "").strip().lower()
    category = FASHIONPEDIA_CATEGORY_MAP.get(raw_cat)
    if category is None:
        label = raw_cat or "<empty>"
        report.incompatible_categories[label] = report.incompatible_categories.get(label, 0) + 1
        report.skipped_rows.append(
            SkippedRecord(source_id=source_id, reason=f"incompatible or unmapped category: {label}")
        )
        return None

    raw_attrs = _parse_list_field(row.get("attributes"))
    attr_mapped, unmapped = _extract_attributes(raw_attrs, category)
    for attr in unmapped:
        report.unmapped_attributes[attr] = report.unmapped_attributes.get(attr, 0) + 1

    # Explicit columns override attribute tokens when provided.
    for field_name, lookup in (
        ("silhouette", SILHOUETTE_ATTR_MAP),
        ("waistline", WAISTLINE_ATTR_MAP),
        ("neckline", NECKLINE_ATTR_MAP),
        ("sleeve_type", SLEEVE_ATTR_MAP),
    ):
        val = tags.get(field_name) or row.get(field_name)
        if val is not None and str(val).strip():
            norm = str(val).strip().lower()
            if norm in lookup:
                attr_mapped[field_name] = lookup[norm]
            else:
                attr_mapped[field_name] = norm

    estimated_fields: list[str] = []
    missing_required: list[str] = []

    color_hex = tags.get("color_hex") or tags.get("manual_color_hex") or row.get("color_hex") or row.get("manual_color_hex")
    if not color_hex or not str(color_hex).strip():
        if allow_estimated_defaults:
            color_hex = "#808080"
            estimated_fields.append("color_hex")
        else:
            missing_required.append("color_hex")

    raw_occasions = (
        tags.get("occasions")
        or tags.get("manual_occasions")
        or row.get("occasions")
        or row.get("manual_occasions")
    )
    occasions_list = _parse_list_field(raw_occasions)
    if not occasions_list:
        if allow_estimated_defaults:
            occasions_list = [Occasion.CASUAL.value]
            estimated_fields.append("occasions")
        else:
            missing_required.append("occasions")

    if "silhouette" not in attr_mapped:
        if allow_estimated_defaults:
            attr_mapped["silhouette"] = Silhouette.STRAIGHT
            estimated_fields.append("silhouette")
        else:
            missing_required.append("silhouette")

    if missing_required:
        report.skipped_rows.append(
            SkippedRecord(
                source_id=source_id,
                reason="missing required fields not present in Fashionpedia without manual tags",
                missing_fields=missing_required,
            )
        )
        return None

    raw_gsm = tags.get("fabric_weight_gsm") or row.get("fabric_weight_gsm")
    fabric_weight_gsm: int | None = None
    if raw_gsm is not None and str(raw_gsm).strip():
        try:
            fabric_weight_gsm = int(float(str(raw_gsm).strip()))
        except ValueError:
            report.skipped_rows.append(
                SkippedRecord(source_id=source_id, reason=f"invalid fabric_weight_gsm: {raw_gsm}")
            )
            return None
    else:
        report.missing_optional_fields["fabric_weight_gsm"] = (
            report.missing_optional_fields.get("fabric_weight_gsm", 0) + 1
        )

    sku = str(row.get("sku") or f"FP-{source_id}")[:80]
    name = str(tags.get("name") or row.get("name") or f"Fashionpedia {raw_cat} ({source_id})")[:160]
    active_raw = tags.get("active", row.get("active", True))
    active = active_raw if isinstance(active_raw, bool) else str(active_raw).strip().lower() not in {"false", "0", "no"}

    payload: dict[str, Any] = {
        "sku": sku,
        "name": name,
        "category": category,
        "color_hex": str(color_hex),
        "silhouette": attr_mapped["silhouette"],
        "waistline": attr_mapped.get("waistline", Waistline.NONE),
        "neckline": Neckline.NOT_APPLICABLE if category == GarmentCategory.BOTTOM else attr_mapped.get("neckline", Neckline.NOT_APPLICABLE),
        "sleeve_type": SleeveType.NOT_APPLICABLE if category == GarmentCategory.BOTTOM else attr_mapped.get("sleeve_type", SleeveType.NOT_APPLICABLE),
        "fabric_weight_gsm": fabric_weight_gsm,
        "occasions": {Occasion(o.lower()) for o in occasions_list},
        "active": active,
    }

    try:
        validated = GarmentCreate.model_validate(payload)
    except (ValidationError, ValueError) as exc:
        report.skipped_rows.append(SkippedRecord(source_id=source_id, reason=f"validation error: {exc}"))
        return None

    for est in estimated_fields:
        report.estimated_fields_summary[est] = report.estimated_fields_summary.get(est, 0) + 1

    notes_parts = []
    if estimated_fields:
        notes_parts.append(f"ESTIMATED (not from Fashionpedia): {', '.join(estimated_fields)}")
    if unmapped:
        notes_parts.append(f"Unmapped source attributes: {', '.join(unmapped[:8])}")
    notes = "; ".join(notes_parts) if notes_parts else None

    garment = Garment.model_validate({"id": deterministic_garment_id(validated.sku), **validated.model_dump()})
    return ImportedGarmentRecord(
        garment=garment,
        estimated_fields=estimated_fields,
        unmapped_attributes=unmapped,
        attribute_notes=notes,
    )


def _normalize_coco_json(data: dict[str, Any]) -> list[dict[str, Any]]:
    categories = {c["id"]: c.get("name", "") for c in data.get("categories", []) if isinstance(c, dict)}
    attributes = {a["id"]: a.get("name", "") for a in data.get("attributes", []) if isinstance(a, dict)}
    images = {img["id"]: img for img in data.get("images", []) if isinstance(img, dict)}
    rows = []
    for ann in data.get("annotations", []):
        if not isinstance(ann, dict):
            continue
        cat_id = ann.get("category_id")
        attr_ids = ann.get("attribute_ids") or []
        img = images.get(ann.get("image_id"), {})
        rows.append(
            {
                "id": ann.get("id"),
                "sku": ann.get("sku") or f"FP-{ann.get('image_id', 'img')}-{ann.get('id', 'ann')}",
                "name": ann.get("name") or img.get("file_name") or categories.get(cat_id, "Fashionpedia item"),
                "category_name": ann.get("category_name") or categories.get(cat_id, ""),
                "attributes": [attributes[aid] for aid in attr_ids if aid in attributes],
                "color_hex": ann.get("color_hex") or ann.get("manual_color_hex"),
                "occasions": ann.get("occasions") or ann.get("manual_occasions"),
                "fabric_weight_gsm": ann.get("fabric_weight_gsm"),
            }
        )
    return rows


def load_fashionpedia_catalog(
    source_path: Path,
    *,
    manual_tags_path: Path | None = None,
    manual_tags: dict[str, dict[str, Any]] | None = None,
    allow_estimated_defaults: bool = False,
) -> tuple[list[ImportedGarmentRecord], CatalogLoadReport]:
    """Load Fashionpedia CSV or JSON into validated Garment records + audit report."""
    if not source_path.exists():
        raise FileNotFoundError(f"Catalog source not found: {source_path}")

    suffix = source_path.suffix.lower()
    merged_tags = _load_manual_tags(manual_tags_path)
    if manual_tags:
        merged_tags.update({str(k): v for k, v in manual_tags.items()})

    if suffix == ".csv":
        with source_path.open("r", encoding="utf-8-sig", newline="") as f:
            raw_rows = [dict(r) for r in csv.DictReader(f)]
        source_format = "csv"
    elif suffix == ".json":
        data = json.loads(source_path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and "annotations" in data and "categories" in data:
            raw_rows = _normalize_coco_json(data)
            source_format = "fashionpedia_coco_json"
        elif isinstance(data, list):
            raw_rows = [r for r in data if isinstance(r, dict)]
            source_format = "json_list"
        else:
            raise ValueError("JSON catalog must be a Fashionpedia COCO dict or a list of garment dicts")
    else:
        raise ValueError(f"Unsupported catalog file format: {suffix} (expected .csv or .json)")

    report = CatalogLoadReport(
        source_path=str(source_path),
        source_format=source_format,
        total_rows=len(raw_rows),
    )
    loaded: list[ImportedGarmentRecord] = []
    for row in raw_rows:
        rec = _convert_row(
            row,
            manual_tags=merged_tags,
            allow_estimated_defaults=allow_estimated_defaults,
            report=report,
        )
        if rec is not None:
            loaded.append(rec)
    report.loaded_count = len(loaded)
    return loaded, report


def persist_imported_catalog(db: Session, records: list[ImportedGarmentRecord]) -> dict[str, int]:
    """Upsert imported Garment records into the garments table."""
    existing = {g.sku: g for g in db.scalars(select(GarmentORM)).all()}
    inserted, updated = 0, 0
    for rec in records:
        g = rec.garment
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
                    occasions=sorted(o.value for o in g.occasions),
                    active=g.active,
                    source="fashionpedia_import",
                    attribute_notes=rec.attribute_notes,
                    created_at=g.created_at,
                )
            )
            inserted += 1
        else:
            orm.name = g.name
            orm.category = g.category.value
            orm.color_hex = g.color_hex
            orm.silhouette = g.silhouette.value
            orm.waistline = g.waistline.value
            orm.neckline = g.neckline.value
            orm.sleeve_type = g.sleeve_type.value
            orm.fabric_weight_gsm = g.fabric_weight_gsm
            orm.occasions = sorted(o.value for o in g.occasions)
            orm.active = g.active
            orm.source = "fashionpedia_import"
            orm.attribute_notes = rec.attribute_notes
            updated += 1
    db.commit()
    return {"inserted": inserted, "updated": updated}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Path to Fashionpedia CSV or JSON file")
    parser.add_argument("--manual-tags", type=Path, default=None, help="Optional CSV/JSON sidecar with manual color_hex/occasions/fabric_weight_gsm")
    parser.add_argument("--allow-estimated-defaults", action="store_true", help="Allow clearly-marked fallback estimates for missing color_hex/occasions/silhouette")
    parser.add_argument("--persist", action="store_true", help="Upsert loaded garments into the configured database")
    args = parser.parse_args()

    records, report = load_fashionpedia_catalog(
        args.source,
        manual_tags_path=args.manual_tags,
        allow_estimated_defaults=args.allow_estimated_defaults,
    )
    if args.persist and records:
        from database import SessionLocal
        from init_db import ensure_schema

        ensure_schema()
        with SessionLocal() as db:
            db_stats = persist_imported_catalog(db, records)
            print("Database upsert:", json.dumps(db_stats))
    print(json.dumps(report.to_dict(), indent=2))


if __name__ == "__main__":
    main()
