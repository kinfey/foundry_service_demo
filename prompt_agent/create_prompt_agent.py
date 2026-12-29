"""Create (or add a new version of) the McDonald's daily-deals Prompt Agent in Microsoft Foundry.

A Prompt Agent = model + instructions + tools, fully managed by Foundry. No code or container is deployed.
The MCP tool is called by Foundry itself (server side), so the MCP key lives in the project connection `mcd-mcp` (see create_mcp_connection.sh).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import MCPTool, PromptAgentDefinition
from azure.identity import DefaultAzureCredential

from common import config

INSTRUCTIONS = (Path(__file__).parent / "instructions.md").read_text(encoding="utf-8")


def build_definition() -> PromptAgentDefinition:
    mcp = MCPTool(
        server_label="mcd",
        server_url=config.MCD_MCP_ENDPOINT,
        project_connection_id="mcd-mcp",
        allowed_tools=config.READ_ONLY_TOOLS,
        require_approval="never",
    )
    return PromptAgentDefinition(model=config.MODEL, instructions=INSTRUCTIONS, tools=[mcp])


def main() -> None:
    client = AIProjectClient(endpoint=config.PROJECT_ENDPOINT, credential=DefaultAzureCredential())
    agent = client.agents.create_version(
        agent_name=config.PROMPT_AGENT_NAME,
        definition=build_definition(),
        description="McDonald's China daily deals agent (Prompt Agent + MCP)",
    )
    print(f"created agent={agent.name} version={agent.version}")


if __name__ == "__main__":
    main()
