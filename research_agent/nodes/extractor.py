import asyncio

import trafilatura
from pydantic import BaseModel

from research_agent.database import insert_fact, insert_source
from research_agent.llm import get_llm
from research_agent.models import Fact


class _ExtractedFact(BaseModel):
    statement: str
    confidence: float
    topic: str


class _FactExtraction(BaseModel):
    facts: list[_ExtractedFact]


FACT_SYSTEM = """You are a research fact extractor. Given an article, extract key factual statements that are relevant and useful for answering research questions.

For each fact:
- statement: a concise, standalone factual statement
- confidence: a score 0.0 to 1.0 indicating how reliable/supported the fact is
- topic: the general topic this fact belongs to

Respond with a JSON object:
{
  "facts": [
    {"statement": "...", "confidence": 0.9, "topic": "..."},
    ...
  ]
}
"""


async def extract_page(page: dict) -> dict | None:
    html = page["html"]
    extracted = trafilatura.extract(html, output_format="txt", include_links=True)
    if not extracted:
        return None

    title = page["title"] or extracted.split("\n")[0][:100]

    source_id = insert_source(
        url=page["url"],
        title=title,
        source_name=page["source_name"],
        date=page["date"],
        content=extracted,
    )

    if source_id == -1:
        return None

    return {
        "url": page["url"],
        "title": title,
        "source_name": page["source_name"],
        "date": page["date"],
        "content": extracted,
        "source_id": source_id,
    }


async def extract_facts(content: dict, topic: str | None = None) -> list[Fact]:
    llm = get_llm()
    text = content["content"]
    prompt = f"Extract facts from the following article content:\n\n{text[:8000]}"
    if topic:
        prompt += f"\n\nFocus on facts related to: {topic}"

    try:
        result = await llm.generate_structured(
            prompt=prompt,
            system=FACT_SYSTEM,
            model=_FactExtraction,
        )
    except Exception:
        return []

    facts = []
    for ef in result.facts:
        source_id = content["source_id"]
        fact = Fact(
            statement=ef.statement,
            confidence=ef.confidence,
            source_id=source_id,
            topic=ef.topic,
        )
        insert_fact(fact.statement, fact.confidence, fact.source_id, fact.topic)
        facts.append(fact)
    return facts


async def extract_all(pages: list[dict], topic: str | None = None) -> list[Fact]:
    results = await asyncio.gather(
        *(extract_facts(p, topic) for p in pages if "source_id" in p),
        return_exceptions=True,
    )
    all_facts = []
    for r in results:
        if isinstance(r, list):
            all_facts.extend(r)
    return all_facts
