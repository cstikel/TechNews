from __future__ import annotations

import os

from openai import OpenAI

from helpers.models import UpdateItem


def summarize_items(
    items: list[UpdateItem],
    api_key: str | None,
    model: str,
) -> str:
    """
    Produce a single digest string from collected items using the OpenAI API.
    api_key may be None if OPENAI_API_KEY is set in the environment.
    """
    key = api_key or os.environ.get("OPENAI_API_KEY")
    if not key:
        raise ValueError("OpenAI API key missing: set openai.api_key in config or OPENAI_API_KEY")

    if not items:
        return "No items to summarize."

    lines = []
    for i, item in enumerate(items, start=1):
        block = f"{i}. [{item.source}] {item.title}\n   URL: {item.url}"
        if item.text:
            snippet = item.text.strip()
            if len(snippet) > 800:
                snippet = snippet[:800] + "…"
            block += f"\n   Content: {snippet}"
        lines.append(block)

    user_content = (
        "Summarize the following items into a concise daily digest. "
        "Group by theme if helpful. Use bullet points. "
        "Keep URLs mentioned where relevant.\n\n"
        + "\n\n".join(lines)
    )

    client = OpenAI(api_key=key)
    response = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "system",
                "content": "You write clear, scannable daily digests for a busy reader.",
            },
            {"role": "user", "content": user_content},
        ],
    )
    choice = response.choices[0]
    if not choice.message.content:
        return ""
    return choice.message.content.strip()
