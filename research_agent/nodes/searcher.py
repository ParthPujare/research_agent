import asyncio
import json
import logging

from ddgs import DDGS

from research_agent.config import settings
from research_agent.database import get_cached_search, set_cached_search

logger = logging.getLogger(__name__)


async def search(query: str) -> list[dict]:
    cached = get_cached_search(query)
    if cached is not None:
        return json.loads(cached)

    loop = asyncio.get_running_loop()

    def _search() -> list[dict]:
        try:
            with DDGS() as ddgs:
                results = list(
                    ddgs.text(query, max_results=settings.search_max_results_per_subtopic)
                )
            return [
                {"url": r["href"], "title": r["title"], "snippet": r["body"]}
                for r in results
            ]
        except Exception as exc:
            logger.warning("Search failed for %r: %s", query, exc)
            return []

    results = await loop.run_in_executor(None, _search)
    set_cached_search(query, json.dumps(results))
    return results


async def search_all(sub_queries: list[str]) -> dict[str, list[dict]]:
    results = {}
    for q in sub_queries:
        results[q] = await search(q)
        await asyncio.sleep(settings.duckduckgo_delay)
    return results
