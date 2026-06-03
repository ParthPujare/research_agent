import asyncio

from duckduckgo_search import DDGS

from research_agent.config import settings


async def search(query: str) -> list[dict]:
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
        except Exception:
            return []

    return await loop.run_in_executor(None, _search)


async def search_all(sub_queries: list[str]) -> dict[str, list[dict]]:
    results = await asyncio.gather(*(search(q) for q in sub_queries))
    return dict(zip(sub_queries, results))
