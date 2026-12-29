# 麦当劳 Agent 中心 — Prompt Agent vs Hosted Agent

[English](README.md) | **简体中文**

这是一个演示网站，展示 Microsoft Foundry 上 **Prompt Agent** 与 **Hosted Agent** 的差异，以及如何**评估**两者。两个 Agent 都使用麦当劳中国 MCP 服务（`https://mcp.mcd.cn`，[文档](https://open.mcd.cn/mcp/doc)）。界面以纯 HTML5 + CSS + JavaScript 模拟麦当劳风格（红黄配色、Poppins + Noto Sans 字体），支持繁体中文、简体中文与英文。

| | Prompt Agent | Hosted Agent |
|---|---|---|
| 用途 | 通过 MCP 获取每日优惠 | 多城市套餐查找 → 价格对比 → 销售建议 |
| 实作 | `prompt_agent/` — Foundry 托管（模型 + 指示 + MCP 工具），无代码部署 | `hosted_agent/` — Python + DeepSeek Harness SDK，orchestrator + 3 个 subagent，代码部署 |
| 模型 | gpt-6.2-sol | gpt-6.2-sol |
| 由谁运行流程 | Foundry 服务 | 你的代码（价格计算确定性、共享状态） |

Hosted Agent 的 subagent：**套餐查找**（依城市以 MCP 查询）→ **价格对比**（相同套餐跨城市比较）→ **销售建议**（结合优惠券（若有）给出建议）。

## 架构

![系统架构](web/assets/architecture-zh-Hans.png)

网站的 **系统架构** 标签页以动态数据流图展示同一张图。三种语言的 PNG 位于 `web/assets/`。

- **前端** — 由 FastAPI 提供的静态 HTML5/CSS/JS，支持三种语言。
- **Web App** — Azure App Service（Python/FastAPI），以托管标识调用 Foundry（Entra ID 令牌，不存储密钥），并于每天 07:00 缓存每日优惠。
- **Prompt Agent** — 声明式 Agent；MCP 密钥存放在 Foundry 项目连接（`mcd-mcp`），不会出现在 Agent 定义中。
- **Hosted Agent** — 以 `azd` 部署、使用 Responses 协议的 Hosted Agent。
- **评估** — Microsoft Foundry Evals（relevance、coherence、task_adherence，以 gpt-6.2-sol 作为评审）加上确定性检查，分别评估两个 Agent。

## 本地运行

前置条件：Python 3.12+、Azure CLI（`az login`）、具备 `gpt-6.2-sol` 部署的 Foundry 项目，以及麦当劳 MCP 密钥。

```bash
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
cp .env.example .env                           # 填入 MCD_MCP_KEY 与你的 Foundry 端点
./prompt_agent/create_mcp_connection.sh        # 将 MCP 密钥存为项目连接 (mcd-mcp)
python prompt_agent/create_prompt_agent.py     # 创建 Prompt Agent 新版本
python hosted_agent/server.py &                # 本地 Hosted Agent :8089
HOSTED_AGENT_URL=http://127.0.0.1:8089 uvicorn webapp.server:app --port 8000   # http://127.0.0.1:8000
```

`HOSTED_AGENT_URL` 留空时，`/api/hosted-agent` 会改为调用部署在 Foundry 的 Hosted Agent。每日优惠于每天 07:00 自动刷新，并按日期与语言缓存于 `.cache/`。

## 评估

```bash
python evals/run_eval.py     # Playwright 操作网站 → 确定性检查 → Foundry 内置评估器
pytest evals/e2e -q          # UI 冒烟测试（标签页、主题、语言、架构图）
```

结果写入 `evals/results/*.summary.json`（含截图），并显示于网站的 **Agent 评估** 标签页。

## 部署到 Azure

- **Hosted Agent** — `deploy/` 为 azd 项目（`azure.yaml` + `src/mcd-hosted-agent/`）。修改程序后，先将 `common/` 与 `hosted_agent/` 同步到 `deploy/src/mcd-hosted-agent/`，在 azd 环境中设置 `MCD_MCP_KEY`，再于 `deploy/` 运行 `azd deploy --no-prompt`。Agent 身份需要账号级别的 **Foundry User** 角色才能调用 `gpt-6.2-sol`。
- **前端 + API** — 将 `webapp/`、`web/`、`common/`、`hosted_agent/` 与 `prompt_agent/` 中的客户端文件，以及仅含网站所需的 `requirements.txt`，以 zip 部署到 Azure Web App（Linux、Python 3.12），启动命令为 `python -m uvicorn webapp.server:app --host 0.0.0.0 --port 8000`，应用设置包含 `WEBSITES_PORT=8000`、`SCM_DO_BUILD_DURING_DEPLOYMENT=true`、`MCD_MCP_KEY`、`HOSTED_AGENT_NAME`、`PROMPT_AGENT_NAME`。并为其托管标识授予 Foundry 账号的 **Foundry User** 角色。

以 `python scripts/render_architecture.py` 重新生成架构图 PNG（来源：`web/arch/diagram.html`）。

## 设计说明

- **安全** — 仅开放只读 MCP 工具（`common/config.py: READ_ONLY_TOOLS`），不下单、不取消、不领券；密钥不进入代码或 Agent 定义。
- `deepseek-harness`（PyPI 0.3.1）只封装 chat/completions；gpt-6.2-sol 的函数工具须走 Responses API，因此 `harness_runtime.py` 通过 harness 所包装的 OpenAI client 调用 Responses API。
- 价格取自各城市「单一代表门店」的 MCP `calculate-price`（人民币）。
- 切勿提交 `.env` 或 `deploy/.azure/`，其中含有机密信息。

## 免责声明

演示项目。数据来自麦当劳中国 MCP 服务。界面仅为风格模仿，并非官方网站。麦当劳及其他产品与技术标识均属各自所有者。
