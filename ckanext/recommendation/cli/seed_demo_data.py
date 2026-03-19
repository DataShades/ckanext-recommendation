from __future__ import annotations

import json
from contextlib import nullcontext
from typing import Any

import click
import sqlalchemy as sa

import ckan.plugins.toolkit as tk
from ckan import model, types

from ckanext.likes.model import Like

from ckanext.recommendation.services.cache_service import get_cache_service

__all__ = [
    "DEMO_DATASETS",
    "DEMO_LIKES_MATRIX",
    "DEMO_USERS",
    "seed_demo_data",
    "select_demo_blueprint",
]

DEMO_PASSWORD = "demo-password"  # noqa S105
DEMO_ORGANIZATION = {
    "name": "demo-recommendation-org",
    "title": "Recommendation Demo Data",
    "description": "Organization that owns recommendation demo datasets.",
}

DEMO_USERS = [
    {
        "name": f"demo_user_{index:02d}",
        "fullname": f"Demo User {index:02d}",
        "email": f"demo_user_{index:02d}@example.com",
        "password": DEMO_PASSWORD,
    }
    for index in range(1, 13)
]

DEMO_DATASETS = [
    {
        "key": "dataset_01",
        "name": "open-budget-2024",
        "title": "Open Budget 2024",
        "notes": "Demo cluster A: economy and public budget planning.",
    },
    {
        "key": "dataset_02",
        "name": "public-procurement-contracts",
        "title": "Public Procurement Contracts",
        "notes": "Demo cluster A: procurement and spending activity.",
    },
    {
        "key": "dataset_03",
        "name": "business-registry-snapshot",
        "title": "Business Registry Snapshot",
        "notes": "Demo cluster A: business and company records.",
    },
    {
        "key": "dataset_04",
        "name": "population-by-region",
        "title": "Population by Region",
        "notes": "Popular cross-cluster dataset liked from multiple interest groups.",
    },
    {
        "key": "dataset_05",
        "name": "school-performance-indicators",
        "title": "School Performance Indicators",
        "notes": "Demo cluster B: education analytics.",
    },
    {
        "key": "dataset_06",
        "name": "hospital-capacity-statistics",
        "title": "Hospital Capacity Statistics",
        "notes": "Demo cluster B: healthcare capacity and planning.",
    },
    {
        "key": "dataset_07",
        "name": "road-traffic-counts",
        "title": "Road Traffic Counts",
        "notes": "Demo cluster C: transport volume and traffic measurements.",
    },
    {
        "key": "dataset_08",
        "name": "air-quality-measurements",
        "title": "Air Quality Measurements",
        "notes": "Demo cluster C: environmental monitoring and air pollution.",
    },
    {
        "key": "dataset_09",
        "name": "water-quality-samples",
        "title": "Water Quality Samples",
        "notes": "Demo cluster C: environmental monitoring and water sampling.",
    },
    {
        "key": "dataset_10",
        "name": "tourism-visits-by-region",
        "title": "Tourism Visits by Region",
        "notes": "Sparse demo dataset used for cold-start and isolated-item checks.",
    },
]

# Demo matrix overview:
# - Cluster A (economy/budget): datasets 01, 02, 03, plus popular dataset 04
# - Cluster B (education/health): datasets 05, 06, plus popular dataset 04
# - Cluster C (transport/environment): datasets 07, 08, 09, plus popular dataset 04
# - Bridge users: demo_user_07 links A<->B, demo_user_12 links B<->C
# - Popular dataset: dataset_04
# - Sparse dataset: dataset_10
# - Low-profile users: demo_user_04, demo_user_08, demo_user_11
DEMO_LIKES_MATRIX = {
    "demo_user_01": ["dataset_01", "dataset_02", "dataset_03", "dataset_04"],
    "demo_user_02": ["dataset_01", "dataset_02", "dataset_03", "dataset_04"],
    "demo_user_03": ["dataset_01", "dataset_02", "dataset_04"],
    "demo_user_04": ["dataset_01"],
    "demo_user_05": ["dataset_05", "dataset_06", "dataset_04"],
    "demo_user_06": ["dataset_05", "dataset_06", "dataset_04"],
    "demo_user_07": ["dataset_05", "dataset_06", "dataset_02", "dataset_04"],
    "demo_user_08": ["dataset_05"],
    "demo_user_09": ["dataset_07", "dataset_08", "dataset_09", "dataset_04"],
    "demo_user_10": ["dataset_07", "dataset_08", "dataset_09", "dataset_04"],
    "demo_user_11": ["dataset_10"],
    "demo_user_12": ["dataset_07", "dataset_08", "dataset_09", "dataset_06", "dataset_04"],
}


