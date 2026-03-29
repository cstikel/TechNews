from __future__ import annotations

from datetime import datetime, timezone

import praw

from helpers.models import UpdateItem


def fetch(config: dict) -> list[UpdateItem]:
    """
    Load posts from a subreddit. Expects merged config including:
    client_id, client_secret, user_agent, subreddit, limit (optional),
    time_filter (optional: hour, day, week, month, year, all) — default 'day'.
    """
    reddit = praw.Reddit(
        client_id=config["client_id"],
        client_secret=config["client_secret"],
        user_agent=config["user_agent"],
    )
    name = config["subreddit"].strip()
    if name.startswith("r/"):
        name = name[2:]
    limit = int(config.get("limit", 15))
    time_filter = config.get("time_filter", "day")
    sub = reddit.subreddit(name)
    source_label = f"reddit:r/{name}"
    now = datetime.now(timezone.utc)

    items: list[UpdateItem] = []
    for submission in sub.top(time_filter=time_filter, limit=limit):
        url = submission.url
        if submission.is_self:
            url = f"https://www.reddit.com{submission.permalink}"
        text = submission.selftext if submission.is_self else None
        items.append(
            UpdateItem(
                title=submission.title,
                url=url,
                source=source_label,
                text=text,
                fetched_at=now,
                extra={
                    "score": submission.score,
                    "num_comments": submission.num_comments,
                },
            )
        )
    return items
