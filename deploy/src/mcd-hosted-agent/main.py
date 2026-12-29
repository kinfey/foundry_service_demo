"""Foundry Hosted Agent (Responses protocol) wrapping the DeepSeek-Harness multi-city combo orchestrator."""
import asyncio

from azure.ai.agentserver.responses import (
    CreateResponse,
    ResponseContext,
    ResponsesAgentServerHost,
    TextResponse,
)

from hosted_agent.agents import Session

app = ResponsesAgentServerHost()


@app.response_handler
async def handle_response(request: CreateResponse, context: ResponseContext, _cancel: asyncio.Event):
    question = (await context.get_input_text() or "").strip() or "比较上海和北京的麦当劳套餐价格"

    async def stream_text():
        try:
            result = await asyncio.to_thread(Session().run, question)
            yield result["answer"]
        except Exception as ex:
            yield f"Hosted agent error: {ex}"

    return TextResponse(context, request, text=stream_text())


if __name__ == "__main__":
    app.run()
