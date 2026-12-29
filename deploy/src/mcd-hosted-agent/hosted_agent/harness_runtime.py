"""Subagent runtime built on the DeepSeek Harness Python SDK (`deepseek_harness.DeepSeekHarness`).

The harness client is protocol-aware (tool-call salvage, reasoning lifecycle, usage normalisation) and
OpenAI-compatible, so it is pointed at the Microsoft Foundry `/openai/v1` endpoint serving gpt-6.2-sol.
"""
import json
import time
from dataclasses import dataclass, field
from typing import Callable

from azure.identity import DefaultAzureCredential
from deepseek_harness import DeepSeekHarness

from common import config

_cred = DefaultAzureCredential()


def make_client() -> DeepSeekHarness:
    token = _cred.get_token("https://ai.azure.com/.default").token
    return DeepSeekHarness(api_key=token, base_url=config.OPENAI_BASE_URL)


@dataclass
class Trace:
    events: list = field(default_factory=list)
    tokens: int = 0

    def add(self, agent: str, kind: str, name: str = "", detail: str = ""):
        self.events.append({"t": round(time.time(), 2), "agent": agent, "kind": kind, "name": name, "detail": detail[:300]})


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict
    fn: Callable[..., object]

    def spec(self) -> dict:
        return {"type": "function", "name": self.name, "description": self.description, "parameters": self.parameters}


class SubAgent:
    """An agent with its own system prompt, tool allow-list and tool-calling loop."""

    def __init__(self, name: str, system: str, tools: list[Tool], max_turns: int = 8):
        self.name, self.system, self.tools, self.max_turns = name, system, {t.name: t for t in tools}, max_turns

    def run(self, task: str, client: DeepSeekHarness, trace: Trace) -> str:
        # gpt-6.2-sol rejects function tools on /chat/completions (reasoning_effort conflict), so the loop uses
        # the Responses API of the OpenAI client wrapped by the harness; usage is normalised by the harness.
        trace.add(self.name, "start", detail=task)
        oai = client._oai
        specs = [t.spec() for t in self.tools.values()]
        kwargs = dict(model=config.MODEL, instructions=self.system, tools=specs, max_output_tokens=6000)
        resp = oai.responses.create(input=task, **kwargs)
        for _ in range(self.max_turns):
            trace.tokens += getattr(resp.usage, "total_tokens", 0) or 0
            calls = [i for i in resp.output if i.type == "function_call"]
            if not calls:
                trace.add(self.name, "final", detail=resp.output_text)
                return resp.output_text
            outputs = []
            for c in calls:
                try:
                    args = json.loads(c.arguments or "{}")
                    trace.add(self.name, "tool", c.name, json.dumps(args, ensure_ascii=False))
                    result = self.tools[c.name].fn(**args)
                except Exception as e:
                    result = {"error": f"{type(e).__name__}: {e}"}
                    trace.add(self.name, "tool_error", c.name, str(e))
                outputs.append({"type": "function_call_output", "call_id": c.call_id,
                                "output": json.dumps(result, ensure_ascii=False)[:12000]})
            resp = oai.responses.create(input=outputs, previous_response_id=resp.id, **kwargs)
        return "(max turns reached)"
