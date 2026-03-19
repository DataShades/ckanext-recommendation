from __future__ import annotations

import pytest

from ckan import model
from ckan.cli.cli import ckan

from ckanext.likes.model import Like

from ckanext.recommendation.cli.seed_demo_data import (
    DEMO_DATASETS,
    DEMO_USERS,
    select_demo_blueprint,
)


def test_demo_blueprint_has_expected_shape():
    users, datasets, matrix = select_demo_blueprint()

    assert len(DEMO_USERS) == 12
    assert len(DEMO_DATASETS) == 10
    assert len(users) == 12
    assert len(datasets) == 10
    assert set(matrix) == {user["name"] for user in users}
    assert sum(len(dataset_keys) for dataset_keys in matrix.values()) == 37
    assert matrix["demo_user_07"] == ["dataset_05", "dataset_06", "dataset_02", "dataset_04"]
    assert matrix["demo_user_11"] == ["dataset_10"]


@pytest.mark.ckan_config("ckan.plugins", "likes recommendation")
@pytest.mark.usefixtures("with_plugins", "with_extended_cli", "clean_db")
def test_seed_demo_data_cli_is_idempotent_and_supports_reset(cli):
    result = cli.invoke(ckan, ["recommendation", "seed-demo-data"])
    assert result.exit_code == 0, result.output
    assert '"created_users": 12' in result.output
    assert '"created_datasets": 10' in result.output
    assert '"created_likes": 37' in result.output

    user = model.User.get("demo_user_01")
    dataset = model.Package.get("open-budget-2024")
    assert user is not None
    assert dataset is not None
    assert Like.exists(dataset.id, "package", user.id)

    rerun = cli.invoke(ckan, ["recommendation", "seed-demo-data"])
    assert rerun.exit_code == 0, rerun.output
    assert '"created_users": 0' in rerun.output
    assert '"created_datasets": 0' in rerun.output
    assert '"created_likes": 0' in rerun.output

    reset_run = cli.invoke(ckan, ["recommendation", "seed-demo-data", "--reset"])
    assert reset_run.exit_code == 0, reset_run.output
    assert '"deleted_likes": 37' in reset_run.output
    assert '"created_likes": 37' in reset_run.output
