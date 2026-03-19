from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

ItemKey = tuple[str, str]


@dataclass(frozen=True, slots=True)
class InteractionRecord:
    user_id: str
    item_id: str
    item_type: str
    signal_type: str
    weight: float
    created_at: datetime | None
    source: str


@dataclass(frozen=True, slots=True)
class RecommendationEntry:
    item_id: str
    item_type: str
    score: float
