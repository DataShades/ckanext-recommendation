from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import datetime
from typing import Any

import ckan.plugins.toolkit as tk

from ckanext.recommendation import config
from ckanext.recommendation.signals.base import InteractionSource
from ckanext.recommendation.types import InteractionRecord


class TableInteractionSource(InteractionSource):
    """Stub for the future normalized interaction-event table."""

    name = "table"

    def is_available(self) -> bool:
        return False

    def validate_available(self) -> None:
        if not tk.config[config.FUTURE_INTERACTION_TABLE_ENABLED]:
            raise RuntimeError("Recommendation source `table` is disabled by configuration.")
        raise RuntimeError("Recommendation source `table` is a reserved stub and is not implemented yet.")

    def status(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "available": False,
            "enabled": tk.config[config.FUTURE_INTERACTION_TABLE_ENABLED],
            "implemented": False,
            "runtime_supported": False,
            "table_name": str(tk.config[config.FUTURE_INTERACTION_TABLE_NAME]).strip(),
        }

    def cache_signature(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "enabled": tk.config[config.FUTURE_INTERACTION_TABLE_ENABLED],
            "runtime_supported": False,
            "table_name": str(tk.config[config.FUTURE_INTERACTION_TABLE_NAME]).strip(),
        }

    def get_supported_object_types(self) -> list[str]:
        return []

    def get_positive_interactions(
        self,
        object_types: Sequence[str],
        since: datetime | None = None,
    ) -> Iterable[InteractionRecord]:
        return []

    def get_user_interactions(
        self,
        user_id: str,
        object_types: Sequence[str],
    ) -> Iterable[InteractionRecord]:
        return []
