from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class UpdateItem:
    """A single piece of content collected from a source."""

    title: str
    url: str
    source: str
    text: str | None = None
    fetched_at: datetime | None = None
    extra: dict[str, Any] = field(default_factory=dict)
