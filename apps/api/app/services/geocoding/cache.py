import asyncio
from dataclasses import dataclass
from time import monotonic
from typing import Generic, Protocol, TypeVar

KeyType = TypeVar("KeyType")
ValueType = TypeVar("ValueType")


class Cache(Protocol[KeyType, ValueType]):
    async def get(self, key: KeyType) -> ValueType | None: ...

    async def set(self, key: KeyType, value: ValueType, ttl_seconds: int) -> None: ...


@dataclass(frozen=True)
class CacheEntry(Generic[ValueType]):
    value: ValueType
    expires_at: float


class InMemoryTTLCache(Generic[KeyType, ValueType]):
    def __init__(self) -> None:
        self._entries: dict[KeyType, CacheEntry[ValueType]] = {}
        self._lock = asyncio.Lock()

    async def get(self, key: KeyType) -> ValueType | None:
        async with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return None
            if entry.expires_at <= monotonic():
                del self._entries[key]
                return None
            return entry.value

    async def set(self, key: KeyType, value: ValueType, ttl_seconds: int) -> None:
        async with self._lock:
            self._entries[key] = CacheEntry(
                value=value,
                expires_at=monotonic() + ttl_seconds,
            )