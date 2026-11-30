import base64
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from config import REDDIT_USER_AGENT as UA

from common import add_result

_AI_WORD = re.compile(r"\bai\b")

REDDIT_UA = (
    f"FeedFinder/1.0 by /{UA} "
    "(script app; contact via Reddit PM)"
)

VALID_SORTS   = {"hot", "new", "top", "rising"}
VALID_WINDOWS = {"hour", "day", "week", "month", "year", "all"}

# Video-host domains worth keeping when the post isn't a direct v.redd.it upload.
VIDEO_DOMAINS = {"youtube.com", "youtu.be", "m.youtube.com", "v.redd.it"}


def _matches_keyword(text: str, keywords: list[str]) -> bool:
    if not keywords:
        return True
    lowered = text.lower()
    if any(k in lowered for k in keywords):
        return True
    return bool(_AI_WORD.search(lowered))


def _get_oauth_token(client_id: str, client_secret: str) -> tuple[str, float]:
    """Returns (token, expiry_epoch)."""
    auth = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    req = urllib.request.Request(
        "https://www.reddit.com/api/v1/access_token",
        data=b"grant_type=client_credentials",
        headers={
            "Authorization": f"Basic {auth}",
            "User-Agent": REDDIT_UA,
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read())
    if "access_token" not in data:
        raise RuntimeError(f"Reddit auth failed: {data}")
    return data["access_token"], time.time() + data.get("expires_in", 3600) - 60


def _fetch_listing(sub: str | None, sort: str, window: str, token: str,
                   limit: int = 100) -> dict:
    params = {"limit": str(limit), "raw_json": "1"}
    if sort == "top":
        params["t"] = window
    path = f"/r/{sub}/{sort}" if sub else f"/r/popular/{sort}"
    url = f"https://oauth.reddit.com{path}?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {token}",
        "User-Agent": REDDIT_UA,
    })
    with urllib.request.urlopen(req, timeout=20) as resp:
        remaining = resp.headers.get("X-Ratelimit-Remaining", "?")
        print(f"   quota remaining: {remaining}")
        return json.loads(resp.read())


def _is_relevant_post(post: dict, config) -> tuple[bool, str, str]:
    """Returns (keep, reason, bucket_key)."""
    if post.get("stickied"):
        return False, "stickied post", "stickied"
    if post.get("over_18") and not config.REDDIT_ALLOW_NSFW:
        return False, "nsfw", "nsfw"
    domain = (post.get("domain") or "").lower()
    if not post.get("is_video") and domain not in VIDEO_DOMAINS:
        return False, f"not video ({domain or 'self'})", "not video"
    if post.get("score", 0) < config.REDDIT_MIN_SCORE:
        return False, f"score {post.get('score', 0):,}", "score"
    if post.get("num_comments", 0) < config.REDDIT_MIN_COMMENTS:
        return False, f"comments {post.get('num_comments', 0):,}", "comments"
    return True, "", ""


def check_reddit(results, warnings, config):
    print("\n--- Checking Reddit ---")

    client_id     = getattr(config, "REDDIT_CLIENT_ID", "") or ""
    client_secret = getattr(config, "REDDIT_CLIENT_SECRET", "") or ""
    if not client_id or not client_secret:
        msg = "REDDIT_CLIENT_ID/SECRET missing — skipping Reddit."
        print(f"⚠️  {msg}")
        warnings.append(msg)
        return

    try:
        token, _expiry = _get_oauth_token(client_id, client_secret)
    except Exception as e:
        print(f"❌ Reddit auth failed: {e}")
        warnings.append(f"Reddit auth failed: {e}")
        return

    sort = config.REDDIT_SORT
    if sort not in VALID_SORTS:
        print(f"⚠️  Invalid REDDIT_SORT={sort!r}; using 'top'.")
        sort = "top"

    window = config.REDDIT_TIME_WINDOW
    if window not in VALID_WINDOWS:
        print(f"⚠️  Invalid REDDIT_TIME_WINDOW={window!r}; using 'week'.")
        window = "week"

    # Empty list → fetch /r/popular once.
    subs_to_fetch = config.REDDIT_SUBREDDITS or [None]
    
    seen_links = {r["url"] for r in results}
    total_matched = 0

    for sub in subs_to_fetch:
        label = f"r/{sub}" if sub else "r/popular"
        
        print(f"\nFetching {label} ({sort}"
              + (f", t={window}" if sort == "top" else "") + ")...")

        try:
            data = _fetch_listing(sub, sort, window, token, limit=config.REDDIT_LIMIT)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                print(f"❌ {label}: 404 — check exact casing")
                warnings.append(f"Reddit {label}: 404 (casing?)")
            elif e.code == 403:
                print(f"❌ {label}: 403 — private/banned sub, or app misconfigured")
                warnings.append(f"Reddit {label}: 403")
            else:
                print(f"❌ {label}: HTTP {e.code}")
                warnings.append(f"Reddit {label} HTTP {e.code}")
            continue
        except Exception as e:
            print(f"❌ {label}: {e}")
            warnings.append(f"Reddit {label} failed: {e}")
            continue

        children = data.get("data", {}).get("children", [])
        print(f"Found {len(children)} posts")
        if not children:
            continue

        matched = 0
        dropped = {"stickied": 0, "nsfw": 0, "not video": 0,
                   "score": 0, "comments": 0, "no keyword": 0, "dup": 0}


        for child in children:
            post = child.get("data", {})
            title = post.get("title", "")
            link = post.get("url_overridden_by_dest") or post.get("url") or ""
            permalink = post.get("permalink", "")
            # For self-posts pointing at Reddit, prefer the canonical permalink.
            if not link or link.startswith("https://www.reddit.com"):
                link = f"https://www.reddit.com{permalink}" if permalink else link

            if not link:
                continue
            if link in seen_links:
                dropped["dup"] += 1
                continue

            keep, reason, bucket = _is_relevant_post(post, config)
            if not keep:
                dropped[bucket] += 1
                if config.DEBUG:
                    print(f"⏭  {reason}: {title[:60]}")
                continue

            summary = post.get("selftext", "") or post.get("link_flair_text", "")
            if not _matches_keyword(f"{title} {summary}", config.REDDIT_KEYWORDS):
                dropped["no keyword"] += 1
                if config.DEBUG:
                    print(f"⏭  No keyword: {title[:60]}")
                continue

            actual_sub = post.get("subreddit") or (sub or "popular")
            score = post.get("score", 0)
            ratio = post.get("upvote_ratio")
            comments = post.get("num_comments", 0)
            ratio_str = f"{ratio:.0%}" if isinstance(ratio, (int, float)) else "?"
            domain = post.get("domain") or "reddit"
            
            metrics = f"↑ {score:,} ({ratio_str}) · 💬 {comments:,} · {domain}"

            if config.DEBUG:
                print(f"✅ [{actual_sub}] {title[:60]}\n   {metrics}")

            add_result(results, title, link, f"Reddit r/{actual_sub}", metrics)
            seen_links.add(link)
            matched += 1

        print(f"→ {matched} match(es) from {label}")
        if config.DEBUG and any(dropped.values()):
            print(f"   dropped: {dropped}")
        total_matched += matched

    print(f"\nReddit total: {total_matched} new result(s)")