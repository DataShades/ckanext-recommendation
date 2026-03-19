from __future__ import annotations

import hashlib
import json
from typing import Any

import ckan.plugins.toolkit as tk
from ckan import model, types

from ckanext.recommendation import config
from ckanext.recommendation.engines.collaborative import (
    CollaborativeFilteringEngine,
    CollaborativeFilteringModel,
)
from ckanext.recommendation.services.cache_service import get_cache_service
from ckanext.recommendation.signals.base import InteractionSource
from ckanext.recommendation.signals.composite_source import CompositeInteractionSource
from ckanext.recommendation.signals.likes_source import LikesInteractionSource
from ckanext.recommendation.signals.table_source import TableInteractionSource
from ckanext.recommendation.types import RecommendationEntry


def _normalize_string_list(value: Any) -> list[str]:
    if value in (None, ""):
        return []

    raw_items: list[str] = []
    if isinstance(value, str):
        raw_items = [value]
    elif isinstance(value, (list | tuple | set)):
        for item in value:
            if item in (None, ""):
                continue
            if not isinstance(item, str):
                raise ValueError("Expected a list of strings.")
            raw_items.append(item)
    else:
        raise ValueError("Expected a list of strings.")

    normalized: list[str] = []
    for item in raw_items:
        cleaned = item.replace(",", " ")
        normalized.extend(part for part in cleaned.split() if part)

    return normalized


