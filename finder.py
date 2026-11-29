
import config
import re
import urllib.request
import urllib.parse
import urllib.error
import feedparser

from datetime import datetime, timedelta, timezone
from collections import Counter
from common import get_json, add_result
from discord import discord_request, discord_send_file, test_discord_connection
from youtube import check_youtube
from reddit import check_reddit

    
def send_feed_digest(results, warnings=None, config=config):
    warnings = warnings or []

    if not results:
        body = (
            "📭 **Feed Scanner Complete**\n"
            "No feeds passed the current filters.\n"
            f"Minimum views: {config.MIN_VIEWS:,}\n"
            f"Minimum like ratio: {config.MIN_LIKE_RATIO:.0%}"
        )
        if warnings:
            body += f"\n\n⚠️ {len(warnings)} warning(s):\n" + "\n".join(
                f"• {w}" for w in warnings[:10]
            )
        discord_request(config, {"content": body})
        return

    print(f"\n📤 Sending {len(results)} feeds as JSON...")

    now = datetime.now(timezone.utc)
    digest = {
        "generated_at": now.isoformat(),
        "count": len(results),
        "filters": {
            "min_views": config.MIN_VIEWS,
            "min_like_ratio": config.MIN_LIKE_RATIO,
        },
        "feeds": results,
    }
    filename = f"feed_digest_{now.strftime('%Y%m%d_%H%M%S')}.json"

    lines = [
        f"📊 **Feed Digest** — {len(results)} result(s)",
        f"Filters: min views {config.MIN_VIEWS:,} · "
        f"min like ratio {config.MIN_LIKE_RATIO:.0%}",
    ]

    hidden = sum(1 for r in results if "Likes: hidden" in r.get("metrics", ""))
    if hidden:
        lines.append(
            f"ℹ️ {hidden} of {len(results)} passed on views only (likes hidden)."
        )

    if warnings:
        lines.append(f"\n⚠️ {len(warnings)} warning(s):")
        lines.extend(f"• {w}" for w in warnings[:10])
        if len(warnings) > 10:
            lines.append(f"…and {len(warnings) - 10} more")

    lines.append(f"\n📎 Full data attached as `{filename}`.")

    discord_send_file(config, {"content": "\n".join(lines)}, filename, digest)
    print("✅ Feed digest sent successfully!")


if __name__ == "__main__":
    results = []
    warnings = []

    test_discord_connection(config)

    check_youtube(results, warnings, config)
    check_reddit(results, warnings, config)

    print(f"\nTotal qualifying feeds: {len(results)}")

    send_feed_digest(results, warnings=warnings, config=config)

    print("\n🏁 Scan complete!")