@click.command("seed-demo-data")
@click.option(
    "--reset",
    is_flag=True,
    help="Delete existing demo likes before applying the fixed demo matrix again.",
)
@click.pass_context
def seed_demo_data(
    ctx: click.Context,
    reset: bool,
):
    try:
        result = _seed_demo_data(
            ctx,
            reset=reset,
        )
    except tk.ValidationError as err:
        raise click.ClickException(json.dumps(err.error_dict, sort_keys=True)) from err
    except RuntimeError as err:
        raise click.ClickException(str(err)) from err

    click.echo(json.dumps(result, indent=2, sort_keys=True))


def select_demo_blueprint() -> tuple[list[dict[str, str]], list[dict[str, str]], dict[str, list[str]]]:
    selected_users = list(DEMO_USERS)
    selected_datasets = list(DEMO_DATASETS)
    selected_usernames = {user["name"] for user in selected_users}
    selected_dataset_keys = {dataset["key"] for dataset in selected_datasets}

    selected_matrix = {
        username: [dataset_key for dataset_key in DEMO_LIKES_MATRIX[username] if dataset_key in selected_dataset_keys]
        for username in selected_usernames
    }

    selected_users.sort(key=lambda user: user["name"])
    selected_datasets.sort(key=lambda dataset: dataset["key"])
    return selected_users, selected_datasets, selected_matrix


def _seed_demo_data(
    ctx: click.Context,
    *,
    reset: bool,
) -> dict[str, Any]:
    selected_users, selected_datasets, selected_matrix = select_demo_blueprint()
    context = _site_user_context()
    flask_app = ctx.meta.get("flask_app")
    request_context = flask_app.test_request_context() if flask_app is not None else nullcontext()

    with request_context:
        organization = _ensure_demo_organization(context)
        users, created_users = _ensure_demo_users(context, selected_users)
        datasets, created_datasets = _ensure_demo_datasets(
            context,
            organization_id=organization["id"],
            datasets=selected_datasets,
        )

    if reset:
        deleted_likes = _delete_demo_likes(
            user_ids=_existing_demo_user_ids(),
            dataset_ids=_existing_demo_dataset_ids(),
        )
        model.Session.commit()
    else:
        deleted_likes = 0

    created_likes = _ensure_demo_likes(
        matrix=selected_matrix,
        users=users,
        datasets=datasets,
    )
    model.Session.commit()
    get_cache_service().clear(prefix="recommendation:model:")

    examples = _example_actions(users=users, datasets=datasets)
    return {
        "created_users": created_users,
        "created_datasets": created_datasets,
        "created_likes": created_likes,
        "deleted_likes": deleted_likes,
        "organization": {
            "id": organization["id"],
            "name": organization["name"],
        },
        "users": [
            {
                "name": user["name"],
                "id": user["id"],
            }
            for user in users.values()
        ],
        "datasets": [
            {
                "key": dataset["key"],
                "name": dataset["name"],
                "title": dataset["title"],
                "id": dataset["id"],
            }
            for dataset in datasets.values()
        ],
        "examples": examples,
    }


def _site_user_context() -> types.Context:
    site_user = tk.get_action("get_site_user")({"ignore_auth": True}, {})
    return {"user": site_user["name"], "ignore_auth": True}


def _ensure_demo_organization(context: types.Context) -> dict[str, Any]:
    existing = model.Group.get(DEMO_ORGANIZATION["name"])
    if existing is not None:
        if existing.state != "active":
            raise RuntimeError(f"Demo organization exists but is not active: {DEMO_ORGANIZATION['name']}")
        return tk.get_action("organization_show")(context, {"id": existing.id})

    return tk.get_action("organization_create")(context, dict(DEMO_ORGANIZATION))


