import os
import config
from discord import test_discord_connection
from send_digest import send_digest
from reddit import check_reddit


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

    check_reddit(results, warnings, config)

    print(f"\nTotal Reddit results: {len(results)}")

    source_desc = (
        ", ".join(config.REDDIT_SUBREDDITS)
        if config.REDDIT_SUBREDDITS
        else "r/popular"
    )

    send_digest(
        results=results,
        source_label="Reddit",
        filters={
            "source": source_desc,
            "sort": config.REDDIT_SORT,
            "min_score": f"{config.REDDIT_MIN_SCORE:,}",
            "min_comments": f"{config.REDDIT_MIN_COMMENTS:,}",
        },
        warnings=warnings,
        config=config,
        target="reddit",
        filename_prefix="reddit_digest",
    )