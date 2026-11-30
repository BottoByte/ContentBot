import os
import json

_INPUTS = {k.lower(): v for k, v in json.loads(os.getenv("INPUTS_JSON") or "{}").items()}
_VARS   = {k.lower(): v for k, v in json.loads(os.getenv("VARS_JSON")   or "{}").items()}

def _resolve(name, default=None):
    key = name.lower()
    for blob in (_INPUTS, _VARS):
        v = blob.get(key)
        if v is not None and str(v).strip() != "":
            return v
    env_val = os.getenv(name)
    if env_val is not None and env_val.strip() != "":
        return env_val
    return default

def _int(name, default):   return int(str(_resolve(name, default)).strip())
def _float(name, default): return float(str(_resolve(name, default)).strip())
def _bool(name, default=False):
    v = _resolve(name)
    return default if v is None else str(v).strip().lower() in ("1", "true", "yes")
def _list(name, default):
    v = _resolve(name)
    return list(default) if v is None else [x.strip() for x in str(v).split(",") if x.strip()]

# Credentials
YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY", "").strip()
DISCORD_WEBHOOKS = {
    "reddit":  os.getenv("DISCORD_WEBHOOK_REDDIT"),
    "youtube": os.getenv("DISCORD_WEBHOOK_YOUTUBE"),
}

# --- YouTube ---
DEBUG              = _bool("DEBUG", False)
MIN_VIEWS          = _int("MIN_VIEWS", 100_000)
MIN_LIKE_RATIO     = _float("MIN_LIKE_RATIO", 0.05)
DAYS_LOOKBACK      = _int("DAYS_LOOKBACK", 7)
NICHES             = _list("NICHES", ["gaming", "tech", "finance"])

DURATION_TYPES     = _list("DURATION_TYPES", ["short"])
SHORT_MAX_SECONDS  = _int("SHORT_MAX_SECONDS", 180)
MEDIUM_MAX_SECONDS = _int("MEDIUM_MAX_SECONDS", 1200)

LANGUAGE           = _resolve("LANGUAGE", "en")
LANGUAGE_MODE      = str(_resolve("LANGUAGE_MODE", "lenient")).lower()
REGION             = _resolve("REGION", "")
REQUIRE_LIKE_COUNT = _bool("REQUIRE_LIKE_COUNT", False)

# --- Reddit ---
REDDIT_CLIENT_ID     = os.getenv("REDDIT_CLIENT_ID", "").strip()
REDDIT_CLIENT_SECRET = os.getenv("REDDIT_CLIENT_SECRET", "").strip()
REDDIT_USER_AGENT    = os.getenv("REDDIT_USER_AGENT", "").strip()

REDDIT_SUBREDDITS    = _list("REDDIT_SUBREDDITS", [])          # empty → popular
REDDIT_KEYWORDS      = _list("REDDIT_KEYWORDS", [])            # empty → no keyword filter
REDDIT_SORT          = _resolve("REDDIT_SORT", "hot")
REDDIT_TIME_WINDOW   = _resolve("REDDIT_TIME_WINDOW", "day")   # only for sort=top
REDDIT_LIMIT         = _int("REDDIT_LIMIT", 100)
REDDIT_MIN_SCORE     = _int("REDDIT_MIN_SCORE", 200)          # tuned for popular
REDDIT_MIN_COMMENTS  = _int("REDDIT_MIN_COMMENTS", 0)
REDDIT_ALLOW_NSFW    = _bool("REDDIT_ALLOW_NSFW", False)
