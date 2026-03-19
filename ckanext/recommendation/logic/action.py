from __future__ import annotations

from typing import Any

import ckan.plugins.toolkit as tk
from ckan import types

from ckanext.recommendation.logic import schema
from ckanext.recommendation.services.recommendation_service import (
    get_recommendation_service,
)


@tk.side_effect_free
@tk.validate_action_data(schema.recommendation_item_suggestions)
def recommendation_item_suggestions(
    context: types.Context,
    data_dict: dict[str, Any],
):
    return get_recommendation_service().item_suggestions(context, data_dict)


@tk.side_effect_free
@tk.validate_action_data(schema.recommendation_user_suggestions)
def recommendation_user_suggestions(
    context: types.Context,
    data_dict: dict[str, Any],
):
    return get_recommendation_service().user_suggestions(context, data_dict)


@tk.side_effect_free
def recommendation_status_show(
    context: types.Context,
    data_dict: dict[str, Any],
):
    return get_recommendation_service().status_show()


@tk.validate_action_data(schema.recommendation_rebuild)
def recommendation_rebuild(
    context: types.Context,
    data_dict: dict[str, Any],
):
    return get_recommendation_service().rebuild_index(
        object_types=data_dict.get("types"),
        source_name=data_dict.get("source"),
    )
