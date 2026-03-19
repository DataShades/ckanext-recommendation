from __future__ import annotations

ENABLED = "ckanext.recommendation.enabled"
SOURCE = "ckanext.recommendation.source"
SOURCES = "ckanext.recommendation.sources"
ALGORITHM = "ckanext.recommendation.algorithm"

OBJECT_TYPES = "ckanext.recommendation.object_types"
DEFAULT_OBJECT_TYPE = "ckanext.recommendation.default_object_type"
TYPE_SHOW_ACTIONS = "ckanext.recommendation.type_show_actions"

MAX_LIMIT = "ckanext.recommendation.max_limit"
DEFAULT_LIMIT = "ckanext.recommendation.default_limit"
MIN_INTERACTIONS_PER_ITEM = "ckanext.recommendation.min_interactions_per_item"
MIN_INTERACTIONS_PER_USER = "ckanext.recommendation.min_interactions_per_user"

SIMILARITY = "ckanext.recommendation.similarity"
INCLUDE_SCORES_DEFAULT = "ckanext.recommendation.include_scores_default"

CACHE_ENABLED = "ckanext.recommendation.cache_enabled"
CACHE_BACKEND = "ckanext.recommendation.cache_backend"
CACHE_TTL = "ckanext.recommendation.cache_ttl"

LIKES_SIGNAL_WEIGHT = "ckanext.recommendation.likes.signal_weight"
LIKES_REQUIRE_EXTENSION = "ckanext.recommendation.likes.require_extension"

ALLOW_USER_ID_OVERRIDE = "ckanext.recommendation.allow_user_id_override"
EXCLUDE_ALREADY_INTERACTED = "ckanext.recommendation.exclude_already_interacted"

FUTURE_INTERACTION_TABLE_ENABLED = "ckanext.recommendation.future.interaction_table_enabled"
FUTURE_INTERACTION_TABLE_NAME = "ckanext.recommendation.future.interaction_table_name"

LIKES_TABLE_NAME = "likes_like"

SUPPORTED_SOURCES = ("likes", "table", "composite")
SUPPORTED_ALGORITHMS = ("item_cf",)
SUPPORTED_SIMILARITIES = ("cosine", "jaccard")
SUPPORTED_CACHE_BACKENDS = ("memory",)
