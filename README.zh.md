# 麥當勞 Agent 中心 — Prompt Agent vs Hosted Agent

[English](README.md) | **繁體中文**

這是一個示範網站，展示 Microsoft Foundry 上 **Prompt Agent** 與 **Hosted Agent** 的差異，以及如何**評估**兩者。兩個 Agent 都使用麥當勞中國 MCP 服務（`https://mcp.mcd.cn`，[文件](https://open.mcd.cn/mcp/doc)）。介面以純 HTML5 + CSS + JavaScript 模擬麥當勞風格（紅黃配色、Poppins + Noto Sans 字型），支援繁體中文、簡體中文與英文。

| | Prompt Agent | Hosted Agent |
|---|---|---|
| 用途 | 透過 MCP 取得每日優惠 | 多城市套餐查找 → 價格對比 → 銷售建議 |
| 實作 | `prompt_agent/` — Foundry 託管（模型 + 指示 + MCP 工具），無程式碼部署 | `hosted_agent/` — Python + DeepSeek Harness SDK，orchestrator + 3 個 subagent，程式碼部署 |
| 模型 | gpt-6.2-sol | gpt-6.2-sol |
| 由誰執行流程 | Foundry 服務 | 你的程式碼（價格計算確定性、共享狀態） |

Hosted Agent 的 subagent：**套餐查找**（依城市以 MCP 查詢）→ **價格對比**（相同套餐跨城市比較）→ **銷售建議**（結合優惠券（若有）給出建議）。

## 架構

![系統架構](web/assets/architecture-zh-Hant.png)

網站的 **系統架構** 分頁以動態數據流圖呈現同一張圖。三種語言的 PNG 位於 `web/assets/`。

- **前端** — 由 FastAPI 提供的靜態 HTML5/CSS/JS，支援三種語言。
- **Web App** — Azure App Service（Python/FastAPI），以受控識別呼叫 Foundry（Entra ID 權杖，不儲存金鑰），並於每天 07:00 快取每日優惠。
- **Prompt Agent** — 宣告式 Agent；MCP 金鑰存放在 Foundry 專案連線（`mcd-mcp`），不會出現在 Agent 定義中。
- **Hosted Agent** — 以 `azd` 部署、使用 Responses 協議的 Hosted Agent。
- **評估** — Microsoft Foundry Evals（relevance、coherence、task_adherence，以 gpt-6.2-sol 作為評審）加上確定性檢查，分別評估兩個 Agent。

## 本機執行

前置需求：Python 3.12+、Azure CLI（`az login`）、具備 `gpt-6.2-sol` 部署的 Foundry 專案，以及麥當勞 MCP 金鑰。

```bash
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
cp .env.example .env                           # 填入 MCD_MCP_KEY 與你的 Foundry 端點
./prompt_agent/create_mcp_connection.sh        # 將 MCP 金鑰存為專案連線 (mcd-mcp)
python prompt_agent/create_prompt_agent.py     # 建立 Prompt Agent 新版本
python hosted_agent/server.py &                # 本機 Hosted Agent :8089
HOSTED_AGENT_URL=http://127.0.0.1:8089 uvicorn webapp.server:app --port 8000   # http://127.0.0.1:8000
```

`HOSTED_AGENT_URL` 留空時，`/api/hosted-agent` 會改為呼叫部署在 Foundry 的 Hosted Agent。每日優惠於每天 07:00 自動刷新，並依日期與語言快取於 `.cache/`。

## 評估

```bash
python evals/run_eval.py     # Playwright 操作網站 → 確定性檢查 → Foundry 內建評估器
pytest evals/e2e -q          # UI 冒煙測試（分頁、主題、語言、架構圖）
```

結果寫入 `evals/results/*.summary.json`（含截圖），並顯示於網站的 **Agent 評估** 分頁。

## 部署到 Azure

- **Hosted Agent** — `deploy/` 為 azd 專案（`azure.yaml` + `src/mcd-hosted-agent/`）。修改程式後，先將 `common/` 與 `hosted_agent/` 同步到 `deploy/src/mcd-hosted-agent/`，在 azd 環境中設定 `MCD_MCP_KEY`，再於 `deploy/` 執行 `azd deploy --no-prompt`。Agent 身分需要帳號層級的 **Foundry User** 角色才能呼叫 `gpt-6.2-sol`。
- **前端 + API** — 將 `webapp/`、`web/`、`common/`、`hosted_agent/` 與 `prompt_agent/` 中的用戶端檔案，以及僅含網站所需的 `requirements.txt`，以 zip 部署到 Azure Web App（Linux、Python 3.12），啟動命令為 `python -m uvicorn webapp.server:app --host 0.0.0.0 --port 8000`，應用程式設定包含 `WEBSITES_PORT=8000`、`SCM_DO_BUILD_DURING_DEPLOYMENT=true`、`MCD_MCP_KEY`、`HOSTED_AGENT_NAME`、`PROMPT_AGENT_NAME`。並為其受控識別授予 Foundry 帳號的 **Foundry User** 角色。

以 `python scripts/render_architecture.py` 重新產生架構圖 PNG（來源：`web/arch/diagram.html`）。

## 設計說明

- **安全** — 僅開放唯讀 MCP 工具（`common/config.py: READ_ONLY_TOOLS`），不下單、不取消、不領券；金鑰不進入程式碼或 Agent 定義。
- `deepseek-harness`（PyPI 0.3.1）只封裝 chat/completions；gpt-6.2-sol 的函式工具須走 Responses API，因此 `harness_runtime.py` 透過 harness 所包裝的 OpenAI client 呼叫 Responses API。
- 價格取自各城市「單一代表門店」的 MCP `calculate-price`（人民幣）。
- 切勿提交 `.env` 或 `deploy/.azure/`，其中含有機密。

## 免責聲明

示範專案。資料來自麥當勞中國 MCP 服務。介面僅為風格模仿，並非官方網站。麥當勞及其他產品與技術商標皆屬各自擁有者。
