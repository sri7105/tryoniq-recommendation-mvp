"""All tunable numbers live here. CALIBRATE skin thresholds on your own test photos."""

# ---- Quality gate ----
MIN_FACE_WIDTH_FRAC = 0.20     # face must be >= 20% of image width
MIN_BLUR_VAR = 10.0            # hard reject only on severe blur (256px face crop)
WARN_BLUR_VAR = 60.0           # warn & lower confidence below this on 256px face crop
BLUR_CROP_WIDTH = 256
BRIGHT_RANGE = (70, 215)       # deprecated; exposure now assessed from sampled skin pixels
MAX_YAW_RATIO = 0.25           # nose offset from face centre / face width
MAX_CLIPPED_FRAC = 0.08        # fraction of blown-out (255) pixels on face

# ---- White balance ----
MAX_WB_GAIN = 1.35             # if Gray World needs more than this -> low confidence
WB_STRENGTH = 0.7              # blend: 0 = no correction, 1 = full Gray World

# ---- Skin pixel filtering ----
PATCH_RADIUS_FRAC = 0.055      # patch radius as fraction of face width
L_PERCENTILE_KEEP = (15, 85)   # drop shadow / specular highlights

# ---- Classification (hue angle = atan2(b*, a*) in degrees; ITA for depth) ----
# Typical skin hue angle is ~45-70 deg. Lower = pinker/cooler, higher = yellower/warmer.
HUE_COOL_MAX = 52.0
HUE_WARM_MIN = 58.0
ITA_FAIR_MIN = 41.0            # ITA > 41  -> Fair
ITA_MEDIUM_MIN = 10.0          # 10..41    -> Medium, <10 -> Deep

# ---- Garment scoring ----
DELTA_E_SCALE = 18.0           # score = exp(-dE / scale)

# ---- Recommendation weights (only available components are renormalized) ----
SCORE_WEIGHTS = {
    "color": 0.35,
    "body_fit": 0.30,
    "face_neckline": 0.05,
    "occasion": 0.10,
    "personal_taste": 0.20,
}
FEEDBACK_RATE = 0.10
TASTE_MIN, TASTE_MAX = -1.0, 1.0

# Provisional shape & neckline style-suggestion tables (not prescriptive rules;
# have a stylist review before launch).
SILHOUETTE_BOOST = 0.10
BODY_FIT_DEFAULT = 0.65
FACE_NECKLINE_DEFAULT = 0.65
FIT_FEEDBACK_SCALE = 0.25

# Optional weather filtering. Fabric weight is a rough proxy for warmth.
WEATHER_HOT_C = 30.0
WEATHER_COOL_C = 18.0
WEATHER_HOT_MAX_GSM = 220
WEATHER_COOL_MIN_GSM = 160
WEATHER_TIMEOUT_SECONDS = 5.0

BODY_TYPE_SILHOUETTE_SCORES = {
    "Hourglass": {"wrap": 0.95, "fitted": 0.90, "a_line": 0.85, "flared": 0.80, "structured": 0.80, "straight": 0.70, "relaxed": 0.60},
    "Pear": {"a_line": 0.95, "flared": 0.90, "wrap": 0.85, "structured": 0.80, "straight": 0.75, "relaxed": 0.70, "fitted": 0.65},
    "Inverted Triangle": {"a_line": 0.95, "flared": 0.90, "relaxed": 0.80, "straight": 0.80, "wrap": 0.75, "fitted": 0.70, "structured": 0.60},
    "Rectangle": {"wrap": 0.90, "flared": 0.90, "a_line": 0.85, "structured": 0.85, "fitted": 0.75, "relaxed": 0.75, "straight": 0.70},
    "Apple": {"a_line": 0.95, "wrap": 0.90, "relaxed": 0.85, "straight": 0.80, "flared": 0.80, "structured": 0.75, "fitted": 0.60},
}

FACE_SHAPE_NECKLINE_SCORES = {
    "Oval": {"v_neck": 0.85, "scoop": 0.85, "square": 0.85, "boat": 0.85, "crew": 0.80, "collared": 0.80, "off_shoulder": 0.80, "turtleneck": 0.75},
    "Round": {"v_neck": 0.95, "square": 0.85, "collared": 0.85, "scoop": 0.75, "off_shoulder": 0.75, "boat": 0.65, "crew": 0.60, "turtleneck": 0.55},
    "Square": {"scoop": 0.95, "v_neck": 0.90, "off_shoulder": 0.85, "boat": 0.80, "crew": 0.75, "collared": 0.70, "turtleneck": 0.65, "square": 0.55},
    "Heart": {"boat": 0.90, "scoop": 0.90, "off_shoulder": 0.85, "crew": 0.85, "square": 0.80, "collared": 0.75, "v_neck": 0.70, "turtleneck": 0.65},
}
