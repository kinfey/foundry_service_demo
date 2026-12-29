"""Website backend: serves the static McDonald's-style UI and brokers calls to both agents."""
import asyncio
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from common import config
from hosted_agent.foundry_client import ask as ask_hosted_agent
from prompt_agent.invoke_prompt_agent import ask as ask_prompt_agent

CACHE = ROOT / ".cache"
RESULTS = ROOT / "evals" / "results"
DEALS_QUESTIONS = {
    "zh-Hant": "請整理今天的麥當勞優惠：可領優惠券、進行中與即將開始的活動、今日推薦。",
    "zh-Hans": "请整理今天的麦当劳优惠：可领优惠券、进行中与即将开始的活动、今日推荐。请用简体中文回答。",
    "en": "Summarize today's McDonald's China deals: claimable coupons, ongoing and upcoming campaigns, and today's picks. Answer in English.",
}
DAILY_REFRESH_HOUR = 7

app = FastAPI(title="McDonald's agent demo")


class Q(BaseModel):
    input: str


def _deals_path(day: str, lang: str) -> Path:
    return CACHE / f"deals-{day}-{lang}.json"


def refresh_deals(lang: str = "zh-Hant") -> dict:
    CACHE.mkdir(exist_ok=True)
    r = ask_prompt_agent(DEALS_QUESTIONS[lang])
    r["date"] = dt.date.today().isoformat()
    r["generated_at"] = dt.datetime.now().isoformat(timespec="seconds")
    _deals_path(r["date"], lang).write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    return r


@app.get("/api/deals")
def deals(refresh: bool = False, lang: str = "zh-Hant"):
    if lang not in DEALS_QUESTIONS:
        lang = "zh-Hant"
    p = _deals_path(dt.date.today().isoformat(), lang)
    if p.exists() and not refresh:
        return {**json.loads(p.read_text(encoding="utf-8")), "cached": True}
    try:
        return {**refresh_deals(lang), "cached": False}
    except Exception as e:
        raise HTTPException(502, f"prompt agent failed: {e}")


@app.post("/api/prompt-agent")
def prompt_agent(q: Q):
    try:
        return ask_prompt_agent(q.input)
    except Exception as e:
        raise HTTPException(502, f"prompt agent failed: {e}")


@app.post("/api/hosted-agent")
def hosted_agent(q: Q):
    try:
        if config.HOSTED_AGENT_URL:
            r = httpx.post(f"{config.HOSTED_AGENT_URL}/invoke", json=q.model_dump(), timeout=300)
            r.raise_for_status()
            return r.json()
        return ask_hosted_agent(q.input)
    except Exception as e:
        raise HTTPException(502, f"hosted agent failed: {e}")


@app.get("/api/eval-results")
def eval_results():
    out = {}
    for name in ("prompt_agent", "hosted_agent"):
        p = RESULTS / f"{name}.summary.json"
        out[name] = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    return out


@app.get("/api/health")
def health():
    return {"status": "ok"}


async def _daily_loop():
    """Refresh the deals cache once a day at DAILY_REFRESH_HOUR local time."""
    while True:
        now = dt.datetime.now()
        nxt = now.replace(hour=DAILY_REFRESH_HOUR, minute=0, second=0, microsecond=0)
        if nxt <= now:
            nxt += dt.timedelta(days=1)
        await asyncio.sleep((nxt - now).total_seconds())
        for lang in DEALS_QUESTIONS:
            try:
                await asyncio.to_thread(refresh_deals, lang)
            except Exception as e:
                print("daily refresh failed:", lang, e)


@app.on_event("startup")
async def _startup():
    asyncio.create_task(_daily_loop())


app.mount("/", StaticFiles(directory=ROOT / "web", html=True), name="web")
