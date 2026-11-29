
import config
import re
import urllib.request
import urllib.parse
import urllib.error
import feedparser

from datetime import datetime, timedelta, timezone
from common import get_json, add_result
from discord import discord_request, discord_send_file, test_discord_connection
from youtube import check_youtube_shorts

# ---------------- CONFIGURATION ----------------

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
        discord_request(config, {"content": body})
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
    
    hidden = sum(1 for r in results if "Likes: hidden" in r["metrics"])
    if hidden:
        lines.append(f"ℹ️ {hidden} of {len(results)} passed on views only (likes hidden).")
    
    if warnings:
        lines.append(f"\n⚠️ {len(warnings)} warning(s):")
        lines.extend(f"• {w}" for w in warnings[:10])
        if len(warnings) > 10:
            lines.append(f"…and {len(warnings) - 10} more")
    lines.append(f"\n📎 Full data attached as `{filename}`.")

    discord_send_file(config, {"content": "\n".join(lines)}, filename, digest)
    print("✅ Feed digest sent successfully!")


# ---------------- HELPERS ----------------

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


# ---------------- MAIN ----------------

if __name__ == "__main__":

    results = []
    warnings = []
    
    test_discord_connection(config)

    check_youtube_shorts(results, warnings, config)
    #check_reddit_rss(results)


    # 4. Send one combined feed list
    print(f"\nTotal qualifying feeds: {len(results)}")

    send_feed_digest(results)

    print("\n🏁 Scan complete!")