class RecommendationService:
    def __init__(self):
        self._cache = get_cache_service()

    def validate_static_config(self) -> None:
        if not tk.config[config.ENABLED]:
            return

        allowed_types = self._validate_object_type_config()
        self._validate_show_action_config(allowed_types)
        self._validate_source_config()
        self._validate_algorithm_config()
        self._validate_limit_config()
        self._validate_interaction_thresholds()
        self._validate_signal_config()

    def _validate_object_type_config(self) -> list[str]:
        allowed_types = self._configured_object_types()
        if not allowed_types:
            raise RuntimeError("ckanext.recommendation.object_types must contain at least one object type.")

        default_type = str(tk.config[config.DEFAULT_OBJECT_TYPE]).strip()
        if not default_type:
            raise RuntimeError("ckanext.recommendation.default_object_type must not be empty.")
        if default_type not in allowed_types:
            raise RuntimeError(
                "ckanext.recommendation.default_object_type must be one of ckanext.recommendation.object_types."
            )

        return allowed_types

    def _validate_show_action_config(self, allowed_types: list[str]) -> None:
        show_actions = self._configured_show_actions()
        missing_show_actions = sorted(set(allowed_types) - set(show_actions))
        if missing_show_actions:
            raise RuntimeError(
                "ckanext.recommendation.type_show_actions must define CKAN show actions "
                "for every configured object type. Missing mappings: " + ", ".join(missing_show_actions)
            )

    def _validate_source_config(self) -> None:
        source_name = self._configured_source_name()
        if source_name not in config.SUPPORTED_SOURCES:
            raise RuntimeError(f"Unsupported recommendation source: {source_name!r}.")

        configured_sources = self._configured_sources()
        if "composite" in configured_sources:
            raise RuntimeError(
                "ckanext.recommendation.sources must contain concrete source names and cannot include `composite`."
            )

        invalid_sources = [source for source in configured_sources if source not in config.SUPPORTED_SOURCES]
        if invalid_sources:
            raise RuntimeError("Unsupported recommendation sources configured: " + ", ".join(sorted(invalid_sources)))

    def _validate_algorithm_config(self) -> None:
        algorithm = str(tk.config[config.ALGORITHM]).strip()
        if algorithm not in config.SUPPORTED_ALGORITHMS:
            raise RuntimeError(f"Unsupported recommendation algorithm: {algorithm!r}.")

        similarity = str(tk.config[config.SIMILARITY]).strip()
        if similarity not in config.SUPPORTED_SIMILARITIES:
            raise RuntimeError(f"Unsupported recommendation similarity: {similarity!r}.")

        cache_backend = str(tk.config[config.CACHE_BACKEND]).strip()
        if cache_backend not in config.SUPPORTED_CACHE_BACKENDS:
            raise RuntimeError(f"Unsupported recommendation cache backend: {cache_backend!r}.")

    def _validate_limit_config(self) -> None:
        if tk.config[config.DEFAULT_LIMIT] < 0:
            raise RuntimeError("ckanext.recommendation.default_limit must be a non-negative integer.")
        if tk.config[config.MAX_LIMIT] < 0:
            raise RuntimeError("ckanext.recommendation.max_limit must be a non-negative integer.")
        if tk.config[config.DEFAULT_LIMIT] > tk.config[config.MAX_LIMIT]:
            raise RuntimeError(
                "ckanext.recommendation.default_limit must be less than or equal to ckanext.recommendation.max_limit."
            )

    def _validate_interaction_thresholds(self) -> None:
        if tk.config[config.MIN_INTERACTIONS_PER_ITEM] < 1:
            raise RuntimeError("ckanext.recommendation.min_interactions_per_item must be at least 1.")
        if tk.config[config.MIN_INTERACTIONS_PER_USER] < 1:
            raise RuntimeError("ckanext.recommendation.min_interactions_per_user must be at least 1.")

    def _validate_signal_config(self) -> None:
        if tk.config[config.LIKES_SIGNAL_WEIGHT] <= 0:
            raise RuntimeError("ckanext.recommendation.likes.signal_weight must be positive.")

    def item_suggestions(
        self,
        context: types.Context,
        data_dict: dict[str, Any],
    ) -> dict[str, Any]:
        source = self._validate_runtime()

        object_type = self._validate_single_type(data_dict["type"])
        self._ensure_visible_item(
            context,
            item_id=data_dict["id"],
            object_type=object_type,
        )

        limit = self._resolve_limit(data_dict)
        offset = self._resolve_offset(data_dict)
        include_scores = self._resolve_include_scores(data_dict)
        exclude_ids = self._validate_string_list(
            data_dict.get("exclude_ids"),
            field_name="exclude_ids",
        )

        model_obj, source_name, _cache_key = self._get_model(
            [object_type],
            source=source,
        )
        results = model_obj.similar_items(
            item_id=data_dict["id"],
            item_type=object_type,
            exclude_ids=exclude_ids,
        )
        results = self._filter_visible_results(context, results)

        page = results[offset : offset + limit]
        return self._format_results(
            source_name=source_name,
            algorithm="item_cf",
            subject={"id": data_dict["id"], "type": object_type},
            results=page,
            include_scores=include_scores,
        )

    def user_suggestions(
        self,
        context: types.Context,
        data_dict: dict[str, Any],
    ) -> dict[str, Any]:
        source = self._validate_runtime()

        user = self._resolve_target_user(context, data_dict.get("user_id"))
        requested_types = self._resolve_requested_types(data_dict.get("types"))
        limit = self._resolve_limit(data_dict)
        offset = self._resolve_offset(data_dict)
        include_scores = self._resolve_include_scores(data_dict)
        exclude_ids = self._validate_string_list(
            data_dict.get("exclude_ids"),
            field_name="exclude_ids",
        )

        model_obj, source_name, _cache_key = self._get_model(
            requested_types,
            source=source,
        )
        results = model_obj.recommend_for_user(
            user_id=user.id,
            object_types=requested_types,
            exclude_ids=exclude_ids,
            exclude_already_interacted=tk.config[config.EXCLUDE_ALREADY_INTERACTED],
        )
        results = self._filter_visible_results(context, results)

        page = results[offset : offset + limit]
        return self._format_results(
            source_name=source_name,
            algorithm="user_profile_cf",
            subject={"user_id": user.id},
            results=page,
            include_scores=include_scores,
        )

    def status_show(self) -> dict[str, Any]:
        self.validate_static_config()

        active_source = self._build_source()
        concrete_source_names = self._configured_sources()

        return {
            "enabled": tk.config[config.ENABLED],
            "source": active_source.name,
            "source_status": active_source.status(),
            "configured_sources": concrete_source_names,
            "sources": [self._build_source(source_name).status() for source_name in concrete_source_names],
            "algorithm": str(tk.config[config.ALGORITHM]).strip(),
            "allowed_object_types": self._configured_object_types(),
            "default_object_type": str(tk.config[config.DEFAULT_OBJECT_TYPE]).strip(),
            "type_show_actions": self._configured_show_actions(),
            "models": self._model_statuses(active_source),
            "cache": self._cache.status(),
        }

    def rebuild_index(
        self,
        object_types: list[str] | None = None,
        source_name: str | None = None,
    ) -> dict[str, Any]:
        source = self._validate_runtime(source_name=source_name)

        if object_types:
            resolved_types = self._resolve_requested_types(object_types)
        else:
            resolved_types = self._configured_object_types()

        model_obj, resolved_source_name, cache_key = self._get_model(
            resolved_types,
            force_rebuild=True,
            source=source,
        )

        return {
            "source": resolved_source_name,
            "algorithm": str(tk.config[config.ALGORITHM]).strip(),
            "subject": {"types": resolved_types},
            "count": 0,
            "results": [],
            "cache_key": cache_key,
            "stats": model_obj.stats(),
            "source_status": source.status(),
        }

    def _validate_runtime(
        self,
        source_name: str | None = None,
    ) -> InteractionSource:
        self.validate_static_config()
        source = self._build_source(source_name)
        source.validate_available()
        return source

    def _configured_source_name(self) -> str:
        return str(tk.config[config.SOURCE]).strip()

    def _configured_sources(self) -> list[str]:
        try:
            configured_sources = _normalize_string_list(tk.config[config.SOURCES])
        except ValueError as err:
            raise RuntimeError(str(err)) from err
        if not configured_sources:
            return ["likes"]
        return list(dict.fromkeys(configured_sources))

    def _configured_object_types(self) -> list[str]:
        try:
            object_types = _normalize_string_list(tk.config[config.OBJECT_TYPES])
        except ValueError as err:
            raise RuntimeError(str(err)) from err
        return list(dict.fromkeys(object_types))

    def _configured_show_actions(self) -> dict[str, str]:
        raw_value = tk.config[config.TYPE_SHOW_ACTIONS]
        if isinstance(raw_value, dict):
            raw_mapping = raw_value
        elif isinstance(raw_value, str):
            try:
                raw_mapping = json.loads(raw_value)
            except json.JSONDecodeError as err:
                raise RuntimeError("ckanext.recommendation.type_show_actions must be a JSON object.") from err
        else:
            raise RuntimeError("ckanext.recommendation.type_show_actions must be a JSON object.")

        if not isinstance(raw_mapping, dict):
            raise RuntimeError("ckanext.recommendation.type_show_actions must be a JSON object.")

        normalized: dict[str, str] = {}
        for object_type, action_name in raw_mapping.items():
            if not isinstance(object_type, str) or not object_type.strip():
                raise RuntimeError("ckanext.recommendation.type_show_actions keys must be non-empty strings.")
            if not isinstance(action_name, str) or not action_name.strip():
                raise RuntimeError("ckanext.recommendation.type_show_actions values must be non-empty strings.")
            normalized[object_type.strip()] = action_name.strip()

        return normalized

    def _resolve_requested_types(self, raw_types: Any) -> list[str]:
        if raw_types in (None, []):
            raw_types = [str(tk.config[config.DEFAULT_OBJECT_TYPE]).strip()]
        return self._validate_type_subset(raw_types, field_name="types")

    def _validate_single_type(self, raw_type: Any) -> str:
        types_list = self._validate_type_subset([raw_type], field_name="type")
        return types_list[0]

    def _validate_type_subset(
        self,
        raw_types: Any,
        field_name: str,
    ) -> list[str]:
        requested_types = self._validate_string_list(raw_types, field_name)
        if not requested_types:
            raise tk.ValidationError({field_name: ["At least one type is required."]})

        allowed_types = set(self._configured_object_types())
        invalid_types = sorted(set(requested_types) - allowed_types)
        if invalid_types:
            raise tk.ValidationError({field_name: ["Unsupported object types: " + ", ".join(invalid_types)]})

        return list(dict.fromkeys(requested_types))

    def _validate_string_list(self, raw_value: Any, field_name: str) -> list[str]:
        try:
            normalized = _normalize_string_list(raw_value)
        except ValueError as err:
            raise tk.ValidationError({field_name: [str(err)]}) from err
        return list(dict.fromkeys(normalized))

    def _resolve_target_user(
        self,
        context: types.Context,
        raw_user_id: Any,
    ) -> model.User:
        user_ref = raw_user_id
        if not user_ref:
            auth_user = context.get("auth_user_obj")
            if isinstance(auth_user, model.User):
                return auth_user
            user_ref = context.get("user")

        user = model.User.get(user_ref)
        if user is None:
            raise tk.ValidationError({"user_id": ["User not found."]})
        return user

    def _resolve_limit(self, data_dict: dict[str, Any]) -> int:
        raw_limit = data_dict.get("limit")
        limit = tk.config[config.DEFAULT_LIMIT] if raw_limit in (None, "") else int(raw_limit)
        max_limit = tk.config[config.MAX_LIMIT]
        if limit > max_limit:
            raise tk.ValidationError({"limit": [f"limit must be less than or equal to {max_limit}."]})
        return limit

    def _resolve_offset(self, data_dict: dict[str, Any]) -> int:
        raw_offset = data_dict.get("offset")
        return 0 if raw_offset in (None, "") else int(raw_offset)

    def _resolve_include_scores(self, data_dict: dict[str, Any]) -> bool:
        raw_flag = data_dict.get("include_scores")
        if raw_flag in (None, ""):
            return tk.config[config.INCLUDE_SCORES_DEFAULT]
        if isinstance(raw_flag, bool):
            return raw_flag
        if isinstance(raw_flag, str):
            return raw_flag.strip().lower() in {"1", "true", "yes", "on"}
        return bool(raw_flag)

    def _build_source(self, source_name: str | None = None) -> InteractionSource:
        resolved_name = (source_name or self._configured_source_name()).strip()
        if resolved_name == "likes":
            return LikesInteractionSource()
        if resolved_name == "table":
            return TableInteractionSource()
        if resolved_name == "composite":
            sources = [self._build_source(name) for name in self._configured_sources()]
            return CompositeInteractionSource(sources)
        raise tk.ValidationError({"source": [f"Unsupported source: {resolved_name}"]})

    def _build_engine(self) -> CollaborativeFilteringEngine:
        return CollaborativeFilteringEngine(
            similarity=str(tk.config[config.SIMILARITY]).strip(),
            min_interactions_per_item=tk.config[config.MIN_INTERACTIONS_PER_ITEM],
            min_interactions_per_user=tk.config[config.MIN_INTERACTIONS_PER_USER],
        )

    def _get_model(
        self,
        object_types: list[str],
        force_rebuild: bool = False,
        source: InteractionSource | None = None,
        source_name: str | None = None,
    ) -> tuple[CollaborativeFilteringModel, str, str]:
        normalized_types = sorted(set(object_types))
        active_source = source or self._build_source(source_name)
        cache_key = self._model_cache_key(
            source=active_source,
            object_types=normalized_types,
        )

        if not force_rebuild:
            cached = self._cache.get(cache_key)
            if isinstance(cached, CollaborativeFilteringModel):
                return cached, active_source.name, cache_key

        engine = self._build_engine()
        interactions = list(active_source.get_positive_interactions(normalized_types))
        model_obj = engine.build(interactions, normalized_types)
        self._cache.set(cache_key, model_obj)
        return model_obj, active_source.name, cache_key

    def _model_cache_key(
        self,
        source: InteractionSource,
        object_types: list[str],
    ) -> str:
        payload = {
            "source": source.name,
            "source_signature": source.cache_signature(),
            "configured_sources": self._configured_sources(),
            "object_types": object_types,
            "algorithm": str(tk.config[config.ALGORITHM]).strip(),
            "similarity": str(tk.config[config.SIMILARITY]).strip(),
            "min_item": tk.config[config.MIN_INTERACTIONS_PER_ITEM],
            "min_user": tk.config[config.MIN_INTERACTIONS_PER_USER],
            "exclude_already_interacted": tk.config[config.EXCLUDE_ALREADY_INTERACTED],
        }
        signature = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()
        return f"recommendation:model:{signature}"

    def _model_statuses(self, source: InteractionSource) -> list[dict[str, Any]]:
        configured_types = self._configured_object_types()
        variants: list[list[str]] = [[object_type] for object_type in configured_types]
        if len(configured_types) > 1:
            variants.append(configured_types)

        statuses: list[dict[str, Any]] = []
        seen: set[tuple[str, ...]] = set()
        for object_types in variants:
            normalized_types = tuple(sorted(set(object_types)))
            if normalized_types in seen:
                continue
            seen.add(normalized_types)

            cache_key = self._model_cache_key(source, list(normalized_types))
            cached_model = self._cache.get(cache_key)
            model_cached = isinstance(cached_model, CollaborativeFilteringModel)
            statuses.append(
                {
                    "object_types": list(normalized_types),
                    "cache_key": cache_key,
                    "cached": model_cached,
                    "stats": cached_model.stats() if model_cached else None,
                }
            )

        return statuses

    def _visibility_context(self, context: types.Context) -> types.Context:
        visibility_context = dict(context)
        visibility_context.pop("ignore_auth", None)

        auth_user = visibility_context.get("auth_user_obj")
        if isinstance(auth_user, model.User):
            visibility_context["user"] = auth_user.name
            return visibility_context

        user_ref = visibility_context.get("user")
        user_obj = model.User.get(user_ref) if user_ref else None
        if user_obj is not None:
            visibility_context["auth_user_obj"] = user_obj
            visibility_context["user"] = user_obj.name
            return visibility_context

        visibility_context["auth_user_obj"] = model.AnonymousUser()
        visibility_context["user"] = ""
        return visibility_context

    def _show_action_name(self, object_type: str) -> str:
        action_name = self._configured_show_actions().get(object_type)
        if action_name:
            return action_name
        raise tk.ValidationError(
            {
                "object_type": [
                    f"No CKAN show action mapping is configured for recommendation object type `{object_type}`."
                ]
            }
        )

    def _get_show_action(
        self,
        object_type: str,
    ):
        action_name = self._show_action_name(object_type)
        try:
            return tk.get_action(action_name)
        except KeyError as err:
            raise tk.ValidationError(
                {
                    "object_type": [
                        "Recommendation object type "
                        f"`{object_type}` is mapped to CKAN show action "
                        f"`{action_name}`, but that action is not registered."
                    ]
                }
            ) from err

    def _show_item(
        self,
        context: types.Context,
        item_id: str,
        object_type: str,
    ) -> dict[str, Any]:
        action = self._get_show_action(object_type)
        return action(
            self._visibility_context(context),
            {"id": item_id},
        )

    def _ensure_visible_item(
        self,
        context: types.Context,
        item_id: str,
        object_type: str,
    ) -> None:
        self._show_item(context, item_id, object_type)

    def _filter_visible_results(
        self,
        context: types.Context,
        results: list[RecommendationEntry],
    ) -> list[RecommendationEntry]:
        filtered: list[RecommendationEntry] = []
        for entry in results:
            try:
                self._show_item(
                    context,
                    item_id=entry.item_id,
                    object_type=entry.item_type,
                )
            except (tk.NotAuthorized, tk.ObjectNotFound):
                continue
            filtered.append(entry)
        return filtered

    def _format_results(
        self,
        source_name: str,
        algorithm: str,
        subject: dict[str, Any],
        results: list[RecommendationEntry],
        include_scores: bool,
    ) -> dict[str, Any]:
        serialized_results = []
        for entry in results:
            item = {"id": entry.item_id, "type": entry.item_type}
            if include_scores:
                item["score"] = round(entry.score, 12)
            serialized_results.append(item)

        return {
            "source": source_name,
            "algorithm": algorithm,
            "subject": subject,
            "count": len(serialized_results),
            "results": serialized_results,
        }


_RECOMMENDATION_SERVICE = RecommendationService()


def get_recommendation_service() -> RecommendationService:
    return _RECOMMENDATION_SERVICE
