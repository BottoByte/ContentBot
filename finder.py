
import os, uuid
import re
import json
import urllib.request
import urllib.parse
import urllib.error
import feedparser

from datetime import datetime, timedelta, timezone
from discord import discord_request, discord_send_file, test_discord_connection

# ---------------- CONFIGURATION ----------------

DEBUG = False
YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY")
USER_AGENT = "DiscordBot (https://github.com/YOUR_USERNAME/YOUR_REPOSITORY, 1.0)"

NICHES = [
    "AI tools",
    "personal finance tips",
    "stoic motivation",
    "excel tricks"
]

DAYS_LOOKBACK = 7
MIN_VIEWS = 20000
MIN_LIKE_RATIO = 0.02

# Broader keywords for Reddit matching
REDDIT_KEYWORDS = [
    "artificial intelligence", "ai tools", "chatgpt", "gemini",
    "personal finance", "budget", "investing", "saving money",
    "stoic", "discipline", "motivation",
    "excel", "spreadsheet", "excel formula"
]
    
def send_feed_digest(results, warnings=None):
    warnings = warnings or []
    
    if not results:
        body = (
            "📭 **Feed Scanner Complete**\n"
            "No feeds passed the current filters.\n"
            f"Minimum views: {MIN_VIEWS:,}\n"
            f"Minimum like ratio: {MIN_LIKE_RATIO:.0%}"
        )
        if warnings:
            body += f"\n\n⚠️ {len(warnings)} warning(s):\n" + "\n".join(f"• {w}" for w in warnings[:10])
        discord_request({"content": body})
        return

    print(f"\n📤 Sending {len(results)} feeds as JSON...")

    now = datetime.now(timezone.utc)
    digest = {
        "generated_at": now.isoformat(),
        "count": len(results),
        "filters": {"min_views": MIN_VIEWS, "min_like_ratio": MIN_LIKE_RATIO},
        "feeds": results,
    }
    filename = f"feed_digest_{now.strftime('%Y%m%d_%H%M%S')}.json"
    
    lines = [
        f"📊 **Feed Digest** — {len(results)} result(s)",
        f"Filters: min views {MIN_VIEWS:,} · min like ratio {MIN_LIKE_RATIO:.0%}",
    ]
    
    if warnings:
        lines.append(f"\n⚠️ {len(warnings)} warning(s):")
        lines.extend(f"• {w}" for w in warnings[:10])
        if len(warnings) > 10:
            lines.append(f"…and {len(warnings) - 10} more")
    lines.append(f"\n📎 Full data attached as `{filename}`.")

    discord_send_file({"content": "\n".join(lines)}, filename, digest)
    print("✅ Feed digest sent successfully!")


# ---------------- HELPERS ----------------

def add_result(results, title, url, source, metrics):

    # Avoid duplicate links.
    if any(item["url"] == url for item in results):
        return

    results.append({
        "title": title,
        "url": url,
        "source": source,
        "metrics": metrics
    })


def matches_reddit_keyword(text):

    text = text.lower()

    for keyword in REDDIT_KEYWORDS:
        if keyword in text:
            return True

    # Match "AI" as a separate word, not as part of another word.
    return bool(re.search(r"\bai\b", text))


# ---------------- REDDIT ----------------

def check_reddit_rss(results):

    print("\n--- Checking Reddit ---")

    subreddits = [
        "youtubeshorts",
        "TikTokCringe",
        "shorts"
    ]

    headers = {
        "User-Agent": "FeedFinder/1.0 (RSS reader)"
    }

    for sub in subreddits:

        url = (
            f"https://www.reddit.com/r/{sub}/top/.rss"
            "?t=week"
        )

        try:
            request = urllib.request.Request(
                url,
                headers=headers
            )

            with urllib.request.urlopen(
                request, timeout=25
            ) as response:

                raw_data = response.read()
                print(f"Reddit HTTP Status: {response.status}")

            feed = feedparser.parse(raw_data)

            if feed.bozo:
                print(f"⚠️ RSS parsing warning: {feed.bozo_exception}")

            print(
                f"Found {len(feed.entries)} entries "
                f"in r/{sub}"
            )

            for entry in feed.entries[:10]:

                title = entry.get("title", "")
                summary = entry.get("summary", "")

                searchable_text = title + " " + summary

                if matches_reddit_keyword(searchable_text):

                    print(f"✅ Reddit match: {title}")

                    add_result(
                        results,
                        title,
                        entry.link,
                        f"Reddit r/{sub}",
                        "Trending Reddit post"
                    )

        except urllib.error.HTTPError as e:
            print(f"❌ Reddit r/{sub}: HTTP {e.code}")

        except Exception as e:
            print(f"❌ Reddit r/{sub} error: {e}")


