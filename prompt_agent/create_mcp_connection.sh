#!/usr/bin/env bash
# Stores the McDonald's MCP key as a Foundry project connection (CustomKeys -> "Authorization" header),
# so the key never appears in the agent definition. Requires az login and MCD_MCP_KEY in env/.env.
set -euo pipefail
cd "$(dirname "$0")/.."
set -a; . ./.env; set +a
SUB=$(az account show --query id -o tsv)
az rest --method put \
  --url "https://management.azure.com/subscriptions/$SUB/resourceGroups/rg-kinfey/providers/Microsoft.CognitiveServices/accounts/kinfey-ai-ms-foundry/projects/kinfey-ai-ms-foundry-proj/connections/mcd-mcp?api-version=2025-04-01-preview" \
  --body "{\"properties\":{\"category\":\"RemoteTool\",\"target\":\"$MCD_MCP_ENDPOINT\",\"authType\":\"CustomKeys\",\"isSharedToAll\":false,\"credentials\":{\"keys\":{\"Authorization\":\"Bearer $MCD_MCP_KEY\"}},\"metadata\":{\"type\":\"custom_MCP\"}}}"
