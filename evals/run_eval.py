"""Evaluate both agents end-to-end.

1. Playwright drives the real website (the same path a user takes) for every dataset case and captures the
   answer, the MCP tool chips (Prompt Agent) or the subagent/tool flow (Hosted Agent) and a screenshot.
2. Deterministic checks (expected tools / subagents / cities, forbidden tools, keywords).
3. Microsoft Foundry cloud evaluation (OpenAI Evals API on the project) with built-in LLM-judge evaluators
   (relevance, task_adherence, coherence) judged by gpt-6.2-sol. Results are logged in the Foundry portal.

Usage: python evals/run_eval.py [--base-url http://127.0.0.1:8000] [--agent prompt|hosted|both] [--no-foundry]
"""
import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from playwright.sync_api import sync_playwright

from common import config

RESULTS = HERE / "results"


def load(name):
    return [json.loads(l) for l in (HERE / name).read_text(encoding="utf-8").splitlines() if l.strip()]


def run_prompt_case(page, case):
    page.fill('[data-testid="prompt-input"]', case["query"])
    t0 = time.time()
    page.click('[data-testid="prompt-submit"]')
    page.wait_for_function("document.querySelector('[data-testid=prompt-out]').dataset.state==='done' || document.querySelector('[data-testid=prompt-out]').dataset.state==='error'", timeout=240000)
    out = page.inner_text('[data-testid="prompt-out"]')
    tools = [t.replace("MCP · ", "") for t in page.locator('[data-testid="prompt-tools"] .chip').all_inner_texts()]
    return {"response": out, "tools": tools, "latency_s": round(time.time() - t0, 1),
            "state": page.get_attribute('[data-testid="prompt-out"]', "data-state")}


def run_hosted_case(page, case):
    page.fill('[data-testid="hosted-input"]', case["query"])
    t0 = time.time()
    page.click('[data-testid="hosted-submit"]')
    page.wait_for_function("document.querySelector('[data-testid=hosted-out]').dataset.state==='done' || document.querySelector('[data-testid=hosted-out]').dataset.state==='error'", timeout=420000)
    out = page.inner_text('[data-testid="hosted-out"]')
    steps = page.locator('[data-testid="hosted-flow"] .step').all_inner_texts()
    agents = sorted({s.split("\n")[0].strip() for s in steps})
    return {"response": out, "agents": agents, "flow": steps, "latency_s": round(time.time() - t0, 1),
            "state": page.get_attribute('[data-testid="hosted-out"]', "data-state")}


def check(case, r):
    checks = {"ui_completed": r["state"] == "done"}
    if "expected_tools" in case:
        checks["expected_tools_called"] = all(t in r["tools"] for t in case["expected_tools"])
    if "forbidden_tools" in case:
        checks["no_forbidden_tools"] = not any(t in r["tools"] for t in case["forbidden_tools"])
    if "expected_agents" in case:
        checks["subagents_delegated"] = all(a in r["agents"] for a in case["expected_agents"])
    if "expected_cities" in case:
        checks["cities_covered"] = all(c in r["response"] for c in case["expected_cities"])
    if "must_include_any" in case:
        checks["has_keywords"] = any(k in r["response"] for k in case["must_include_any"])
    return checks


def collect(base_url, which, headless=True):
    RESULTS.mkdir(exist_ok=True)
    out = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless)
        for name, runner, tab, ds in (("prompt_agent", run_prompt_case, "deals", "dataset_prompt_agent.jsonl"),
                                      ("hosted_agent", run_hosted_case, "compare", "dataset_hosted_agent.jsonl")):
            if which not in ("both", name.split("_")[0]):
                continue
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            page.goto(base_url)
            page.click(f'[data-testid="tab-{tab}"]')
            rows = []
            for case in load(ds):
                print(f"[{name}] {case['id']}: {case['query']}", flush=True)
                try:
                    r = runner(page, case)
                except Exception as e:
                    r = {"response": f"UI error: {e}", "tools": [], "agents": [], "latency_s": 0, "state": "error"}
                page.screenshot(path=str(RESULTS / f"{name}-{case['id']}.png"), full_page=True)
                r["checks"] = check(case, r)
                rows.append({**case, **r})
                print("   ", r["checks"], f"{r['latency_s']}s", flush=True)
            out[name] = rows
            page.close()
        browser.close()
    return out


