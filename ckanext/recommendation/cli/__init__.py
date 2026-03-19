from __future__ import annotations

import click

from .rebuild import rebuild
from .seed_demo_data import (
    seed_demo_data,
)

__all__ = ["recommendation"]


@click.group(short_help="Recommendation CLI.")
def recommendation():
    pass


recommendation.add_command(rebuild)
recommendation.add_command(seed_demo_data)
