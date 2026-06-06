import asyncio
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from research_agent.models import Fact, MergedFact
from research_agent.nodes.collector import collect
from research_agent.nodes.extractor import extract_facts, extract_page
from research_agent.nodes.generator import generate_report
from research_agent.nodes.merger import merge_facts
from research_agent.nodes.planner import plan
from research_agent.nodes.searcher import search_all


class ResearchState(TypedDict):
    query: str
    sub_queries: list[str]
    search_results: dict[str, list[dict[str, Any]]]
    collected_pages: list[dict[str, Any]]
    facts: list[Fact]
    merged_facts: list[MergedFact]
    report: str | None


async def plan_node(state: ResearchState) -> dict:
    sub_queries = await plan(state["query"])
    return {"sub_queries": sub_queries}


async def search_node(state: ResearchState) -> dict:
    results = await search_all(state["sub_queries"])
    return {"search_results": results}


async def collect_node(state: ResearchState) -> dict:
    urls: list[str] = []
    for results in state["search_results"].values():
        urls.extend(r["url"] for r in results)
    pages = await collect(urls)
    return {"collected_pages": pages}


async def extract_node(state: ResearchState) -> dict:
    pages = state["collected_pages"]
    extracted = await asyncio.gather(*(extract_page(p) for p in pages))
    extracted = [e for e in extracted if e is not None]

    fact_lists = await asyncio.gather(*(extract_facts(e) for e in extracted))
    all_facts = [f for fl in fact_lists for f in fl]
    return {"facts": all_facts}


async def merge_node(state: ResearchState) -> dict:
    merged = await merge_facts(state["facts"])
    return {"merged_facts": merged}


async def generate_node(state: ResearchState) -> dict:
    if not state["merged_facts"]:
        return {"report": None}
    report = await generate_report(state["query"], state["merged_facts"])
    return {"report": report}


def build_research_graph() -> StateGraph:
    graph = StateGraph(ResearchState)

    graph.add_node("plan", plan_node)
    graph.add_node("search", search_node)
    graph.add_node("collect", collect_node)
    graph.add_node("extract", extract_node)
    graph.add_node("merge", merge_node)
    graph.add_node("generate", generate_node)

    graph.add_edge(START, "plan")
    graph.add_edge("plan", "search")
    graph.add_edge("search", "collect")
    graph.add_edge("collect", "extract")
    graph.add_edge("extract", "merge")
    graph.add_edge("merge", "generate")
    graph.add_edge("generate", END)

    return graph.compile()


research_graph = build_research_graph()



