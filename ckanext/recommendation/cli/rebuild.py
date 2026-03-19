from __future__ import annotations

import json

import click

import ckan.plugins.toolkit as tk

from ckanext.recommendation.services.recommendation_service import (
    get_recommendation_service,
)

__all__ = ["rebuild"]


@click.command("rebuild")
@click.option(
    "--type",
    "object_types",
    multiple=True,
    help="Restrict rebuild to one or more object types.",
)
@click.option(
    "--source",
    "source_name",
    default=None,
    help="Override the configured source for this rebuild.",
)
def rebuild(object_types: tuple[str, ...], source_name: str | None):
    service = get_recommendation_service()

    try:
        result = service.rebuild_index(
            object_types=list(object_types) or None,
            source_name=source_name,
        )
    except tk.ValidationError as err:
        raise click.ClickException(json.dumps(err.error_dict, sort_keys=True)) from err
    except RuntimeError as err:
        raise click.ClickException(str(err)) from err

    click.echo(json.dumps(result, indent=2, sort_keys=True))
