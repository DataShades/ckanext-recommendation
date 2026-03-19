from __future__ import annotations

from typing import Any

import ckan.plugins.toolkit as tk
from ckan import authz, model, types

from ckanext.recommendation import config


def _get_current_user_id(context: types.Context) -> str | None:
    auth_user = context.get("auth_user_obj")
    if isinstance(auth_user, model.User):
        return auth_user.id

    user_ref = context.get("user")
    if not user_ref:
        return None

    user = model.User.get(user_ref)
    if user is None:
        return None

    return user.id


@tk.auth_allow_anonymous_access
def recommendation_item_suggestions(
    context: types.Context,
    data_dict: dict[str, Any],
):
    return {"success": True}


@tk.auth_allow_anonymous_access
def recommendation_status_show(
    context: types.Context,
    data_dict: dict[str, Any],
):
    return {"success": True}


@tk.auth_sysadmins_check
def recommendation_user_suggestions(
    context: types.Context,
    data_dict: dict[str, Any],
):
    if authz.is_sysadmin(context.get("user")):
        return {"success": True}

    current_user_id = _get_current_user_id(context)
    if not current_user_id:
        return {
            "success": False,
            "msg": "Only authenticated users can request personalized recommendations.",
        }

    requested_user_id = data_dict.get("user_id")
    if not requested_user_id or requested_user_id == current_user_id:
        return {"success": True}

    if tk.config[config.ALLOW_USER_ID_OVERRIDE]:
        return {"success": True}

    return {
        "success": False,
        "msg": "Not authorized to request recommendations for another user.",
    }


@tk.auth_sysadmins_check
def recommendation_rebuild(
    context: types.Context,
    data_dict: dict[str, Any],
):
    if authz.is_sysadmin(context.get("user")):
        return {"success": True}

    return {
        "success": False,
        "msg": "Only sysadmins can rebuild recommendation models.",
    }
