from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import datetime
from typing import Any

import sqlalchemy as sa

import ckan.plugins as p
import ckan.plugins.toolkit as tk
from ckan import model

from ckanext.recommendation import config
from ckanext.recommendation.signals.base import InteractionSource
from ckanext.recommendation.types import InteractionRecord

LIKES_TABLE = sa.table(
    config.LIKES_TABLE_NAME,
    sa.column("object_id", sa.Text()),
    sa.column("object_type", sa.Text()),
    sa.column("user_id", sa.Text()),
    sa.column("created_at", sa.DateTime(timezone=True)),
)


class LikesInteractionSource(InteractionSource):
    name = "likes"

    def plugin_loaded(self) -> bool:
        return p.plugin_loaded("likes")

    def require_extension(self) -> bool:
        return tk.config[config.LIKES_REQUIRE_EXTENSION]

    def table_available(self) -> bool:
        try:
            bind = model.Session.get_bind()
            inspector = sa.inspect(bind)
            return bool(inspector.has_table(config.LIKES_TABLE_NAME))
        except sa.exc.SQLAlchemyError:
            return False

    def is_available(self) -> bool:
        if self.require_extension():
            return self.plugin_loaded() and self.table_available()
        return self.table_available()

    def validate_available(self) -> None:
        if self.require_extension() and not self.plugin_loaded():
            raise RuntimeError("Recommendation source `likes` requires the `likes` CKAN plugin to be enabled.")
        if not self.table_available():
            raise RuntimeError("Recommendation source `likes` requires the `likes_like` table.")

    def status(self) -> dict[str, Any]:
        plugin_loaded = self.plugin_loaded()
        table_available = self.table_available()
        return {
            "name": self.name,
            "available": self.is_available(),
            "implemented": True,
            "required": self.require_extension(),
            "runtime_supported": True,
            "plugin_loaded": plugin_loaded,
            "table_available": table_available,
            "table_name": config.LIKES_TABLE_NAME,
            "signal_weight": tk.config[config.LIKES_SIGNAL_WEIGHT],
        }

    def cache_signature(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "signal_weight": tk.config[config.LIKES_SIGNAL_WEIGHT],
            "require_extension": self.require_extension(),
        }

    def get_supported_object_types(self) -> list[str]:
        if not self.table_available():
            return []

        stmt = sa.select(sa.distinct(LIKES_TABLE.c.object_type)).order_by(LIKES_TABLE.c.object_type)
        rows = model.Session.execute(stmt)
        return [str(row[0]) for row in rows if row[0]]

    def get_positive_interactions(
        self,
        object_types: Sequence[str],
        since: datetime | None = None,
    ) -> Iterable[InteractionRecord]:
        if not self.table_available() or not object_types:
            return []

        stmt = self._base_stmt(object_types)
        if since is not None:
            stmt = stmt.where(LIKES_TABLE.c.created_at >= since)

        rows = model.Session.execute(stmt).mappings()
        return [self._row_to_record(row) for row in rows]

    def get_user_interactions(
        self,
        user_id: str,
        object_types: Sequence[str],
    ) -> Iterable[InteractionRecord]:
        if not self.table_available() or not object_types:
            return []

        stmt = self._base_stmt(object_types).where(LIKES_TABLE.c.user_id == user_id)
        rows = model.Session.execute(stmt).mappings()
        return [self._row_to_record(row) for row in rows]

    def _base_stmt(self, object_types: Sequence[str]) -> sa.Select:
        return sa.select(
            LIKES_TABLE.c.object_id,
            LIKES_TABLE.c.object_type,
            LIKES_TABLE.c.user_id,
            LIKES_TABLE.c.created_at,
        ).where(LIKES_TABLE.c.object_type.in_(tuple(object_types)))

    def _row_to_record(self, row: Any) -> InteractionRecord:
        return InteractionRecord(
            user_id=str(row["user_id"]),
            item_id=str(row["object_id"]),
            item_type=str(row["object_type"]),
            signal_type="like",
            weight=tk.config[config.LIKES_SIGNAL_WEIGHT],
            created_at=row["created_at"],
            source=self.name,
        )
