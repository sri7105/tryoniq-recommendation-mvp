"""Draft seasonal palettes (hex). HAVE A STYLIST REVIEW THESE before launch."""

PALETTE_REVIEW_NOTICE = (
    "Draft seasonal hex palettes are unreviewed starter values; "
    "have a qualified stylist/color-analysis reviewer validate them before launch."
)

SEASON_PALETTES = {
    "Spring": ["#FF7F50", "#FFB347", "#F7DC6F", "#98D98E", "#40E0D0", "#FF9AA2", "#E9C46A", "#F4A261"],
    "Summer": ["#B0C4DE", "#C9A0DC", "#E8A0BF", "#7FB3D5", "#9FB8AD", "#D8BFD8", "#708090", "#F4C2C2"],
    "Autumn": ["#C1440E", "#808000", "#CC7722", "#B8860B", "#8B4513", "#6B8E23", "#E2725B", "#A0522D"],
    "Winter": ["#0F52BA", "#50C878", "#C71585", "#000000", "#FFFFFF", "#DC143C", "#4B0082", "#B0E0E6"],
}

# (undertone, depth) -> ranked [(season, weight), ...]
SEASON_MAP = {
    ("Warm", "Fair"):      [("Spring", 1.0), ("Autumn", 0.3)],
    ("Warm", "Medium"):    [("Spring", 0.55), ("Autumn", 0.55)],
    ("Warm", "Deep"):      [("Autumn", 1.0), ("Spring", 0.3)],
    ("Cool", "Fair"):      [("Summer", 1.0), ("Winter", 0.3)],
    ("Cool", "Medium"):    [("Summer", 0.55), ("Winter", 0.55)],
    ("Cool", "Deep"):      [("Winter", 1.0), ("Summer", 0.3)],
    ("Neutral", "Fair"):   [("Summer", 0.6), ("Spring", 0.5)],
    ("Neutral", "Medium"): [("Summer", 0.5), ("Autumn", 0.5)],
    ("Neutral", "Deep"):   [("Autumn", 0.6), ("Winter", 0.5)],
}


def seasons_for_selection(
    *,
    undertone: str | None = None,
    depth: str | None = None,
    season_override: str | None = None,
) -> list[tuple[str, float]] | None:
    """Resolve explicit manual season or undertone/depth overrides into weighted seasons."""
    if season_override and season_override in SEASON_PALETTES:
        return [(season_override, 1.0)]
    if undertone and depth and (undertone, depth) in SEASON_MAP:
        return list(SEASON_MAP[(undertone, depth)])
    return None
