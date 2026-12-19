"""Curated illustrative catalog (36 items) for local demos.

NOTE: These are illustrative demo garments with manually authored attributes
(not Fashionpedia imports or reviewed retail merchandise). Replace with reviewed
product metadata before any production pilot.
"""
from uuid import UUID, uuid5, NAMESPACE_DNS

from schemas import Garment


def deterministic_garment_id(sku: str) -> UUID:
    """Return a stable UUID5 for a catalog SKU so feedback/DB links survive restarts."""
    return uuid5(NAMESPACE_DNS, f"tryoniq:garment:{sku}")


SEED_ROWS = [
    # ---- Tops (10) ----
    dict(sku="DEMO-TOP-001", name="Terracotta wrap top", category="top", color_hex="#C1440E", silhouette="wrap", waistline="natural", neckline="v_neck", sleeve_type="short", fabric_weight_gsm=150, occasions=["casual", "festive"]),
    dict(sku="DEMO-TOP-002", name="Cobalt fitted crew tee", category="top", color_hex="#0F52BA", silhouette="fitted", waistline="none", neckline="crew", sleeve_type="short", fabric_weight_gsm=160, occasions=["casual", "work"]),
    dict(sku="DEMO-TOP-003", name="Coral puff-sleeve blouse", category="top", color_hex="#FF7F50", silhouette="relaxed", waistline="none", neckline="square", sleeve_type="puff", fabric_weight_gsm=130, occasions=["casual", "party", "festive"]),
    dict(sku="DEMO-TOP-004", name="Powder blue collared shirt", category="top", color_hex="#B0C4DE", silhouette="straight", waistline="none", neckline="collared", sleeve_type="long", fabric_weight_gsm=145, occasions=["work", "formal"]),
    dict(sku="DEMO-TOP-005", name="Mustard scoop-neck kurta top", category="top", color_hex="#E9C46A", silhouette="a_line", waistline="empire", neckline="scoop", sleeve_type="three_quarter", fabric_weight_gsm=135, occasions=["casual", "festive", "work"]),
    dict(sku="DEMO-TOP-006", name="Emerald silk-blend wrap blouse", category="top", color_hex="#50C878", silhouette="wrap", waistline="natural", neckline="v_neck", sleeve_type="three_quarter", fabric_weight_gsm=120, occasions=["festive", "party", "work"]),
    dict(sku="DEMO-TOP-007", name="Crisp white boat-neck top", category="top", color_hex="#FFFFFF", silhouette="fitted", waistline="none", neckline="boat", sleeve_type="three_quarter", fabric_weight_gsm=170, occasions=["work", "formal", "casual"]),
    dict(sku="DEMO-TOP-008", name="Dusty rose relaxed tunic", category="top", color_hex="#E8A0BF", silhouette="relaxed", waistline="drop", neckline="v_neck", sleeve_type="short", fabric_weight_gsm=140, occasions=["casual", "work"]),
    dict(sku="DEMO-TOP-009", name="Crimson sleeveless halter-scoop tank", category="top", color_hex="#DC143C", silhouette="fitted", waistline="none", neckline="scoop", sleeve_type="sleeveless", fabric_weight_gsm=180, occasions=["party", "active", "casual"]),
    dict(sku="DEMO-TOP-010", name="Sage ribbed turtleneck", category="top", color_hex="#9FB8AD", silhouette="fitted", waistline="none", neckline="turtleneck", sleeve_type="long", fabric_weight_gsm=230, occasions=["work", "casual"]),

    # ---- Bottoms (10) ----
    dict(sku="DEMO-BOT-001", name="Olive straight trousers", category="bottom", color_hex="#808000", silhouette="straight", waistline="natural", fabric_weight_gsm=220, occasions=["work", "casual"]),
    dict(sku="DEMO-BOT-002", name="Black high-waist A-line skirt", category="bottom", color_hex="#000000", silhouette="a_line", waistline="high", fabric_weight_gsm=180, occasions=["work", "formal", "party"]),
    dict(sku="DEMO-BOT-003", name="Camel wide-leg flared palazzos", category="bottom", color_hex="#CC7722", silhouette="flared", waistline="high", fabric_weight_gsm=190, occasions=["casual", "festive", "work"]),
    dict(sku="DEMO-BOT-004", name="Slate tailored pencil trousers", category="bottom", color_hex="#708090", silhouette="structured", waistline="natural", fabric_weight_gsm=240, occasions=["work", "formal"]),
    dict(sku="DEMO-BOT-005", name="Indigo relaxed chino pants", category="bottom", color_hex="#4B0082", silhouette="relaxed", waistline="natural", fabric_weight_gsm=250, occasions=["casual", "work"]),
    dict(sku="DEMO-BOT-006", name="Saddle brown pleated midi skirt", category="bottom", color_hex="#8B4513", silhouette="flared", waistline="high", fabric_weight_gsm=175, occasions=["casual", "festive", "work"]),
    dict(sku="DEMO-BOT-007", name="Off-white linen straight pants", category="bottom", color_hex="#F7DC6F", silhouette="straight", waistline="natural", fabric_weight_gsm=185, occasions=["casual", "festive"]),
    dict(sku="DEMO-BOT-008", name="Charcoal fitted active leggings", category="bottom", color_hex="#1F2421", silhouette="fitted", waistline="high", fabric_weight_gsm=260, occasions=["active", "casual"]),
    dict(sku="DEMO-BOT-009", name="Powder blue tailored culottes", category="bottom", color_hex="#B0E0E6", silhouette="a_line", waistline="high", fabric_weight_gsm=200, occasions=["casual", "work"]),
    dict(sku="DEMO-BOT-010", name="Espresso structured formal trousers", category="bottom", color_hex="#5C3A21", silhouette="structured", waistline="natural", fabric_weight_gsm=250, occasions=["work", "formal"]),

    # ---- Dresses (8) ----
    dict(sku="DEMO-DRS-001", name="Coral square-neck A-line dress", category="dress", color_hex="#FF7F50", silhouette="a_line", waistline="natural", neckline="square", sleeve_type="short", fabric_weight_gsm=140, occasions=["casual", "party"]),
    dict(sku="DEMO-DRS-002", name="Magenta V-neck wrap midi dress", category="dress", color_hex="#C71585", silhouette="wrap", waistline="natural", neckline="v_neck", sleeve_type="three_quarter", fabric_weight_gsm=155, occasions=["party", "festive", "work"]),
    dict(sku="DEMO-DRS-003", name="Lilac empire-waist flared dress", category="dress", color_hex="#C9A0DC", silhouette="flared", waistline="empire", neckline="scoop", sleeve_type="puff", fabric_weight_gsm=130, occasions=["casual", "party", "festive"]),
    dict(sku="DEMO-DRS-004", name="Navy structured sheath dress", category="dress", color_hex="#0F52BA", silhouette="structured", waistline="natural", neckline="boat", sleeve_type="sleeveless", fabric_weight_gsm=210, occasions=["work", "formal"]),
    dict(sku="DEMO-DRS-005", name="Ochre shirt-collar midi dress", category="dress", color_hex="#B8860B", silhouette="straight", waistline="natural", neckline="collared", sleeve_type="short", fabric_weight_gsm=165, occasions=["work", "casual"]),
    dict(sku="DEMO-DRS-006", name="Turquoise off-shoulder resort dress", category="dress", color_hex="#40E0D0", silhouette="flared", waistline="empire", neckline="off_shoulder", sleeve_type="sleeveless", fabric_weight_gsm=120, occasions=["casual", "party"]),
    dict(sku="DEMO-DRS-007", name="Ruby flared festive anarkali dress", category="dress", color_hex="#DC143C", silhouette="flared", waistline="empire", neckline="v_neck", sleeve_type="three_quarter", fabric_weight_gsm=145, occasions=["festive", "party", "formal"]),
    dict(sku="DEMO-DRS-008", name="Mint relaxed cotton sundress", category="dress", color_hex="#98D98E", silhouette="relaxed", waistline="drop", neckline="scoop", sleeve_type="sleeveless", fabric_weight_gsm=135, occasions=["casual"]),

    # ---- Outerwear (8) ----
    dict(sku="DEMO-OUT-001", name="Indigo relaxed collared jacket", category="outerwear", color_hex="#4B0082", silhouette="relaxed", waistline="none", neckline="collared", sleeve_type="long", fabric_weight_gsm=300, occasions=["casual", "work"]),
    dict(sku="DEMO-OUT-002", name="Black structured tailored blazer", category="outerwear", color_hex="#000000", silhouette="structured", waistline="natural", neckline="v_neck", sleeve_type="long", fabric_weight_gsm=290, occasions=["work", "formal", "party"]),
    dict(sku="DEMO-OUT-003", name="Peach cropped wrap cardigan", category="outerwear", color_hex="#F4A261", silhouette="wrap", waistline="natural", neckline="v_neck", sleeve_type="long", fabric_weight_gsm=240, occasions=["casual", "work"]),
    dict(sku="DEMO-OUT-004", name="Sienna Nehru-collar festive waistcoat", category="outerwear", color_hex="#A0522D", silhouette="structured", waistline="none", neckline="collared", sleeve_type="sleeveless", fabric_weight_gsm=260, occasions=["festive", "formal", "work"]),
    dict(sku="DEMO-OUT-005", name="Sky blue lightweight zip track jacket", category="outerwear", color_hex="#7FB3D5", silhouette="fitted", waistline="none", neckline="collared", sleeve_type="long", fabric_weight_gsm=210, occasions=["active", "casual"]),
    dict(sku="DEMO-OUT-006", name="Thistle open-front draped shrug", category="outerwear", color_hex="#D8BFD8", silhouette="relaxed", waistline="none", neckline="v_neck", sleeve_type="three_quarter", fabric_weight_gsm=180, occasions=["casual", "festive"]),
    dict(sku="DEMO-OUT-007", name="Moss utility overshirt jacket", category="outerwear", color_hex="#6B8E23", silhouette="straight", waistline="none", neckline="collared", sleeve_type="long", fabric_weight_gsm=280, occasions=["casual"]),
    dict(sku="DEMO-OUT-008", name="Blush tailored trench coat", category="outerwear", color_hex="#F4C2C2", silhouette="a_line", waistline="natural", neckline="collared", sleeve_type="long", fabric_weight_gsm=320, occasions=["work", "formal", "casual"]),
]


def seed_catalog() -> list[Garment]:
    return [
        Garment.model_validate({"id": deterministic_garment_id(row["sku"]), **row})
        for row in SEED_ROWS
    ]


if __name__ == "__main__":
    print(f"Validated {len(seed_catalog())} illustrative garments")
