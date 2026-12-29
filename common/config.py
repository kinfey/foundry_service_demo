import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

MCD_MCP_ENDPOINT = os.getenv("MCD_MCP_ENDPOINT", "https://mcp.mcd.cn")
MCD_MCP_KEY = os.getenv("MCD_MCP_KEY", "")
PROJECT_ENDPOINT = os.getenv(
    "FOUNDRY_PROJECT_ENDPOINT",
    "https://kinfey-ai-ms-foundry.services.ai.azure.com/api/projects/kinfey-ai-ms-foundry-proj",
)
OPENAI_BASE_URL = os.getenv(
    "FOUNDRY_OPENAI_BASE_URL", "https://kinfey-ai-ms-foundry.services.ai.azure.com/openai/v1/"
)
MODEL = os.getenv("MODEL_DEPLOYMENT", "gpt-6.2-sol")
PROMPT_AGENT_NAME = os.getenv("PROMPT_AGENT_NAME", "mcd-deals-prompt-agent")
# Empty => call the deployed Foundry Hosted Agent; set to a URL to use the local /invoke server.
HOSTED_AGENT_URL = os.getenv("HOSTED_AGENT_URL", "")
HOSTED_AGENT_NAME = os.getenv("HOSTED_AGENT_NAME", "mcd-combo-hosted-agent")

# Read-only MCP tools only: the agents must never place orders, cancel orders or claim coupons.
READ_ONLY_TOOLS = [
    "now-time-info",
    "campaign-calendar",
    "available-coupons",
    "query-nearby-stores",
    "query-meals",
    "query-meal-detail",
    "query-store-coupons",
    "calculate-price",
    "list-nutrition-foods",
]
