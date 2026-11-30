import os
import config
from discord import test_discord_connection
from send_digest import send_digest
from youtube import check_youtube


def _check_discord():
    return (
        os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch"
        or os.getenv("TEST_DISCORD", "").lower() in ("1", "true", "yes")
    )


if __name__ == "__main__":
    results = []
    warnings = []

    if _check_discord():
        test_discord_connection(config)

    check_youtube(results, warnings, config)

    print(f"\nTotal YouTube results: {len(results)}")

    send_digest(
        results=results,
        source_label="YouTube",
        filters={
            "min_views": f"{config.MIN_VIEWS:,}",
            "min_like_ratio": f"{config.MIN_LIKE_RATIO:.0%}",
            "durations": ", ".join(config.DURATION_TYPES),
            "language": config.LANGUAGE,
        },
        warnings=warnings,
        config=config,
        target="youtube",
        filename_prefix="youtube_digest",
    )