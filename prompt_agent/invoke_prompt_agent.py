import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential

from common import config


def ask(question: str) -> dict:
    """Run the Prompt Agent; returns the answer plus the MCP tools Foundry invoked."""
    project = AIProjectClient(endpoint=config.PROJECT_ENDPOINT, credential=DefaultAzureCredential())
    openai = project.get_openai_client()
    resp = openai.responses.create(
        input=question,
        extra_body={"agent_reference": {"name": config.PROMPT_AGENT_NAME, "type": "agent_reference"}},
    )
    tools = [i.name for i in resp.output if getattr(i, "type", "") == "mcp_call"]
    return {"answer": resp.output_text, "tools": tools}


if __name__ == "__main__":
    r = ask(" ".join(sys.argv[1:]) or "今天有什麼麥當勞優惠？")
    print("MCP tools called:", r["tools"])
    print(r["answer"])
