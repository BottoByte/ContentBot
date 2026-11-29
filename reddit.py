import re
import time
import urllib.error
import urllib.request

import feedparser

from common import add_result

# Word-boundary match for the standalone token "ai" (not "said", "rain", etc.).
_AI_WORD = re.compile(r"\bai\b")

# Reddit rejects generic UAs; include a contact URL so it looks like a real client.
REDDIT_UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"

VALID_WINDOWS = {"hour", "day", "week", "month", "year", "all"}


def _matches_keyword(text: str, keywords: list[str]) -> bool:
    lowered = text.lower()
    if any(k in lowered for k in keywords):
        return True
    return bool(_AI_WORD.search(lowered))


def _fetch_rss(url: str, timeout=25, retries=1) -> tuple[bytes, int]:
    req = urllib.request.Request(url, headers={"User-Agent": REDDIT_UA})
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read(), resp.status
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < retries:
                retry_after = e.headers.get("Retry-After", "")
                wait = int(retry_after) if retry_after.isdigit() else 5 * (attempt + 1)
                print(f"   429 — waiting {wait}s (retry {attempt + 1}/{retries})")
                time.sleep(wait)
                continue
            raise
        
def _fetch_with_fallback(sub: str, window: str) -> tuple[bytes, int]:
    """Try www first, then old.reddit.com. 404 short-circuits (same on both)."""
    last_err = None
    for host in ("www.reddit.com", "old.reddit.com"):
        url = f"https://{host}/r/{sub}/top/.rss?t={window}"
        try:
            return _fetch_rss(url)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise                        # not a host problem; don't retry
            print(f"   {host} failed ({e.code}); trying old.reddit.com...")
            last_err = e
        except urllib.error.URLError as e:
            print(f"   {host} connection error: {e.reason}")
            last_err = e
    if last_err:
        raise last_err
    raise RuntimeError("unreachable")

def check_reddit(results, warnings, config):
    print("\n--- Checking Reddit ---")

    window = config.REDDIT_TIME_WINDOW
    if window not in VALID_WINDOWS:
        msg = f"Invalid REDDIT_TIME_WINDOW={window!r}; falling back to 'week'."
        print(f"⚠️  {msg}")
        warnings.append(msg)
        window = "week"

    # Dedupe against anything already in `results` (e.g. YouTube hits).
    seen_links = {r["url"] for r in results}

    total_matched = 0
    for sub in config.REDDIT_SUBREDDITS:
        url = f"https://www.reddit.com/r/{sub}/top/.rss?t={window}"
        print(f"\nSearching r/{sub} (top of {window})...")

        try:
            raw, status = _fetch_with_fallback(sub, window)
            print(f"Reddit HTTP {status} — {len(raw):,} bytes")
        except urllib.error.HTTPError as e:
            print(f"❌ r/{sub}: HTTP {e.code}")
            warnings.append(f"Reddit r/{sub} HTTP {e.code}")
            time.sleep(3)
            continue
        except urllib.error.URLError as e:
            print(f"❌ r/{sub} connection error: {e.reason}")
            warnings.append(f"Reddit r/{sub} connection error: {e.reason}")
            time.sleep(3)
            continue
        except Exception as e:
            print(f"❌ r/{sub}: {e}")
            warnings.append(f"Reddit r/{sub} failed: {e}")
            time.sleep(3)
            continue

        feed = feedparser.parse(raw)
        if feed.bozo:
            # bozo=True means the XML was malformed; entries may still be usable.
            print(f"⚠️  RSS parse warning: {feed.bozo_exception}")

        entries = feed.entries[: config.REDDIT_LIMIT]
        print(f"Found {len(entries)} entries (limit {config.REDDIT_LIMIT})")

        matched = 0
        for entry in entries:
            title = entry.get("title", "")
            summary = entry.get("summary", "")
            link = entry.get("link", "")

            if not link:
                continue
            if link in seen_links:
                if config.DEBUG:
                    print(f"⏭  Already seen: {title[:60]}")
                continue
            if not _matches_keyword(f"{title} {summary}", config.REDDIT_KEYWORDS):
                if config.DEBUG:
                    print(f"⏭  No keyword match: {title[:60]}")
                continue

            if config.DEBUG:
                print(f"✅ Reddit match: {title[:80]}")

            add_result(
                results,
                title,
                link,
                f"Reddit r/{sub}",
                f"Trending on r/{sub} (top of {window})",
            )
            seen_links.add(link)
            matched += 1

        print(f"→ {matched} match(es) from r/{sub}")
        total_matched += matched

    print(f"\nReddit total: {total_matched} new result(s)")