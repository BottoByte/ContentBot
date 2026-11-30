from collections import Counter
from datetime import datetime, timezone

from discord import discord_request, discord_send_file


def send_digest(results, source_label, filters, warnings=None,
                config=None, target=None, filename_prefix="feed_digest"):
    """Generic digest sender. `filters` is a dict of {label: value} shown in the message."""
    warnings = warnings or []

    if not results:
        body = f"📭 **{source_label} Scanner Complete**\nNo results passed the filters."
        if filters:
            body += "\n\n**Filters:**\n" + "\n".join(
                f"• {k}: {v}" for k, v in filters.items()
            )
        if warnings:
            body += f"\n\n⚠️ {len(warnings)} warning(s):\n" + "\n".join(
                f"• {w}" for w in warnings[:10]
            )
        discord_request(config, {"content": body}, target=target)
        return

    print(f"\n📤 Sending {len(results)} {source_label} result(s)...")

    now = datetime.now(timezone.utc)
    digest = {
        "generated_at": now.isoformat(),
        "source": source_label,
        "count": len(results),
        "filters": filters,
        "feeds": results,
    }
    filename = f"{filename_prefix}_{now.strftime('%Y%m%d_%H%M%S')}.json"

    lines = [f"📊 **{source_label} Digest** — {len(results)} result(s)"]
    if filters:
        lines.append("**Filters:** " + " · ".join(f"{k}={v}" for k, v in filters.items()))

    by_source = Counter(r["source"] for r in results)
    if len(by_source) > 1:
        lines.append("\n**By source:**")
        lines.extend(f"• {s}: {c}" for s, c in by_source.most_common())

    hidden = sum(1 for r in results if "Likes: hidden" in r.get("metrics", ""))
    if hidden:
        lines.append(f"\nℹ️ {hidden} of {len(results)} passed on views only (likes hidden).")

    if warnings:
        lines.append(f"\n⚠️ {len(warnings)} warning(s):")
        lines.extend(f"• {w}" for w in warnings[:10])
        if len(warnings) > 10:
            lines.append(f"…and {len(warnings) - 10} more")

    lines.append(f"\n📎 Full data attached as `{filename}`.")

    discord_send_file(config, {"content": "\n".join(lines)}, filename, digest, target=target)
    print(f"✅ {source_label} digest sent!")