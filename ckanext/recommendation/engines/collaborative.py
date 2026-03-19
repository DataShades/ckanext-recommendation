from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from math import sqrt

from ckanext.recommendation.engines.base import (
    RecommendationEngine,
    RecommendationModel,
)
from ckanext.recommendation.types import InteractionRecord, ItemKey, RecommendationEntry


def _ordered_pair(first: ItemKey, second: ItemKey) -> tuple[ItemKey, ItemKey]:
    return (first, second) if first <= second else (second, first)


def _invert_user_items(
    user_items: dict[str, dict[ItemKey, float]],
) -> dict[ItemKey, dict[str, float]]:
    item_users: dict[ItemKey, dict[str, float]] = defaultdict(dict)
    for user_id, items in user_items.items():
        for item_key, weight in items.items():
            item_users[item_key][user_id] = weight
    return dict(item_users)


@dataclass(slots=True)
class CollaborativeFilteringModel(RecommendationModel):
    object_types: tuple[str, ...]
    user_items: dict[str, dict[ItemKey, float]]
    item_neighbors: dict[ItemKey, dict[ItemKey, float]]
    interaction_count: int

    def similar_items(
        self,
        item_id: str,
        item_type: str,
        exclude_ids: Sequence[str] | None = None,
    ) -> list[RecommendationEntry]:
        item_key = (item_type, item_id)
        excluded = set(exclude_ids or [])
        results = [
            RecommendationEntry(
                item_id=neighbor_id,
                item_type=neighbor_type,
                score=score,
            )
            for (neighbor_type, neighbor_id), score in self.item_neighbors.get(item_key, {}).items()
            if neighbor_id not in excluded
        ]
        return self._sorted_results(results)

    def recommend_for_user(
        self,
        user_id: str,
        object_types: Sequence[str],
        exclude_ids: Sequence[str] | None = None,
        exclude_already_interacted: bool = True,
    ) -> list[RecommendationEntry]:
        allowed_types = set(object_types)
        excluded = set(exclude_ids or [])
        interacted = self.user_items.get(user_id, {})
        if not interacted:
            return []

        scores: dict[ItemKey, float] = defaultdict(float)
        interacted_keys = {item_key for item_key in interacted if item_key[0] in allowed_types}

        for item_key, weight in interacted.items():
            if item_key[0] not in allowed_types:
                continue
            for candidate_key, similarity in self.item_neighbors.get(item_key, {}).items():
                if candidate_key[0] not in allowed_types:
                    continue
                if exclude_already_interacted and candidate_key in interacted_keys:
                    continue
                if candidate_key[1] in excluded:
                    continue
                scores[candidate_key] += similarity * weight

        results = [
            RecommendationEntry(
                item_id=item_id,
                item_type=item_type,
                score=score,
            )
            for (item_type, item_id), score in scores.items()
            if score > 0
        ]
        return self._sorted_results(results)

    def stats(self) -> dict[str, int]:
        similarity_edges = sum(len(neighbors) for neighbors in self.item_neighbors.values()) // 2
        item_count = len(self.item_neighbors)
        return {
            "interaction_count": self.interaction_count,
            "user_count": len(self.user_items),
            "item_count": item_count,
            "similarity_edges": similarity_edges,
        }

    def _sorted_results(
        self,
        results: Sequence[RecommendationEntry],
    ) -> list[RecommendationEntry]:
        return sorted(
            results,
            key=lambda item: (-item.score, item.item_type, item.item_id),
        )


