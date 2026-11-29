import re, html
import urllib.parse
from datetime import datetime, timedelta, timezone

from common import get_json, add_result

_ISO_DURATION = re.compile(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?")

KIND_LABELS = {"short": "Short", "medium": "Video", "long": "Long-form"}

def _parse_iso_duration(s: str) -> int:
    m = _ISO_DURATION.match(s or "")
    if not m:
        return 0
    h, mi, se = (int(g) if g else 0 for g in m.groups())
    return h * 3600 + mi * 60 + se

def _classify_duration(seconds: int, config) -> str:
    if seconds <= config.SHORT_MAX_SECONDS:
        return "short"
    if seconds <= config.MEDIUM_MAX_SECONDS:
        return "medium"
    return "long"

def _search_durations(types):
    """
    Map the duration types to API videoDuration queries.

    API 'short'   = 0-240s  (covers 'short' AND 'medium'-low 180-240s)
    API 'medium'  = 240-1200s
    API 'long'    = >1200s
    """
    if "any" in types:
        return ["any"]
    result = set()
    for t in types:
        if t == "short":
            result.add("short")
        elif t == "medium":
            result.add("short")   # for 180-240s
            result.add("medium")  # for 240-1200s
        elif t == "long":
            result.add("long")
    return sorted(result) or ["short"]

def _is_quota_error(exc) -> bool:
    msg = str(exc).lower()
    return "quota" in msg or "ratelimit" in msg

def _language_ok(detail: dict, config) -> bool:
    if config.LANGUAGE_MODE == "bias":
        return True
    lang = detail.get("snippet", {}).get("defaultAudioLanguage", "") or ""
    if not lang:
        return config.LANGUAGE_MODE == "lenient"
    return lang.split("-")[0] == config.LANGUAGE   # "en-US" matches "en"

def _build_search_url(niche, published_after, duration, config):
    params = {
        "part": "snippet",
        "q": niche,
        "type": "video",
        "order": "viewCount",
        "publishedAfter": published_after,
        "maxResults": "50",
        "key": config.YOUTUBE_API_KEY,
    }
    if duration:
        params["videoDuration"] = duration
    if config.LANGUAGE:
        params["relevanceLanguage"] = config.LANGUAGE
    if config.REGION:
        params["regionCode"] = config.REGION
    return "https://www.googleapis.com/youtube/v3/search?" + urllib.parse.urlencode(params)


def _fetch_video_details(ids, api_key):
    """Fetch details for any number of IDs, 50 per call."""
    result = {}
    id_list = list(ids)
    
    for i in range(0, len(id_list), 50):
        chunk = id_list[i:i + 50]
        url = (
            "https://www.googleapis.com/youtube/v3/videos"
            "?part=snippet,statistics,contentDetails"
            f"&id={','.join(chunk)}"
            f"&key={api_key}"
        )
        data = get_json(url) or {}
        for item in data.get("items", []):
            result[item["id"]] = item
    return result

def check_youtube(results, warnings, config):
    """config: an object with the same attrs as config.py (duck-typed)."""
    print("\n--- Checking YouTube ---")
    
    if not config.YOUTUBE_API_KEY:
        msg = "YOUTUBE_API_KEY is missing — skipping YouTube."
        print(f"⚠️  {msg}")
        warnings.append(msg)
        return
    
    published_after = (
        datetime.now(timezone.utc) - timedelta(days=config.DAYS_LOOKBACK)
    ).strftime("%Y-%m-%dT%H:%M:%SZ")
    
    search_durations = _search_durations(config.DURATION_TYPES)
    print(f"Durations: {', '.join(config.DURATION_TYPES)} "
          f"→ {len(search_durations)} search call(s) per niche")
    
    seen_ids = set()
    
    for niche in config.NICHES:
        print(f"\nSearching YouTube for: '{niche}'")
        
        by_id = {}
        for dur in search_durations:
            url = _build_search_url(niche, published_after, dur, config)
            try:
                data = get_json(url) or {}
            except Exception as e:
                if _is_quota_error(e):
                    warnings.append("YouTube quota exhausted — stopping YouTube checks.")
                    print("❌ YouTube quota exhausted; aborting.")
                    return
                print(f"❌ YouTube search [{dur}] error: {e}")
                warnings.append(f"Search [{dur}] failed for '{niche}': {e}")
                continue
            
            for item in data.get("items", []):
                vid = item.get("id", {}).get("videoId")
                if vid and vid not in by_id and vid not in seen_ids:
                    by_id[vid] = item
            
        print(f"Found {len(by_id)} unique candidates.")
        if not by_id:
            continue
        
        try:
            details = _fetch_video_details(list(by_id), config.YOUTUBE_API_KEY)
        except Exception as e:
            if _is_quota_error(e):
                warnings.append("YouTube quota exhausted on stats lookup.")
                return
            print(f"❌ Batch stats error: {e}")
            warnings.append(f"Stats failed for '{niche}': {e}")
            continue
        
        for vid, item in by_id.items():
            title = html.unescape(item["snippet"]["title"])
            video_url = f"https://www.youtube.com/watch?v={vid}"
            
            detail = details.get(vid)
            if not detail:
                if config.DEBUG: print(f"⚠️ No details: {title}")
                continue
            
            # --- duration ---
            duration_s = _parse_iso_duration(
                detail.get("contentDetails", {}).get("duration", "")
            )
            kind = _classify_duration(duration_s, config)
            if "any" not in config.DURATION_TYPES and kind not in config.DURATION_TYPES:
                if config.DEBUG:
                    print(f"⏭  Skipped duration [{kind}, {duration_s}s]: {title[:60]}")
                continue
            
            # --- language ---
            if not _language_ok(detail, config):
                if config.DEBUG:
                    got = detail.get("snippet", {}).get("defaultAudioLanguage") or "missing"
                    print(f"⏭  Skipped language [{got} ≠ {config.LANGUAGE}]: {title[:60]}")
                continue

            # --- views / likes ---
            stats = detail.get("statistics", {})
            views = int(stats.get("viewCount", 0) or 0)

            likes_raw = stats.get("likeCount")
            like_ratio = None

            if likes_raw is not None:
                likes = int(likes_raw)
                like_ratio = likes / views if views else 0.0
                like_metrics = f"Likes: {likes:,} | Ratio: {like_ratio:.2%}"

            else:
                if config.REQUIRE_LIKE_COUNT:
                    if config.DEBUG:
                        print(f"⚠️ Like count required but unavailable: {title}")
                    continue

                like_metrics = "Likes: hidden"

            views_ok = views >= config.MIN_VIEWS
            engagement_ok = (
                like_ratio is None or like_ratio >= config.MIN_LIKE_RATIO
            )

            if views_ok and engagement_ok:
                metrics = f"{KIND_LABELS[kind]} | Views: {views:,} | {like_metrics}"
                add_result(results, title, video_url, KIND_LABELS[kind], metrics)
                seen_ids.add(vid)

                if config.DEBUG:
                    print(f"✅ PASSED [{KIND_LABELS[kind]}]")

            elif config.DEBUG:
                reasons = []

                if not views_ok:
                    reasons.append(f"views {views:,}")

                if not engagement_ok:
                    reasons.append(f"ratio {like_ratio:.2%}")

                print(f"❌ Skipped [{title[:40]}]: " + ", ".join(reasons))