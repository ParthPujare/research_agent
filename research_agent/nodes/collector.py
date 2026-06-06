import asyncio
from urllib.parse import urlparse

import httpx

from research_agent.config import settings

_client = httpx.AsyncClient(
    timeout=15.0,
    headers={
        "User-Agent": (
            "Mozilla/5.0 (compatible; ResearchAgent/1.0; "
            "+https://github.com/research-agent)"
        )
    },
    follow_redirects=True,
)
_semaphore = asyncio.Semaphore(settings.max_concurrent_requests)


async def fetch_page(url: str) -> dict | None:
    async with _semaphore:
        try:
            resp = await _client.get(url)
            resp.raise_for_status()
            return {
                "url": str(resp.url),
                "title": "",
                "source_name": urlparse(str(resp.url)).netloc,
                "date": "",
                "html": resp.text,
            }
        except Exception:
            return None


async def collect(urls: list[str]) -> list[dict]:
    results = await asyncio.gather(*(fetch_page(u) for u in urls))
    return [r for r in results if r is not None]