class CollaborativeFilteringEngine(RecommendationEngine):
    name = "item_cf"

    def __init__(
        self,
        similarity: str,
        min_interactions_per_item: int,
        min_interactions_per_user: int,
    ):
        self._similarity = similarity
        self._min_interactions_per_item = min_interactions_per_item
        self._min_interactions_per_user = min_interactions_per_user

    def build(
        self,
        interactions: Iterable[InteractionRecord],
        object_types: Sequence[str],
    ) -> CollaborativeFilteringModel:
        allowed_types = set(object_types)
        user_items = self._aggregate_interactions(interactions, allowed_types)
        user_items = {
            user_id: items for user_id, items in user_items.items() if len(items) >= self._min_interactions_per_user
        }

        item_users = _invert_user_items(user_items)
        item_users = {
            item_key: users for item_key, users in item_users.items() if len(users) >= self._min_interactions_per_item
        }

        user_items = self._prune_user_items(user_items, item_users)
        item_users = _invert_user_items(user_items)
        item_users = {
            item_key: users for item_key, users in item_users.items() if len(users) >= self._min_interactions_per_item
        }
        user_items = self._prune_user_items(user_items, item_users)

        item_neighbors = self._build_similarity_index(user_items, item_users)

        return CollaborativeFilteringModel(
            object_types=tuple(object_types),
            user_items=user_items,
            item_neighbors=item_neighbors,
            interaction_count=sum(len(items) for items in user_items.values()),
        )

    def _aggregate_interactions(
        self,
        interactions: Iterable[InteractionRecord],
        allowed_types: set[str],
    ) -> dict[str, dict[ItemKey, float]]:
        user_items: dict[str, dict[ItemKey, float]] = defaultdict(dict)
        for interaction in interactions:
            if interaction.item_type not in allowed_types:
                continue
            if interaction.weight <= 0:
                continue
            item_key = (interaction.item_type, interaction.item_id)
            user_items[interaction.user_id][item_key] = (
                user_items[interaction.user_id].get(item_key, 0.0) + interaction.weight
            )
        return dict(user_items)

    def _prune_user_items(
        self,
        user_items: dict[str, dict[ItemKey, float]],
        item_users: dict[ItemKey, dict[str, float]],
    ) -> dict[str, dict[ItemKey, float]]:
        filtered: dict[str, dict[ItemKey, float]] = {}
        allowed_items = set(item_users)
        for user_id, items in user_items.items():
            kept = {item_key: weight for item_key, weight in items.items() if item_key in allowed_items}
            if len(kept) >= self._min_interactions_per_user:
                filtered[user_id] = kept
        return filtered

    def _build_similarity_index(
        self,
        user_items: dict[str, dict[ItemKey, float]],
        item_users: dict[ItemKey, dict[str, float]],
    ) -> dict[ItemKey, dict[ItemKey, float]]:
        if not user_items or not item_users:
            return {}

        numerators: dict[tuple[ItemKey, ItemKey], float] = defaultdict(float)
        intersections: dict[tuple[ItemKey, ItemKey], int] = defaultdict(int)
        item_support = {item_key: len(users) for item_key, users in item_users.items()}
        item_norms = {
            item_key: sqrt(sum(weight * weight for weight in users.values())) for item_key, users in item_users.items()
        }

        for items in user_items.values():
            item_entries = list(items.items())
            for index, (left_key, left_weight) in enumerate(item_entries):
                for right_key, right_weight in item_entries[index + 1 :]:
                    if left_key[0] != right_key[0]:
                        continue
                    pair = _ordered_pair(left_key, right_key)
                    numerators[pair] += left_weight * right_weight
                    intersections[pair] += 1

        neighbors: dict[ItemKey, dict[ItemKey, float]] = {item_key: {} for item_key in item_users}
        for pair, numerator in numerators.items():
            left_key, right_key = pair
            if self._similarity == "cosine":
                denominator = item_norms[left_key] * item_norms[right_key]
                score = 0.0 if denominator == 0 else numerator / denominator
            else:
                union = item_support[left_key] + item_support[right_key] - intersections[pair]
                score = 0.0 if union == 0 else intersections[pair] / union

            if score <= 0:
                continue

            neighbors[left_key][right_key] = score
            neighbors[right_key][left_key] = score

        return neighbors
