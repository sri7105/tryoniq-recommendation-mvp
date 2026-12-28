"""Build outbound store search and direct product links for recommended garments."""
from __future__ import annotations

import re
from urllib.parse import quote_plus

from schemas import Garment, GarmentCategory

_CATEGORY_TERM = {
    GarmentCategory.TOP: "top",
    GarmentCategory.BOTTOM: "trousers skirt",
    GarmentCategory.DRESS: "dress",
    GarmentCategory.OUTERWEAR: "jacket",
}


def build_search_query(garment: Garment) -> str:
    """Create a clean search query from garment name and key style attributes."""
    name_clean = garment.name.strip()
    parts = [name_clean]
    if garment.neckline.value != "not_applicable":
        neck_word = garment.neckline.value.replace("_", " ")
        if neck_word.lower() not in name_clean.lower():
            parts.append(neck_word)
    if garment.category.value not in name_clean.lower():
        cat_word = _CATEGORY_TERM.get(garment.category, garment.category.value)
        if cat_word not in name_clean.lower():
            parts.append(cat_word)
    return " ".join(parts)


def _myntra_slug(query: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", query.lower()).strip("-")
    return slug or "clothing"


def build_store_links(garment: Garment) -> dict[str, str]:
    """Return outbound Myntra/Ajio/Flipkart search links plus direct product_url if present."""
    query = build_search_query(garment)
    encoded = quote_plus(query)
    links: dict[str, str] = {
        "query": query,
        "myntra": f"https://www.myntra.com/{_myntra_slug(query)}",
        "ajio": f"https://www.ajio.com/search/?text={encoded}",
        "flipkart": f"https://www.flipkart.com/search?q={encoded}",
    }
    if garment.product_url:
        links["direct"] = garment.product_url
    return links
