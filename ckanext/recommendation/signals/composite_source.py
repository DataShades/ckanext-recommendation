from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import datetime
from typing import Any

from ckanext.recommendation.signals.base import InteractionSource
from ckanext.recommendation.types import InteractionRecord


class CompositeInteractionSource(InteractionSource):
    name = "composite"

    def __init__(self, sources: Sequence[InteractionSource]):
        self._sources = list(sources)

    def is_available(self) -> bool:
        return all(source.is_available() for source in self._sources)

    def validate_available(self) -> None:
        for source in self._sources:
            source.validate_available()

    def status(self) -> dict[str, Any]:
        child_statuses = [source.status() for source in self._sources]
        return {
            "name": self.name,
            "available": all(status["available"] for status in child_statuses),
            "implemented": True,
            "runtime_supported": all(status.get("runtime_supported", True) for status in child_statuses),
            "sources": child_statuses,
        }

    def cache_signature(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "sources": [source.cache_signature() for source in self._sources],
        }

    def get_supported_object_types(self) -> list[str]:
        merged: set[str] = set()
        for source in self._sources:
            merged.update(source.get_supported_object_types())
        return sorted(merged)

    def get_positive_interactions(
        self,
        object_types: Sequence[str],
        since: datetime | None = None,
    ) -> Iterable[InteractionRecord]:
        merged: list[InteractionRecord] = []
        for source in self._sources:
            merged.extend(source.get_positive_interactions(object_types, since=since))
        return merged

    def get_user_interactions(
        self,
        user_id: str,
        object_types: Sequence[str],
    ) -> Iterable[InteractionRecord]:
        merged: list[InteractionRecord] = []
        for source in self._sources:
            merged.extend(source.get_user_interactions(user_id, object_types))
        return merged
