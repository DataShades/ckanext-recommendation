from __future__ import annotations

from typing import Any

import pytest


@pytest.fixture
def clean_db(reset_db: Any, migrate_db_for: Any):
    from ckanext.recommendation.services.cache_service import get_cache_service

    get_cache_service().clear(prefix="recommendation:model:")
    reset_db()
    migrate_db_for("likes")
    get_cache_service().clear(prefix="recommendation:model:")
