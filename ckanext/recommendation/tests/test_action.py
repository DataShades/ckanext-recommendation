from __future__ import annotations

import pytest

import ckan.plugins.toolkit as tk
from ckan import logic, model
from ckan.tests import factories, helpers

from ckanext.likes.model import Like


def _add_like(object_id: str, object_type: str, user_id: str):
    model.Session.add(Like(object_id=object_id, object_type=object_type, user_id=user_id))


def _user_context(user_dict: dict[str, str]) -> dict[str, object]:
    return {
        "user": user_dict["name"],
        "auth_user_obj": model.User.get(user_dict["id"]),
    }


@pytest.mark.ckan_config("ckan.plugins", "likes recommendation")
@pytest.mark.usefixtures("with_plugins", "clean_db")
def test_recommendation_item_suggestions_returns_ranked_items():
    alice = factories.User()
    bob = factories.User()
    carol = factories.User()
    pkg_1 = factories.Dataset()
    pkg_2 = factories.Dataset()
    pkg_3 = factories.Dataset()

    _add_like(pkg_1["id"], "package", alice["id"])
    _add_like(pkg_2["id"], "package", alice["id"])
    _add_like(pkg_1["id"], "package", bob["id"])
    _add_like(pkg_2["id"], "package", bob["id"])
    _add_like(pkg_3["id"], "package", bob["id"])
    _add_like(pkg_1["id"], "package", carol["id"])
    _add_like(pkg_3["id"], "package", carol["id"])
    model.Session.commit()

    result = helpers.call_action(
        "recommendation_item_suggestions",
        id=pkg_2["id"],
        type="package",
        include_scores=True,
    )

    assert result["source"] == "likes"
    assert result["algorithm"] == "item_cf"
    assert result["subject"] == {"id": pkg_2["id"], "type": "package"}
    assert [item["id"] for item in result["results"]] == [pkg_1["id"], pkg_3["id"]]
    assert result["results"][0]["score"] > result["results"][1]["score"]


@pytest.mark.ckan_config("ckan.plugins", "likes recommendation")
@pytest.mark.ckan_config("ckanext.recommendation.object_types", "package resource")
@pytest.mark.usefixtures("with_plugins", "clean_db")
def test_recommendation_user_suggestions_excludes_liked_items_and_filters_types():
    alice = factories.User()
    bob = factories.User()
    carol = factories.User()

    pkg_1 = factories.Dataset()
    pkg_2 = factories.Dataset()
    pkg_3 = factories.Dataset()

    res_1 = factories.Resource(package_id=pkg_1["id"])
    res_2 = factories.Resource(package_id=pkg_2["id"])
    res_3 = factories.Resource(package_id=pkg_3["id"])

    _add_like(pkg_1["id"], "package", alice["id"])
    _add_like(pkg_2["id"], "package", alice["id"])
    _add_like(pkg_1["id"], "package", bob["id"])
    _add_like(pkg_2["id"], "package", bob["id"])
    _add_like(pkg_3["id"], "package", bob["id"])
    _add_like(pkg_1["id"], "package", carol["id"])
    _add_like(pkg_3["id"], "package", carol["id"])

    _add_like(res_1["id"], "resource", alice["id"])
    _add_like(res_2["id"], "resource", alice["id"])
    _add_like(res_1["id"], "resource", bob["id"])
    _add_like(res_2["id"], "resource", bob["id"])
    _add_like(res_3["id"], "resource", bob["id"])
    _add_like(res_1["id"], "resource", carol["id"])
    _add_like(res_3["id"], "resource", carol["id"])
    model.Session.commit()

    package_result = helpers.call_action(
        "recommendation_user_suggestions",
        context=_user_context(alice),
        user_id=alice["id"],
        types=["package"],
        include_scores=True,
    )
    resource_result = helpers.call_action(
        "recommendation_user_suggestions",
        context=_user_context(alice),
        user_id=alice["id"],
        types=["resource"],
    )

    assert [item["id"] for item in package_result["results"]] == [pkg_3["id"]]
    assert [item["id"] for item in resource_result["results"]] == [res_3["id"]]
    assert "score" in package_result["results"][0]
    assert "score" not in resource_result["results"][0]


