import json
from pathlib import Path

from sqlalchemy import select

from catalog_loader import load_fashionpedia_catalog, persist_imported_catalog
from database import create_db_engine
from models import Base, GarmentORM
from schemas import GarmentCategory, Occasion


def test_fashionpedia_coco_json_loader_reports_missing_and_incompatible(tmp_path: Path):
    coco = {
        "images": [{"id": 1, "file_name": "sample_top.jpg"}],
        "categories": [
            {"id": 1, "name": "shirt, blouse"},
            {"id": 2, "name": "pants"},
            {"id": 3, "name": "shoe"},
            {"id": 4, "name": "pocket"},
        ],
        "attributes": [
            {"id": 10, "name": "wrap"},
            {"id": 11, "name": "v-neck"},
            {"id": 12, "name": "short sleeve"},
            {"id": 13, "name": "floral_print_unmapped"},
        ],
        "annotations": [
            {"id": 101, "image_id": 1, "category_id": 1, "attribute_ids": [10, 11, 12, 13]},
            {"id": 102, "image_id": 1, "category_id": 2, "attribute_ids": []},
            {"id": 103, "image_id": 1, "category_id": 3, "attribute_ids": []},
            {"id": 104, "image_id": 1, "category_id": 4, "attribute_ids": []},
        ],
    }
    src = tmp_path / "fp.json"
    src.write_text(json.dumps(coco), encoding="utf-8")

    # Strict mode: missing color_hex and occasions are NOT invented -> skipped with reasons.
    records, report = load_fashionpedia_catalog(src, allow_estimated_defaults=False)
    assert records == []
    assert report.loaded_count == 0
    assert report.incompatible_categories == {"shoe": 1, "pocket": 1}
    assert len(report.skipped_rows) == 4
    assert "color_hex" in report.skipped_rows[0].missing_fields
    assert "occasions" in report.skipped_rows[0].missing_fields

    # With explicit manual tags for annotation 101: loads cleanly and preserves unmapped report.
    tags = {
        "FP-1-101": {
            "color_hex": "#C1440E",
            "occasions": ["casual", "festive"],
            "fabric_weight_gsm": 150,
        }
    }
    records2, report2 = load_fashionpedia_catalog(src, manual_tags=tags)
    assert len(records2) == 1
    g = records2[0].garment
    assert g.category == GarmentCategory.TOP
    assert g.color_hex == "#C1440E"
    assert g.occasions == {Occasion.CASUAL, Occasion.FESTIVE}
    assert report2.unmapped_attributes == {"floral_print_unmapped": 1}


def test_fashionpedia_csv_loader_estimated_defaults_and_db_upsert(tmp_path: Path):
    csv_path = tmp_path / "fp.csv"
    csv_path.write_text(
        "id,name,category_name,attributes,color_hex,occasions\n"
        "201,Linen trousers,pants,\"straight;high waist\",#808000,\"work;casual\"\n"
        "202,Missing tags dress,dress,\"a-line;scoop\",,\n",
        encoding="utf-8",
    )

    records, report = load_fashionpedia_catalog(csv_path, allow_estimated_defaults=True)
    assert len(records) == 2
    assert report.estimated_fields_summary == {"color_hex": 1, "occasions": 1}
    assert records[0].estimated_fields == []
    assert "ESTIMATED" in (records[1].attribute_notes or "")

    db_file = tmp_path / "test_loader.db"
    eng = create_db_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(bind=eng)
    from sqlalchemy.orm import Session

    with Session(eng) as db:
        stats = persist_imported_catalog(db, records)
        assert stats == {"inserted": 2, "updated": 0}
        rows = db.scalars(select(GarmentORM)).all()
        assert len(rows) == 2
        assert all(r.source == "fashionpedia_import" for r in rows)