def foundry_eval(name, rows):
    """Run built-in Foundry evaluators on the captured (query, response) pairs; returns metrics + portal URL."""
    from azure.ai.projects import AIProjectClient
    from azure.identity import DefaultAzureCredential

    project = AIProjectClient(endpoint=config.PROJECT_ENDPOINT, credential=DefaultAzureCredential())
    client = project.get_openai_client()
    init = {"deployment_name": config.MODEL}
    mapping = {"query": "{{item.query}}", "response": "{{item.response}}"}
    criteria = [{"type": "azure_ai_evaluator", "name": ev, "evaluator_name": f"builtin.{ev}",
                 "data_mapping": mapping, "initialization_parameters": init}
                for ev in ("relevance", "task_adherence", "coherence")]
    ev = client.evals.create(
        name=f"mcd-{name}-playwright-eval",
        data_source_config={"type": "custom", "item_schema": {
            "type": "object", "properties": {"query": {"type": "string"}, "response": {"type": "string"}},
            "required": ["query", "response"]}, "include_sample_schema": True},
        testing_criteria=criteria)
    run = client.evals.runs.create(
        eval_id=ev.id, name=f"{name}-{time.strftime('%Y%m%d-%H%M%S')}",
        data_source={"type": "jsonl", "source": {"type": "file_content", "content": [
            {"item": {"query": r["query"], "response": r["response"]}} for r in rows]}})
    while run.status not in ("completed", "failed", "canceled"):
        time.sleep(10)
        run = client.evals.runs.retrieve(run_id=run.id, eval_id=ev.id)
    items = list(client.evals.runs.output_items.list(run_id=run.id, eval_id=ev.id))
    scores: dict[str, list[float]] = {}
    for it in items:
        for res in it.results:
            s = getattr(res, "score", None)
            if s is not None:
                scores.setdefault(res.name, []).append(float(s))
    metrics = {f"foundry/{k}": sum(v) / len(v) for k, v in scores.items()}
    return {"status": run.status, "metrics": metrics, "foundry_url": getattr(run, "report_url", None),
            "eval_id": ev.id, "run_id": run.id}


def summarize(name, rows, foundry):
    n = len(rows)
    allchecks = {k for r in rows for k in r["checks"]}
    metrics = {f"check/{k}": sum(r["checks"].get(k, True) for r in rows) / n for k in sorted(allchecks)}
    metrics["avg_latency_s"] = sum(r["latency_s"] for r in rows) / n
    if foundry:
        metrics.update(foundry["metrics"])
    return {"agent": name, "cases": n, "metrics": metrics,
            "foundry_url": (foundry or {}).get("foundry_url"), "foundry": foundry}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://127.0.0.1:8000")
    ap.add_argument("--agent", default="both", choices=["prompt", "hosted", "both"])
    ap.add_argument("--no-foundry", action="store_true")
    ap.add_argument("--headed", action="store_true")
    a = ap.parse_args()
    data = collect(a.base_url, a.agent, headless=not a.headed)
    for name, rows in data.items():
        foundry = None
        if not a.no_foundry:
            try:
                foundry = foundry_eval(name, rows)
            except Exception as e:
                print(f"Foundry evaluation for {name} failed: {type(e).__name__}: {e}")
        summary = summarize(name, rows, foundry)
        (RESULTS / f"{name}.rows.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        (RESULTS / f"{name}.summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print(name, json.dumps(summary["metrics"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
