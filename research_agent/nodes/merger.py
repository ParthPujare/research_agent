from pydantic import BaseModel

from research_agent.database import get_facts_by_topic
from research_agent.llm import get_llm
from research_agent.models import Fact, MergedFact


class _MergedResult(BaseModel):
    facts: list[MergedFact]


MERGER_SYSTEM = """You are a research fact merger. Given a list of extracted facts on the same topic, merge similar or duplicate facts into unified statements.

For each merged fact:
- fact: the consolidated factual statement
- sources: list of source URLs or source IDs (just use the provided identifiers)
- confidence: an aggregate confidence score 0.0 to 1.0

Combine facts that say the same thing. Remove contradictions by keeping the higher-confidence version. Eliminate vague or redundant statements. Keep only useful, specific facts.

Respond with a JSON object:
{
  "facts": [
    {"fact": "...", "sources": ["source1", "source2"], "confidence": 0.9},
    ...
  ]
}
"""


async def merge_facts(facts: list[Fact]) -> list[MergedFact]:
    if not facts:
        return []

    llm = get_llm()
    facts_text = "\n\n".join(
        f"Fact (id={f.source_id}): {f.statement} [confidence={f.confidence}]"
        for f in facts
    )

    prompt = f"Merge the following extracted facts into consolidated statements:\n\n{facts_text}"

    try:
        result = await llm.generate_structured(
            prompt=prompt,
            system=MERGER_SYSTEM,
            model=_MergedResult,
        )
    except Exception:
        return [MergedFact(fact=f.statement, sources=[str(f.source_id)], confidence=f.confidence) for f in facts]

    return result.facts


async def merge_by_topic(topic: str) -> list[MergedFact]:
    raw_facts = get_facts_by_topic(topic)
    if not raw_facts:
        return []
    facts = [Fact(**r) for r in raw_facts]
    return await merge_facts(facts)
