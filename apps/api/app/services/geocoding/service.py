from uuid import UUID, uuid4

from app.services.geocoding.cache import Cache
from app.services.geocoding.geoplateforme import GeoplateformeClient
from app.services.geocoding.schemas import GeocodingCandidate, GeocodingResult


class GeocodingSelectionNotFoundError(Exception):
    pass


class GeocodingService:
    def __init__(
        self,
        client: GeoplateformeClient,
        query_cache: Cache[str, list[GeocodingCandidate]],
        selection_cache: Cache[UUID, GeocodingCandidate],
        cache_ttl_seconds: int,
    ) -> None:
        self._client = client
        self._query_cache = query_cache
        self._selection_cache = selection_cache
        self._cache_ttl_seconds = cache_ttl_seconds

    async def search(self, query: str) -> list[GeocodingResult]:
        cache_key = " ".join(query.casefold().split())
        candidates = await self._query_cache.get(cache_key)
        if candidates is None:
            candidates = await self._client.search(query)
            await self._query_cache.set(cache_key, candidates, self._cache_ttl_seconds)

        results: list[GeocodingResult] = []
        for candidate in candidates:
            selection_id = uuid4()
            await self._selection_cache.set(
                selection_id,
                candidate,
                self._cache_ttl_seconds,
            )
            results.append(
                GeocodingResult(
                    selection_id=selection_id,
                    **candidate.model_dump(exclude={"provider_id"}),
                )
            )
        return results

    async def get_selection(self, selection_id: UUID) -> GeocodingCandidate:
        candidate = await self._selection_cache.get(selection_id)
        if candidate is None:
            raise GeocodingSelectionNotFoundError
        return candidate