@pytest.mark.ckan_config("ckan.plugins", "likes recommendation")
@pytest.mark.usefixtures("with_plugins", "clean_db")
def test_recommendation_item_suggestions_filters_private_and_deleted_candidates():
    alice = factories.User()
    bob = factories.User()
    carol = factories.User()
    org = factories.Organization()

    subject = factories.Dataset()
    public_candidate = factories.Dataset()
    private_candidate = factories.Dataset(owner_org=org["id"], private=True)
    deleted_candidate = factories.Dataset(state="deleted")

    _add_like(subject["id"], "package", alice["id"])
    _add_like(public_candidate["id"], "package", alice["id"])

    _add_like(subject["id"], "package", bob["id"])
    _add_like(public_candidate["id"], "package", bob["id"])
    _add_like(private_candidate["id"], "package", bob["id"])
    _add_like(deleted_candidate["id"], "package", bob["id"])

    _add_like(subject["id"], "package", carol["id"])
    _add_like(private_candidate["id"], "package", carol["id"])
    _add_like(deleted_candidate["id"], "package", carol["id"])
    model.Session.commit()

    result = helpers.call_action(
        "recommendation_item_suggestions",
        id=subject["id"],
        type="package",
    )

    assert [item["id"] for item in result["results"]] == [public_candidate["id"]]


@pytest.mark.ckan_config("ckan.plugins", "likes recommendation")
@pytest.mark.usefixtures("with_plugins", "clean_db")
def test_recommendation_item_suggestions_rejects_unknown_item_id():
    with pytest.raises(tk.ObjectNotFound):
        helpers.call_action(
            "recommendation_item_suggestions",
            id="missing-dataset-id",
            type="package",
        )


@pytest.mark.ckan_config("ckan.plugins", "likes recommendation")
@pytest.mark.usefixtures("with_plugins", "clean_db")
def test_recommendation_item_suggestions_checks_subject_visibility():
    org = factories.Organization()
    private_dataset = factories.Dataset(owner_org=org["id"], private=True)

    with pytest.raises(tk.NotAuthorized):
        helpers.call_action(
            "recommendation_item_suggestions",
            id=private_dataset["id"],
            type="package",
        )


@pytest.mark.ckan_config("ckan.plugins", "likes recommendation")
@pytest.mark.usefixtures("with_plugins", "clean_db")
def test_recommendation_user_suggestions_filter_inaccessible_items():
    alice = factories.User()
    bob = factories.User()
    carol = factories.User()
    org = factories.Organization()

    seed_1 = factories.Dataset()
    seed_2 = factories.Dataset()
    public_candidate = factories.Dataset()
    private_candidate = factories.Dataset(owner_org=org["id"], private=True)

    _add_like(seed_1["id"], "package", alice["id"])
    _add_like(seed_2["id"], "package", alice["id"])

    _add_like(seed_1["id"], "package", bob["id"])
    _add_like(seed_2["id"], "package", bob["id"])
    _add_like(public_candidate["id"], "package", bob["id"])
    _add_like(private_candidate["id"], "package", bob["id"])

    _add_like(seed_1["id"], "package", carol["id"])
    _add_like(public_candidate["id"], "package", carol["id"])
    _add_like(private_candidate["id"], "package", carol["id"])
    model.Session.commit()

    result = helpers.call_action(
        "recommendation_user_suggestions",
        context=_user_context(alice),
        user_id=alice["id"],
        types=["package"],
    )

    assert [item["id"] for item in result["results"]] == [public_candidate["id"]]


@pytest.mark.ckan_config("ckan.plugins", "likes recommendation")
@pytest.mark.usefixtures("with_plugins", "clean_db")
def test_recommendation_item_suggestions_validates_type():
    pkg_1 = factories.Dataset()

    with pytest.raises(tk.ValidationError) as exc_info:
        helpers.call_action(
            "recommendation_item_suggestions",
            id=pkg_1["id"],
            type="resource",
        )

    assert "Unsupported object types" in str(exc_info.value)


