import asyncio
import sys
import time
from collections.abc import Callable

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.progress import (
    BarColumn,
    Progress,
    SpinnerColumn,
    TextColumn,
    TimeElapsedColumn,
)

from research_agent.database import init_db
from research_agent.nodes.collector import collect
from research_agent.nodes.extractor import extract_facts, extract_page
from research_agent.nodes.generator import generate_report
from research_agent.nodes.merger import merge_facts
from research_agent.nodes.planner import plan
from research_agent.nodes.searcher import search_all

console = Console()
ProgressCallback = Callable[[str, str, float, str], None]
# (step_name, status, elapsed_seconds, detail_string)
# status: "running" | "done" | "warning" | "error"


async def run_research(query: str, progress_callback: ProgressCallback | None = None) -> str:
    init_db()

    if progress_callback is None:
        return await _run_with_rich_progress(query)
    return await _run_pipeline(query, progress_callback)


async def _run_pipeline(query: str, cb: ProgressCallback) -> str:
    cb("plan", "running", 0.0, "")
    t0 = time.monotonic()
    sub_queries = await plan(query)
    dt = time.monotonic() - t0
    cb("plan", "done", dt, f"{len(sub_queries)} sub-topics")

    cb("search", "running", 0.0, "")
    t0 = time.monotonic()
    search_results = await search_all(sub_queries)
    all_urls = [r["url"] for res in search_results.values() for r in res]
    dt = time.monotonic() - t0
    if not all_urls:
        cb("search", "warning", dt, "0 URLs found — try broadening the query")
    else:
        cb("search", "done", dt, f"{len(all_urls)} URLs found")

    cb("collect", "running", 0.0, "")
    t0 = time.monotonic()
    pages = await collect(all_urls)
    dt = time.monotonic() - t0
    cb("collect", "done", dt, f"{len(pages)} pages collected")

    cb("extract", "running", 0.0, "")
    t0 = time.monotonic()
    extracted = await asyncio.gather(*(extract_page(p) for p in pages))
    extracted = [e for e in extracted if e is not None]
    fact_lists = await asyncio.gather(*(extract_facts(e) for e in extracted))
    all_facts = [f for fl in fact_lists for f in fl]
    dt = time.monotonic() - t0
    cb("extract", "done", dt, f"{len(all_facts)} facts extracted")

    cb("merge", "running", 0.0, "")
    t0 = time.monotonic()
    merged = await merge_facts(all_facts)
    dt = time.monotonic() - t0
    cb("merge", "done", dt, f"{len(merged)} consolidated facts")

    if not merged:
        cb("generate", "warning", 0.0, "No facts to synthesize — skipping")
        return ""

    cb("generate", "running", 0.0, "")
    t0 = time.monotonic()
    report = await generate_report(query, merged)
    dt = time.monotonic() - t0
    cb("generate", "done", dt, f"{len(report)} chars")
    return report or ""


async def _run_with_rich_progress(query: str) -> str:
    progress = Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TimeElapsedColumn(),
        console=console,
        transient=False,
    )

    with progress:
        t = progress.add_task("[bold blue]Planning research strategy...", total=None)
        t0 = time.monotonic()
        sub_queries = await plan(query)
        dt = time.monotonic() - t0
        progress.update(t, description=f"[bold green]✓ Planned[/] [dim]({dt:.1f}s, {len(sub_queries)} sub-topics)[/]", completed=100, total=100)

        t = progress.add_task("[bold blue]Searching the web for sources...", total=None)
        t0 = time.monotonic()
        search_results = await search_all(sub_queries)
        all_urls = [r["url"] for res in search_results.values() for r in res]
        dt = time.monotonic() - t0
        if not all_urls:
            console.print("[bold yellow]Warning: No sources found. Try broadening or rephrasing the query.[/]")
        progress.update(t, description=f"[bold green]✓ Searched[/] [dim]({dt:.1f}s, {len(all_urls)} URLs found)[/]", completed=100, total=100)

        t = progress.add_task("[bold blue]Collecting page content...", total=None)
        t0 = time.monotonic()
        pages = await collect(all_urls)
        dt = time.monotonic() - t0
        progress.update(t, description=f"[bold green]✓ Collected[/] [dim]({dt:.1f}s, {len(pages)} pages)[/]", completed=100, total=100)

        t = progress.add_task("[bold blue]Extracting facts from content...", total=None)
        t0 = time.monotonic()
        extracted = await asyncio.gather(*(extract_page(p) for p in pages))
        extracted = [e for e in extracted if e is not None]
        fact_lists = await asyncio.gather(*(extract_facts(e) for e in extracted))
        all_facts = [f for fl in fact_lists for f in fl]
        dt = time.monotonic() - t0
        progress.update(t, description=f"[bold green]✓ Extracted[/] [dim]({dt:.1f}s, {len(all_facts)} facts)[/]", completed=100, total=100)

        t = progress.add_task("[bold blue]Merging and deduplicating facts...", total=None)
        t0 = time.monotonic()
        merged = await merge_facts(all_facts)
        dt = time.monotonic() - t0
        progress.update(t, description=f"[bold green]✓ Merged[/] [dim]({dt:.1f}s, {len(merged)} consolidated facts)[/]", completed=100, total=100)

        if not merged:
            console.print("[bold yellow]No facts to synthesize — skipping report generation.[/]")
            return ""

        t = progress.add_task("[bold blue]Generating final report...", total=None)
        t0 = time.monotonic()
        report = await generate_report(query, merged)
        dt = time.monotonic() - t0
        progress.update(t, description=f"[bold green]✓ Report generated[/] [dim]({dt:.1f}s)[/]", completed=100, total=100)

    return report or ""


def main():
    if len(sys.argv) < 2:
        console.print("[bold red]Usage:[/] python -m research_agent.main <query>")
        sys.exit(1)

    query = " ".join(sys.argv[1:])
    console.print(Panel(f"[bold]Research Query:[/] {query}", style="cyan"))

    report = asyncio.run(_run_with_rich_progress(query))

    if report:
        console.print()
        console.print(Panel(Markdown(report), title="Research Report"))
    else:
        console.print("[bold red]No report was generated.")


if __name__ == "__main__":
    main()
