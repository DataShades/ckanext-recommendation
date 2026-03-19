from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable, Sequence
from datetime import datetime
from typing import Any

from ckanext.recommendation.types import InteractionRecord


class InteractionSource(ABC):
    name = "base"

    def is_available(self) -> bool:
        return True

    def validate_available(self) -> None:
        if not self.is_available():
            raise RuntimeError(f"Recommendation source `{self.name}` is unavailable.")

    def status(self) -> dict[str, Any]:
        return {"name": self.name, "available": self.is_available()}

    def cache_signature(self) -> dict[str, Any]:
        return {"name": self.name}

    @abstractmethod
    def get_supported_object_types(self) -> list[str]:
        raise NotImplementedError

    @abstractmethod
    def get_positive_interactions(
        self,
        object_types: Sequence[str],
        since: datetime | None = None,
    ) -> Iterable[InteractionRecord]:
        raise NotImplementedError

    @abstractmethod
    def get_user_interactions(
        self,
        user_id: str,
        object_types: Sequence[str],
    ) -> Iterable[InteractionRecord]:
        raise NotImplementedError
