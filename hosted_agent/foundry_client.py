"""Invoke the Hosted Agent deployed in Foundry through its Responses agent endpoint."""
from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from openai import OpenAI

from common import config


def ask(question: str) -> dict:
    base = f"{config.PROJECT_ENDPOINT.rstrip('/')}/agents/{config.HOSTED_AGENT_NAME}/endpoint/protocols/openai"
    client = OpenAI(
        base_url=base,
        api_key=get_bearer_token_provider(DefaultAzureCredential(), "https://ai.azure.com/.default"),
        default_query={"api-version": "v1"},
        timeout=280,
    )
    resp = client.responses.create(model=config.MODEL, input=question)
    return {"answer": resp.output_text, "trace": []}