# ---------------- YOUTUBE ----------------

def get_json(url):

    with urllib.request.urlopen(url, timeout=30) as response:
        return json.loads(response.read())


def check_youtube_shorts(results):

    print("\n--- Checking YouTube ---")

    if not YOUTUBE_API_KEY and DEBUG:
        print("⚠️ YOUTUBE_API_KEY is missing!")
        return

    published_after = (
        datetime.now(timezone.utc)
        - timedelta(days=DAYS_LOOKBACK)
    ).isoformat(timespec="seconds").replace("+00:00", "Z")

    for niche in NICHES:

        print(f"\nSearching YouTube for: '{niche}'")

        search_url = (
            "https://www.googleapis.com/youtube/v3/search"
            "?part=snippet"
            f"&q={urllib.parse.quote(niche)}"
            "&type=video"
            "&videoDuration=short"
            "&order=viewCount"
            f"&publishedAfter={published_after}"
            "&maxResults=10"
            f"&key={YOUTUBE_API_KEY}"
        )

        try:
            data = get_json(search_url)

        except Exception as e:
            print(f"❌ YouTube search error: {e}")
            continue

        items = data.get("items", [])

        print(f"Found {len(items)} videos.")

        for item in items:

            video_id = item["id"]["videoId"]
            title = item["snippet"]["title"]

            video_url = (
                f"https://www.youtube.com/watch?v={video_id}"
            )

            stats_url = (
                "https://www.googleapis.com/youtube/v3/videos"
                "?part=statistics"
                f"&id={video_id}"
                f"&key={YOUTUBE_API_KEY}"
            )

            try:
                stats_data = get_json(stats_url)

            except Exception as e:
                print(f"❌ Statistics error: {e}")
                continue

            video_items = stats_data.get("items", [])

            if not video_items and DEBUG:
                print(f"⚠️ No statistics available: {title}")
                continue

            stats = video_items[0]["statistics"]

            views = int(stats.get("viewCount", 0))

            # Some videos do not expose likeCount.
            if "likeCount" not in stats and DEBUG:
                print(f"⚠️ Like count unavailable: {title}")
                continue

            likes = int(stats["likeCount"])

            like_ratio = (
                likes / views if views > 0 else 0
            )

            if DEBUG:
                print(
                    f"-> {title}\n"
                    f"   Views: {views:,} | "
                    f"Likes: {likes:,} | "
                    f"Ratio: {like_ratio:.2%}"
                )

            if (
                views >= MIN_VIEWS
                and like_ratio >= MIN_LIKE_RATIO
            ):

                if DEBUG: print("✅ PASSED FILTERS!")

                add_result(
                    results,
                    title,
                    video_url,
                    "YouTube Shorts",
                    (
                        f"Views: {views:,} | "
                        f"Likes: {likes:,} | "
                        f"Ratio: {like_ratio:.2%}"
                    )
                )

            else:

                reasons = []

                if views < MIN_VIEWS:
                    reasons.append("Not enough views")

                if like_ratio < MIN_LIKE_RATIO:
                    reasons.append("Low engagement")

                if DEBUG: print("❌ Skipped: " + ", ".join(reasons))


# ---------------- MAIN ----------------

if __name__ == "__main__":

    print("🚀 VIRAL FEED FINDER")
    
    results = []
    test_discord_connection()

    check_reddit_rss(results)

    check_youtube_shorts(results)

    # 4. Send one combined feed list
    print(f"\nTotal qualifying feeds: {len(results)}")

    send_feed_digest(results)

    print("\n🏁 Scan complete!")
