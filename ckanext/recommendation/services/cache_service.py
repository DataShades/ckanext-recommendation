from __future__ import annotations

from dataclasses import dataclass
from threading import RLock
from time import time
from typing import Any

import ckan.plugins.toolkit as tk

from ckanext.recommendation import config


@dataclass(slots=True)
class CacheEntry:
    value: Any
    created_at: float


class MemoryCacheService:
    def __init__(self):
        self._store: dict[str, CacheEntry] = {}
        self._lock = RLock()

    def get(self, key: str) -> Any:
        if not tk.config[config.CACHE_ENABLED]:
            return None

        with self._lock:
            self._purge_expired()
            entry = self._store.get(key)
            if entry is None:
                return None
            return entry.value

    def set(self, key: str, value: Any) -> None:
        if not tk.config[config.CACHE_ENABLED]:
            return

        with self._lock:
            self._store[key] = CacheEntry(value=value, created_at=time())

    def delete(self, key: str) -> bool:
        with self._lock:
            return self._store.pop(key, None) is not None

    def clear(self, prefix: str | None = None) -> int:
        with self._lock:
            if prefix is None:
                count = len(self._store)
                self._store.clear()
                return count

            matching = [key for key in self._store if key.startswith(prefix)]
            for key in matching:
                del self._store[key]
            return len(matching)

    def status(self) -> dict[str, Any]:
        with self._lock:
            self._purge_expired()
            return {
                "enabled": tk.config[config.CACHE_ENABLED],
                "backend": str(tk.config[config.CACHE_BACKEND]).strip(),
                "ttl": tk.config[config.CACHE_TTL],
                "entries": len(self._store),
                "keys": sorted(self._store),
            }

    def _purge_expired(self) -> None:
        ttl = tk.config[config.CACHE_TTL]
        if ttl <= 0:
            self._store.clear()
            return

        deadline = time() - ttl
        expired = [key for key, entry in self._store.items() if entry.created_at < deadline]
        for key in expired:
            del self._store[key]


_CACHE_SERVICE = MemoryCacheService()


def get_cache_service() -> MemoryCacheService:
    return _CACHE_SERVICE
