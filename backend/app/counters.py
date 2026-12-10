"""Shared atomic counters for request limits and analysis call budgets."""

from __future__ import annotations

from collections.abc import Callable
from functools import lru_cache
from threading import Lock
from time import monotonic
from typing import Protocol

from redis import Redis


class CounterStore(Protocol):
    def increment(self, key: str, ttl_seconds: int) -> int: ...


class InMemoryCounterStore:
    """Development/test counter store; use Redis for multi-replica deployments."""

    def __init__(self) -> None:
        self._values: dict[str, tuple[int, float]] = {}
        self._lock = Lock()
        self._cleanup_at = 0.0

    def increment(self, key: str, ttl_seconds: int) -> int:
        now = monotonic()
        with self._lock:
            if now >= self._cleanup_at:
                self._values = {
                    item_key: value
                    for item_key, value in self._values.items()
                    if value[1] > now
                }
                self._cleanup_at = now + 60.0
            count, expires_at = self._values.get(key, (0, now + ttl_seconds))
            if expires_at <= now:
                count, expires_at = 0, now + ttl_seconds
            count += 1
            self._values[key] = (count, expires_at)
            return count


class RedisCounterStore:
    """Redis-backed counter with an atomic first-increment expiry."""

    _INCREMENT_SCRIPT = """
local count = redis.call('INCR', KEYS[1])
if count == 1 then
    redis.call('EXPIRE', KEYS[1], ARGV[1])
end
return count
"""

    def __init__(self, client: Redis) -> None:
        self._client = client

    @classmethod
    def from_url(cls, url: str) -> RedisCounterStore:
        return cls(
            Redis.from_url(
                url,
                decode_responses=True,
                socket_connect_timeout=1,
                socket_timeout=1,
                health_check_interval=30,
            )
        )

    def increment(self, key: str, ttl_seconds: int) -> int:
        return int(self._client.eval(self._INCREMENT_SCRIPT, 1, key, ttl_seconds))


def create_counter_store(
    redis_url: str | None,
    environment: str,
    redis_factory: Callable[[str], CounterStore] = RedisCounterStore.from_url,
) -> CounterStore:
    if redis_url:
        return redis_factory(redis_url)
    if environment.lower() == "development":
        return InMemoryCounterStore()
    raise RuntimeError("REDIS_URL is required outside development.")


@lru_cache(maxsize=4)
def get_counter_store(redis_url: str | None, environment: str) -> CounterStore:
    return create_counter_store(redis_url, environment)
