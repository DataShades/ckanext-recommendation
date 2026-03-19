from __future__ import annotations

from ckanext.recommendation.engines.collaborative import (
    CollaborativeFilteringEngine,
)
from ckanext.recommendation.types import InteractionRecord


def _interaction(user_id: str, item_id: str, item_type: str = "package"):
    return InteractionRecord(
        user_id=user_id,
        item_id=item_id,
        item_type=item_type,
        signal_type="like",
        weight=1.0,
        created_at=None,
        source="likes",
    )


def test_collaborative_engine_returns_similar_items():
    engine = CollaborativeFilteringEngine(
        similarity="cosine",
        min_interactions_per_item=1,
        min_interactions_per_user=1,
    )
    model = engine.build(
        [
            _interaction("alice", "pkg-1"),
            _interaction("alice", "pkg-2"),
            _interaction("bob", "pkg-1"),
            _interaction("bob", "pkg-2"),
            _interaction("bob", "pkg-3"),
            _interaction("carol", "pkg-1"),
            _interaction("carol", "pkg-3"),
        ],
        ["package"],
    )

    results = model.similar_items("pkg-2", "package")

    assert [entry.item_id for entry in results] == ["pkg-1", "pkg-3"]
    assert results[0].score > results[1].score


def test_collaborative_engine_excludes_already_interacted_items():
    engine = CollaborativeFilteringEngine(
        similarity="cosine",
        min_interactions_per_item=1,
        min_interactions_per_user=1,
    )
    model = engine.build(
        [
            _interaction("alice", "pkg-1"),
            _interaction("alice", "pkg-2"),
            _interaction("bob", "pkg-1"),
            _interaction("bob", "pkg-2"),
            _interaction("bob", "pkg-3"),
            _interaction("carol", "pkg-1"),
            _interaction("carol", "pkg-3"),
        ],
        ["package"],
    )

    results = model.recommend_for_user("alice", ["package"])

    assert [entry.item_id for entry in results] == ["pkg-3"]


def test_collaborative_engine_keeps_types_isolated():
    engine = CollaborativeFilteringEngine(
        similarity="cosine",
        min_interactions_per_item=1,
        min_interactions_per_user=1,
    )
    model = engine.build(
        [
            _interaction("alice", "pkg-1", "package"),
            _interaction("alice", "pkg-2", "package"),
            _interaction("bob", "pkg-1", "package"),
            _interaction("bob", "pkg-2", "package"),
            _interaction("alice", "res-1", "resource"),
            _interaction("alice", "res-2", "resource"),
            _interaction("bob", "res-1", "resource"),
            _interaction("bob", "res-2", "resource"),
        ],
        ["package", "resource"],
    )

    package_results = model.similar_items("pkg-1", "package")
    resource_results = model.similar_items("res-1", "resource")

    assert [entry.item_id for entry in package_results] == ["pkg-2"]
    assert [entry.item_id for entry in resource_results] == ["res-2"]
