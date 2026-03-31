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
        "Analyze the following items for emerging technology opportunities. "
        "Prioritize items that may represent investable opportunities or should be tracked closely.\n\n"
        "Return your response in this exact section order:\n"
        "1) Top 3 Opportunities This Week\n"
        "2) Watch But Not Invest Yet\n"
        "3) Noise / Hype To Ignore\n\n"
        "For each selected item include:\n"
        "- Opportunity score (1-10)\n"
        "- Confidence (low/medium/high)\n"
        "- Time horizon (near/medium/long)\n"
        "- Why it matters (2-3 bullets)\n"
        "- Key risks\n"
        "- What to track next (specific metrics/signals)\n"
        "- URL\n\n"
        "Also include one short 'Disconfirming Evidence' bullet for each Top 3 item "
        "(what would make the thesis wrong).\n\n"
        "If an item lacks credible details, place it under 'Noise / Hype To Ignore'.\n\n"
        + "\n\n".join(lines)
    )

    client = OpenAI(api_key=key)
    response = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a disciplined emerging-technology analyst. "
                    "Be concise, skeptical, and decision-oriented. "
                    "Do not provide financial advice; focus on research prioritization."
                ),
            },
            {"role": "user", "content": user_content},
        ],
    )
    choice = response.choices[0]
    if not choice.message.content:
        return ""
    return choice.message.content.strip()
