"""HTTP entrypoint of the Hosted Agent (container). POST /invoke {"input": "..."}"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import uvicorn
from fastapi import FastAPI
from pydantic import BaseModel

from hosted_agent.agents import Session

app = FastAPI(title="McDonald's multi-city combo hosted agent")


class Req(BaseModel):
    input: str


@app.get("/health")
def health():
    return {"status": "ok", "agent": "mcd-combo-hosted-agent", "runtime": "deepseek-harness"}


@app.post("/invoke")
def invoke(req: Req):
    return Session().run(req.input)


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8089)
