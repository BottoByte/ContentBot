import re, html
import urllib.parse
from datetime import datetime, timedelta, timezone

from common import get_json, add_result

_ISO_DURATION = re.compile(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?")
MAX_SHORT_SECONDS = 180

def _parse_iso_duration(s: str) -> int:
    m = _ISO_DURATION.match(s or "")
    if not m:
        return 0
    h, mi, se = (int(g) if g else 0 for g in m.groups())
    return h * 3600 + mi * 60 + se

def _is_quota_error(exc) -> bool:
    msg = str(exc).lower()
    return "quota" in msg or "ratelimit" in msg

def _fetch_video_details(ids, api_key):
    if not ids:
        return {}
    url = (
        "https://www.googleapis.com/youtube/v3/videos"
        "?part=statistics,contentDetails"
        f"&id={','.join(ids[:50])}"
        f"&key={api_key}"
    )
    data = get_json(url) or {}
    return {item["id"]: item for item in data.get("items", [])}

def check_youtube_shorts(results, warnings, config):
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
    
    for niche in config.NICHES:
        print(f"\nSearching YouTube for: '{niche}'")
        
        search_url = (
            "https://www.googleapis.com/youtube/v3/search"
            "?part=snippet"
            f"&q={urllib.parse.quote(niche)}"
            "&type=video&videoDuration=short&order=viewCount"
            f"&publishedAfter={published_after}"
            "&maxResults=50"
            f"&key={config.YOUTUBE_API_KEY}"
        )
        
        try:
            data = get_json(search_url) or {}
        except Exception as e:
            if _is_quota_error(e):
                warnings.append("YouTube quota exhausted — stopping YouTube checks.")
                print("❌ YouTube quota exhausted; aborting.")
                return
            print(f"❌ YouTube search error: {e}")
            warnings.append(f"Search failed for '{niche}': {e}")
            continue
        
        by_id = {
            item["id"]["videoId"]: item
            for item in data.get("items", [])
            if item.get("id", {}).get("videoId")
        }
        print(f"Found {len(by_id)} candidates.")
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
            
            duration_s = _parse_iso_duration(
                detail.get("contentDetails", {}).get("duration", "")
            )
            if duration_s > MAX_SHORT_SECONDS:
                if config.DEBUG: print(f"⏭  Not a Short ({duration_s}s): {title}")
                continue
            
            stats = detail.get("statistics", {})
            views = int(stats.get("viewCount", 0) or 0)

            if "likeCount" in stats:
                likes = int(stats["likeCount"])
                like_ratio = likes / views if views else 0.0
                metrics = f"Views: {views:,} | Likes: {likes:,} | Ratio: {like_ratio:.2%}"
            elif config.REQUIRE_LIKE_COUNT:
                if config.DEBUG: print(f"⚠️ Like count required but unavailable: {title}")
                continue
            else:
                like_ratio = None
                metrics = f"Views: {views:,} | Likes: hidden"
            
            views_ok = views >= config.MIN_VIEWS
            engagement_ok = like_ratio is None or like_ratio >= config.MIN_LIKE_RATIO

            if views_ok and engagement_ok:
                if config.DEBUG: print("✅ PASSED FILTERS!")
                add_result(results, title, video_url, "YouTube Shorts", metrics)
            elif config.DEBUG:
                reasons = []
                if not views_ok:      reasons.append("Not enough views")
                if not engagement_ok: reasons.append(f"Low engagement ({like_ratio:.2%})")
                print(f"❌ Skipped [{title[:40]}]: " + ", ".join(reasons))