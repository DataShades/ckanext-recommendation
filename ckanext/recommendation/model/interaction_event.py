from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass(slots=True)
class InteractionEventStub:
    """Placeholder for the future normalized interaction-event model."""

    user_id: str | None = None
    item_id: str = ""
    item_type: str = ""
    signal_type: str = ""
    weight: float = 0.0
    created_at: datetime | None = None
    session_id: str | None = None
    context_json: dict[str, Any] = field(default_factory=dict)
    source: str = ""
