from __future__ import annotations

import pytest

import ckan.plugins.toolkit as tk

from ckanext.recommendation import config
from ckanext.recommendation.services.recommendation_service import RecommendationService
from ckanext.recommendation.signals.likes_source import LikesInteractionSource


def _set_base_config(monkeypatch: pytest.MonkeyPatch) -> None:
    values = {
        config.ENABLED: True,
        config.SOURCE: "likes",
        config.SOURCES: "likes",
        config.ALGORITHM: "item_cf",
        config.OBJECT_TYPES: "package",
        config.DEFAULT_OBJECT_TYPE: "package",
        config.TYPE_SHOW_ACTIONS: '{"package": "package_show", "resource": "resource_show"}',
        config.MAX_LIMIT: 20,
        config.DEFAULT_LIMIT: 10,
        config.MIN_INTERACTIONS_PER_ITEM: 1,
        config.MIN_INTERACTIONS_PER_USER: 1,
        config.SIMILARITY: "cosine",
        config.INCLUDE_SCORES_DEFAULT: False,
        config.CACHE_ENABLED: True,
        config.CACHE_BACKEND: "memory",
        config.CACHE_TTL: 3600,
        config.LIKES_SIGNAL_WEIGHT: 1.0,
        config.LIKES_REQUIRE_EXTENSION: False,
        config.ALLOW_USER_ID_OVERRIDE: False,
        config.EXCLUDE_ALREADY_INTERACTED: True,
        config.FUTURE_INTERACTION_TABLE_ENABLED: False,
        config.FUTURE_INTERACTION_TABLE_NAME: "recommendation_interaction_event",
    }
    for key, value in values.items():
        monkeypatch.setitem(tk.config, key, value)


@pytest.mark.ckan_config("ckan.plugins", "likes recommendation")
@pytest.mark.usefixtures("with_plugins")
def test_model_cache_key_changes_when_configured_sources_change(monkeypatch):
    _set_base_config(monkeypatch)
    service = RecommendationService()
    source = LikesInteractionSource()

    first_key = service._model_cache_key(source, ["package"])

    monkeypatch.setitem(tk.config, config.SOURCES, "likes table")
    second_key = service._model_cache_key(source, ["package"])

    assert first_key != second_key


@pytest.mark.ckan_config("ckan.plugins", "likes recommendation")
@pytest.mark.usefixtures("with_plugins")
def test_model_cache_key_changes_when_source_signature_changes(monkeypatch):
    _set_base_config(monkeypatch)
    service = RecommendationService()
    source = LikesInteractionSource()

    first_key = service._model_cache_key(source, ["package"])

    monkeypatch.setitem(tk.config, config.LIKES_SIGNAL_WEIGHT, 2.0)
    second_key = service._model_cache_key(source, ["package"])

    assert first_key != second_key


@pytest.mark.ckan_config("ckan.plugins", "likes recommendation")
@pytest.mark.usefixtures("with_plugins")
def test_validate_static_config_rejects_empty_object_types(monkeypatch):
    _set_base_config(monkeypatch)
    monkeypatch.setitem(tk.config, config.OBJECT_TYPES, "")

    with pytest.raises(RuntimeError) as exc_info:
        RecommendationService().validate_static_config()

    assert "must contain at least one object type" in str(exc_info.value)


@pytest.mark.ckan_config("ckan.plugins", "likes recommendation")
@pytest.mark.usefixtures("with_plugins")
def test_validate_static_config_rejects_composite_in_sources(monkeypatch):
    _set_base_config(monkeypatch)
    monkeypatch.setitem(tk.config, config.SOURCES, "likes composite")

    with pytest.raises(RuntimeError) as exc_info:
        RecommendationService().validate_static_config()

    assert "cannot include `composite`" in str(exc_info.value)


@pytest.mark.ckan_config("ckan.plugins", "likes recommendation")
@pytest.mark.usefixtures("with_plugins")
def test_validate_static_config_rejects_invalid_show_action_mapping_json(monkeypatch):
    _set_base_config(monkeypatch)
    monkeypatch.setitem(tk.config, config.TYPE_SHOW_ACTIONS, "not-json")

    with pytest.raises(RuntimeError) as exc_info:
        RecommendationService().validate_static_config()

    assert "must be a JSON object" in str(exc_info.value)


@pytest.mark.ckan_config("ckan.plugins", "likes recommendation")
@pytest.mark.usefixtures("with_plugins")
def test_validate_static_config_rejects_missing_show_action_mapping(monkeypatch):
    _set_base_config(monkeypatch)
    monkeypatch.setitem(tk.config, config.OBJECT_TYPES, "package custom_type")

    with pytest.raises(RuntimeError) as exc_info:
        RecommendationService().validate_static_config()

    assert "Missing mappings: custom_type" in str(exc_info.value)