def _ensure_demo_users(
    context: types.Context,
    demo_users: list[dict[str, str]],
) -> tuple[dict[str, dict[str, Any]], int]:
    users: dict[str, dict[str, Any]] = {}
    created = 0

    for user_data in demo_users:
        existing = model.User.get(user_data["name"])
        if existing is not None:
            if existing.state != "active":
                raise RuntimeError(f"Demo user exists but is not active: {user_data['name']}")
            users[user_data["name"]] = {
                "id": existing.id,
                "name": existing.name,
            }
            continue

        created_user = tk.get_action("user_create")(context, dict(user_data))
        created += 1
        users[user_data["name"]] = {
            "id": created_user["id"],
            "name": created_user["name"],
        }

    return users, created


def _ensure_demo_datasets(
    context: types.Context,
    *,
    organization_id: str,
    datasets: list[dict[str, str]],
) -> tuple[dict[str, dict[str, Any]], int]:
    created = 0
    resolved: dict[str, dict[str, Any]] = {}

    for dataset_data in datasets:
        existing = model.Package.get(dataset_data["name"])
        if existing is not None:
            if existing.state != "active":
                raise RuntimeError(f"Demo dataset exists but is not active: {dataset_data['name']}")
            resolved[dataset_data["key"]] = {
                "id": existing.id,
                "key": dataset_data["key"],
                "name": existing.name,
                "title": existing.title,
            }
            continue

        created_dataset = tk.get_action("package_create")(
            context,
            {
                "name": dataset_data["name"],
                "title": dataset_data["title"],
                "notes": dataset_data["notes"],
                "owner_org": organization_id,
            },
        )
        created += 1
        resolved[dataset_data["key"]] = {
            "id": created_dataset["id"],
            "key": dataset_data["key"],
            "name": created_dataset["name"],
            "title": created_dataset["title"],
        }

    return resolved, created


def _delete_demo_likes(user_ids: list[str], dataset_ids: list[str]) -> int:
    if not user_ids or not dataset_ids:
        return 0

    stmt = sa.delete(Like).where(
        Like.user_id.in_(tuple(user_ids)),
        Like.object_type == "package",
        Like.object_id.in_(tuple(dataset_ids)),
    )
    result = model.Session.execute(stmt)
    return int(result.rowcount or 0)


def _existing_demo_user_ids() -> list[str]:
    return [user.id for user_data in DEMO_USERS if (user := model.User.get(user_data["name"])) is not None]


def _existing_demo_dataset_ids() -> list[str]:
    return [
        dataset.id for dataset_data in DEMO_DATASETS if (dataset := model.Package.get(dataset_data["name"])) is not None
    ]


def _ensure_demo_likes(
    *,
    matrix: dict[str, list[str]],
    users: dict[str, dict[str, Any]],
    datasets: dict[str, dict[str, Any]],
) -> int:
    created = 0

    for username, dataset_keys in matrix.items():
        user_id = users[username]["id"]
        for dataset_key in dataset_keys:
            dataset_id = datasets[dataset_key]["id"]
            if Like.exists(dataset_id, "package", user_id):
                continue
            model.Session.add(
                Like(
                    object_id=dataset_id,
                    object_type="package",
                    user_id=user_id,
                )
            )
            created += 1

    return created


def _example_actions(
    *,
    users: dict[str, dict[str, Any]],
    datasets: dict[str, dict[str, Any]],
) -> list[str]:
    examples: list[str] = []

    budget_dataset = datasets.get("dataset_01")
    if budget_dataset is not None:
        examples.append(f"ckan action recommendation_item_suggestions id={budget_dataset['id']} type=package")

    primary_user = users.get("demo_user_01")
    if primary_user is not None:
        examples.append(f"ckan action recommendation_user_suggestions user_id={primary_user['id']} types=package")

    sparse_user = users.get("demo_user_11")
    if sparse_user is not None:
        examples.append(f"ckan action recommendation_user_suggestions user_id={sparse_user['id']} types=package")

    sparse_dataset = datasets.get("dataset_10")
    if sparse_dataset is not None:
        examples.append(f"ckan action recommendation_item_suggestions id={sparse_dataset['id']} type=package")

    return examples[:3]