@pytest.mark.ckan_config("ckan.plugins", "likes recommendation")
@pytest.mark.usefixtures("with_plugins", "clean_db")
def test_recommendation_user_suggestions_auth_rejects_other_user():
    alice = factories.User()
    bob = factories.User()

    with pytest.raises(logic.NotAuthorized) as exc_info:
        helpers.call_auth(
            "recommendation_user_suggestions",
            _user_context(alice),
            user_id=bob["id"],
        )

    assert "Not authorized to request recommendations for another user." in str(exc_info.value)


@pytest.mark.ckan_config("ckan.plugins", "likes recommendation")
@pytest.mark.usefixtures("with_plugins", "clean_db")
def test_recommendation_user_suggestions_auth_allows_sysadmin_override():
    sysadmin = factories.Sysadmin()
    target_user = factories.User()

    result = helpers.call_auth(
        "recommendation_user_suggestions",
        _user_context(sysadmin),
        user_id=target_user["id"],
    )

    assert result is True


@pytest.mark.ckan_config("ckan.plugins", "likes recommendation")
@pytest.mark.usefixtures("with_plugins", "clean_db")
def test_recommendation_rebuild_returns_model_stats():
    sysadmin = factories.Sysadmin()
    alice = factories.User()
    bob = factories.User()
    pkg_1 = factories.Dataset()
    pkg_2 = factories.Dataset()

    _add_like(pkg_1["id"], "package", alice["id"])
    _add_like(pkg_2["id"], "package", alice["id"])
    _add_like(pkg_1["id"], "package", bob["id"])
    _add_like(pkg_2["id"], "package", bob["id"])
    model.Session.commit()

    result = helpers.call_action(
        "recommendation_rebuild",
        context=_user_context(sysadmin),
        types=["package"],
    )

    assert result["source"] == "likes"
    assert result["algorithm"] == "item_cf"
    assert result["subject"] == {"types": ["package"]}
    assert result["cache_key"].startswith("recommendation:model:")
    assert result["source_status"]["name"] == "likes"
    assert result["stats"] == {
        "interaction_count": 4,
        "user_count": 2,
        "item_count": 2,
        "similarity_edges": 1,
    }

    status = helpers.call_action("recommendation_status_show")
    package_model = next(
        model_status for model_status in status["models"] if model_status["object_types"] == ["package"]
    )
    assert package_model["cached"] is True
    assert package_model["stats"] == result["stats"]


@pytest.mark.ckan_config("ckan.plugins", "likes recommendation")
@pytest.mark.usefixtures("with_plugins", "clean_db")
def test_recommendation_status_show_reports_source_status():
    result = helpers.call_action("recommendation_status_show")

    assert result["source"] == "likes"
    assert result["configured_sources"] == ["likes"]
    assert result["type_show_actions"]["package"] == "package_show"
    assert result["source_status"]["name"] == "likes"
    assert result["source_status"]["runtime_supported"] is True
    assert result["source_status"]["plugin_loaded"] is True
    assert result["source_status"]["table_available"] is True
    assert [source["name"] for source in result["sources"]] == ["likes"]
    assert result["models"] == [
        {
            "object_types": ["package"],
            "cache_key": result["models"][0]["cache_key"],
            "cached": False,
            "stats": None,
        }
    ]


@pytest.mark.ckan_config("ckan.plugins", "likes recommendation")
@pytest.mark.ckan_config("ckanext.recommendation.source", "composite")
@pytest.mark.ckan_config("ckanext.recommendation.sources", "likes table")
@pytest.mark.usefixtures("with_plugins", "clean_db")
def test_recommendation_status_show_supports_composite_sources():
    result = helpers.call_action("recommendation_status_show")

    assert result["source"] == "composite"
    assert result["configured_sources"] == ["likes", "table"]
    assert result["source_status"]["name"] == "composite"
    assert result["source_status"]["available"] is False
    assert result["source_status"]["runtime_supported"] is False
    assert [source["name"] for source in result["sources"]] == ["likes", "table"]
    assert [source["name"] for source in result["source_status"]["sources"]] == [
        "likes",
        "table",
    ]
    assert result["sources"][1]["implemented"] is False
    assert result["sources"][1]["runtime_supported"] is False
