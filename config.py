import os

def _int(name, default):
    return int(os.getenv(name, "").strip() or default)

def _float(name, default):
    return float(os.getenv(name, "").strip() or default)

def _bool(name, default=False):
    return os.getenv(name, "").strip().lower() in ("1", "true", "yes")

def _list(name, default):
    raw = os.getenv(name, "").strip()
    if not raw:
        return list(default)
    return [x.strip() for x in raw.split(",") if x.strip()]

DEBUG = _bool("DEBUG", True)
YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY")
DISCORD_WEBHOOKS = {
    "reddit":  os.getenv("DISCORD_WEBHOOK_REDDIT"),
    "youtube": os.getenv("DISCORD_WEBHOOK_YOUTUBE"),
}

MIN_VIEWS        = _int("MIN_VIEWS", 100_000)
MIN_LIKE_RATIO   = _float("MIN_LIKE_RATIO", 0.05)
MAX_SHORT_SECONDS = _int("MAX_SHORT_SECONDS", 180)

# --- duration ---
DURATION_TYPES     = _list("DURATION_TYPES", ["short"])   # short / medium / long / any
SHORT_MAX_SECONDS  = _int("SHORT_MAX_SECONDS", 180)       # YouTube Shorts limit
MEDIUM_MAX_SECONDS = _int("MEDIUM_MAX_SECONDS", 1200)     # 20 min

# --- language ---
LANGUAGE     = os.getenv("LANGUAGE", "en").strip() or "en"   # relevanceLanguage + target
REGION       = os.getenv("REGION", "").strip()               # "" = no region bias
LANGUAGE_MODE = os.getenv("LANGUAGE_MODE", "lenient").strip().lower()  # bias / lenient / strict

DAYS_LOOKBACK    = _int("DAYS_LOOKBACK", 7)
NICHES           = _list("NICHES", ["gaming", "tech", "finance"])

REQUIRE_LIKE_COUNT = _bool("REQUIRE_LIKE_COUNT", False)