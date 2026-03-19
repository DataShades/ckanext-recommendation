from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable, Sequence

from ckanext.recommendation.types import InteractionRecord, RecommendationEntry


class RecommendationModel(ABC):
    @abstractmethod
    def similar_items(
        self,
        item_id: str,
        item_type: str,
        exclude_ids: Sequence[str] | None = None,
    ) -> list[RecommendationEntry]:
        raise NotImplementedError

    @abstractmethod
    def recommend_for_user(
        self,
        user_id: str,
        object_types: Sequence[str],
        exclude_ids: Sequence[str] | None = None,
        exclude_already_interacted: bool = True,
    ) -> list[RecommendationEntry]:
        raise NotImplementedError

    @abstractmethod
    def stats(self) -> dict[str, int]:
        raise NotImplementedError


class RecommendationEngine(ABC):
    name = "base"

    @abstractmethod
    def build(
        self,
        interactions: Iterable[InteractionRecord],
        object_types: Sequence[str],
    ) -> RecommendationModel:
        raise NotImplementedError
