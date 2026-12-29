# McDonald's Agent Hub — Prompt Agent vs Hosted Agent

**English** | [简体中文](README.zh.md)

A demo website that shows the difference between a **Prompt Agent** and a **Hosted Agent** on Microsoft Foundry, and how to **evaluate** both. Both agents use the McDonald's China MCP service (`https://mcp.mcd.cn`, [docs](https://open.mcd.cn/mcp/doc)). The UI imitates McDonald's look and feel (red/yellow, Poppins + Noto Sans) in plain HTML5 + CSS + JavaScript and supports Traditional Chinese, Simplified Chinese and English.

| | Prompt Agent | Hosted Agent |
|---|---|---|
| Purpose | Daily deals via MCP | Multi-city meal lookup → price comparison → sales advice |
| Implementation | `prompt_agent/` — Foundry-managed (model + instructions + MCP tool), no-code deployment | `hosted_agent/` — Python + DeepSeek Harness SDK, orchestrator + 3 subagents, code deployment |
| Model | gpt-6.2-sol | gpt-6.2-sol |
| Who runs the loop | Foundry service | Your code (deterministic price math, shared state) |

Hosted Agent subagents: **meal finder** (MCP lookup per city) → **price comparer** (same meal across cities) → **sales advisor** (advice combined with coupons, if any).

## Architecture

![Architecture](web/assets/architecture-en.png)

The site shows the same diagram as an animated data-flow view (**Architecture** tab). PNGs for all three languages are in `web/assets/`.

- **Frontend** — static HTML5/CSS/JS served by FastAPI, three languages.
- **Web App** — Azure App Service (Python/FastAPI) calls Foundry with its managed identity (Entra ID token, no stored keys) and caches the daily deals at 07:00.
- **Prompt Agent** — declarative agent; the MCP key is held in a Foundry project connection (`mcd-mcp`), never in the agent definition.
- **Hosted Agent** — Responses-protocol hosted agent deployed with `azd`.
- **Evaluation** — Microsoft Foundry Evals (relevance, coherence, task_adherence, with gpt-6.2-sol as judge) plus deterministic checks, run separately for each agent.

## Run locally

Prerequisites: Python 3.12+, Azure CLI (`az login`), access to a Foundry project with a `gpt-6.2-sol` deployment, and a McDonald's MCP key.

```bash
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
cp .env.example .env                           # set MCD_MCP_KEY and your Foundry endpoints
./prompt_agent/create_mcp_connection.sh        # store the MCP key as a project connection (mcd-mcp)
python prompt_agent/create_prompt_agent.py     # create a new Prompt Agent version
python hosted_agent/server.py &                # local Hosted Agent on :8089
HOSTED_AGENT_URL=http://127.0.0.1:8089 uvicorn webapp.server:app --port 8000   # http://127.0.0.1:8000
```

With `HOSTED_AGENT_URL` empty, `/api/hosted-agent` calls the Hosted Agent deployed in Foundry instead. Daily deals refresh automatically at 07:00 and are cached per date and language in `.cache/`.

## Evaluation

```bash
python evals/run_eval.py     # Playwright drives the site → deterministic checks → Foundry built-in evaluators
pytest evals/e2e -q          # UI smoke test (tabs, theme, languages, architecture)
```

Results go to `evals/results/*.summary.json` (with screenshots) and are shown in the site's **Agent evaluation** tab.

## Deploy to Azure

- **Hosted Agent** — `deploy/` is an azd project (`azure.yaml` + `src/mcd-hosted-agent/`). After code changes, sync `common/` and `hosted_agent/` into `deploy/src/mcd-hosted-agent/`, set `MCD_MCP_KEY` in the azd environment, then run `azd deploy --no-prompt` from `deploy/`. The agent identity needs the account-level **Foundry User** role to call `gpt-6.2-sol`.
- **Frontend + API** — zip-deploy `webapp/`, `web/`, `common/`, the client files in `hosted_agent/` and `prompt_agent/`, and a web-only `requirements.txt` to an Azure Web App (Linux, Python 3.12) with startup command `python -m uvicorn webapp.server:app --host 0.0.0.0 --port 8000` and app settings `WEBSITES_PORT=8000`, `SCM_DO_BUILD_DURING_DEPLOYMENT=true`, `MCD_MCP_KEY`, `HOSTED_AGENT_NAME`, `PROMPT_AGENT_NAME`. Give its managed identity **Foundry User** on the Foundry account.

Regenerate the architecture PNGs with `python scripts/render_architecture.py` (source: `web/arch/diagram.html`).

## Design notes

- **Safety** — only read-only MCP tools are exposed (`common/config.py: READ_ONLY_TOOLS`); no ordering, cancelling or coupon claiming. The key never appears in code or agent definitions.
- `deepseek-harness` (PyPI 0.3.1) wraps chat/completions only; gpt-6.2-sol function tools need the Responses API, so `harness_runtime.py` calls the Responses API through the OpenAI client wrapped by the harness.
- Prices come from MCP `calculate-price` (CNY) for one representative store per city.
- Never commit `.env` or `deploy/.azure/` — they contain secrets.

## Disclaimer

Demo project. Data comes from the McDonald's China MCP service. The look and feel is a style imitation, not an official site. McDonald's and all other product and technology logos belong to their respective owners.
