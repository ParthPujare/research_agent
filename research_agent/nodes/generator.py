from datetime import datetime, timezone

from research_agent.database import insert_report
from research_agent.llm import get_llm
from research_agent.models import MergedFact


GENERATOR_SYSTEM = """You are a research report writer. Given a set of merged facts from multiple sources, synthesize them into a well-structured, comprehensive research report.

The report should:
1. Start with an executive summary
2. Organize findings by topic/section
3. Cite sources where applicable (by source name)
4. End with a conclusion and any caveats

Use clear, professional language. Write in markdown format.
"""


async def generate_report(query: str, merged_facts: list[MergedFact]) -> str | None:
    if not merged_facts:
        return None

    llm = get_llm()

    facts_text = "\n\n".join(
        f"- {mf.fact} [confidence={mf.confidence}, sources: {', '.join(mf.sources)}]"
        for mf in merged_facts
    )

    prompt = f"""Research query: {query}

The following facts were gathered from research:

{facts_text}

Write a comprehensive research report based on these facts."""

    report = await llm.generate(prompt=prompt, system=GENERATOR_SYSTEM)

    insert_report(query, report)

    return report
