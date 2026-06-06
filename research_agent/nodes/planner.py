from pydantic import BaseModel

from research_agent.llm import get_llm


class _PlanResponse(BaseModel):
    sub_queries: list[str]


PLANNER_SYSTEM = """You are a research planning assistant. Given a user query, decompose it into 3-6 specific sub-topics to search the web for.

CRITICAL: Each sub-query must be a SHORT, KEYWORD-FOCUSED search query (6 words max). Use the exact phrasing someone would type into Google or DuckDuckGo. No articles, no academic phrasing, no parentheticals.

Examples:
  Bad: "Recent advancements in transformer architectures for natural language processing"
  Good: "transformer architecture NLP breakthroughs 2025"

  Bad: "Understanding the architectural foundations of stateful multi-actor workflows"
  Good: "LangGraph tutorial Python"

  Bad: "Comparative analysis of major cloud computing providers' service offerings"
  Good: "AWS vs Azure vs GCP comparison 2025"

Respond with a JSON object:
{
  "sub_queries": ["query 1", "query 2", ...]
}
"""


async def plan(query: str) -> list[str]:
    llm = get_llm()
    result = await llm.generate_structured(
        prompt=f"Research query: {query}\n\nDecompose this into sub-topics to search for.",
        system=PLANNER_SYSTEM,
        model=_PlanResponse,
    )
    return result.sub_queries
