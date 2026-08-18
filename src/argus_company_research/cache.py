"""
Système de Cache LRU In-Memory & Circuit Breaker Asynchrone pour ARGUS
Garantit la haute disponibilité et la résilience face aux pannes ou rate-limits amont.
"""

import time
from typing import Dict, Any, Optional, Tuple
from collections import OrderedDict

class ArgusCache:
    """
    Cache LRU en mémoire vive avec expiration par TTL (Time To Live).
    """
    def __init__(self, max_entries: int = 1000, default_ttl: int = 3600):
        self.max_entries = max_entries
        self.default_ttl = default_ttl
        self._cache: OrderedDict[str, Tuple[float, Any]] = OrderedDict()
        self._hits: int = 0
        self._misses: int = 0

    def get(self, key: str) -> Optional[Any]:
        if key not in self._cache:
            self._misses += 1
            return None

        expiry, value = self._cache[key]
        now = time.time()
        if now > expiry:
            del self._cache[key]
            self._misses += 1
            return None

        self._cache.move_to_end(key)
        self._hits += 1
        return value

    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        expiry = time.time() + (ttl if ttl is not None else self.default_ttl)
        if key in self._cache:
            self._cache.move_to_end(key)
        self._cache[key] = (expiry, value)

        if len(self._cache) > self.max_entries:
            self._cache.popitem(last=False)

    def clear(self) -> int:
        count = len(self._cache)
        self._cache.clear()
        return count

    def stats(self) -> Dict[str, Any]:
        now = time.time()
        valid_items = sum(1 for exp, _ in self._cache.values() if exp >= now)
        total_reqs = self._hits + self._misses
        hit_ratio = round((self._hits / total_reqs * 100), 2) if total_reqs > 0 else 0.0
        return {
            "valid_items": valid_items,
            "total_slots": len(self._cache),
            "max_entries": self.max_entries,
            "default_ttl_seconds": self.default_ttl,
            "hits": self._hits,
            "misses": self._misses,
            "hit_ratio_percent": hit_ratio
        }


class CircuitBreaker:
    """
    Circuit Breaker à 3 états (CLOSED, OPEN, HALF_OPEN) pour protéger les APIs amont.
    """
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"

    def __init__(self, name: str, failure_threshold: int = 5, recovery_timeout: float = 30.0):
        self.name = name
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.state = self.CLOSED
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_time = 0.0

    def can_execute(self) -> bool:
        now = time.time()
        if self.state == self.CLOSED:
            return True
        if self.state == self.OPEN:
            if now - self.last_failure_time >= self.recovery_timeout:
                self.state = self.HALF_OPEN
                return True
            return False
        if self.state == self.HALF_OPEN:
            return True
        return True

    def record_success(self) -> None:
        self.failure_count = 0
        self.success_count += 1
        self.state = self.CLOSED

    def record_failure(self) -> None:
        self.failure_count += 1
        self.last_failure_time = time.time()
        if self.failure_count >= self.failure_threshold:
            self.state = self.OPEN

    def status(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "state": self.state,
            "failure_count": self.failure_count,
            "failure_threshold": self.failure_threshold,
            "recovery_timeout": self.recovery_timeout,
            "time_since_last_failure": round(time.time() - self.last_failure_time, 2) if self.last_failure_time > 0 else None
        }


ARGUS_CACHE = ArgusCache(max_entries=1000, default_ttl=3600)
SIRENE_BREAKER = CircuitBreaker("recherche-entreprises.api.gouv.fr", failure_threshold=5, recovery_timeout=30.0)
GLEIF_BREAKER = CircuitBreaker("api.gleif.org", failure_threshold=3, recovery_timeout=30.0)
