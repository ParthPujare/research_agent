from pydantic import BaseModel

from research_agent.llm import get_llm


class _PlanResponse(BaseModel):
    sub_queries: list[str]


PLANNER_SYSTEM = """You are a research planning assistant. Given a user query, decompose it into 3-6 specific sub-topics that should be researched independently to comprehensively answer the query.

For each sub-topic, provide a specific search query that would find relevant information.

Respond with a JSON object:
{
  "sub_queries": ["sub-query 1", "sub-query 2", ...]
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
