from __future__ import annotations

from ckan import types
from ckan.logic.schema import validator_args


@validator_args
def recommendation_item_suggestions(  # noqa PLR0913
    not_empty: types.Validator,
    unicode_safe: types.Validator,
    ignore_missing: types.Validator,
    natural_number_validator: types.Validator,
    boolean_validator: types.Validator,
    convert_to_list_if_string: types.Validator,
) -> types.Schema:
    return {
        "id": [not_empty, unicode_safe],
        "type": [not_empty, unicode_safe],
        "limit": [ignore_missing, natural_number_validator],
        "offset": [ignore_missing, natural_number_validator],
        "exclude_ids": [ignore_missing, convert_to_list_if_string],
        "include_scores": [ignore_missing, boolean_validator],
    }


@validator_args
def recommendation_user_suggestions(
    ignore_missing: types.Validator,
    unicode_safe: types.Validator,
    natural_number_validator: types.Validator,
    boolean_validator: types.Validator,
    convert_to_list_if_string: types.Validator,
) -> types.Schema:
    return {
        "user_id": [ignore_missing, unicode_safe],
        "limit": [ignore_missing, natural_number_validator],
        "offset": [ignore_missing, natural_number_validator],
        "types": [ignore_missing, convert_to_list_if_string],
        "exclude_ids": [ignore_missing, convert_to_list_if_string],
        "include_scores": [ignore_missing, boolean_validator],
    }


@validator_args
def recommendation_rebuild(
    ignore_missing: types.Validator,
    unicode_safe: types.Validator,
    convert_to_list_if_string: types.Validator,
) -> types.Schema:
    return {
        "types": [ignore_missing, convert_to_list_if_string],
        "source": [ignore_missing, unicode_safe],
    }
