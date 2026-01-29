"""FastAPI server for CometChat LangGraph Agent (NDJSON Streaming)"""

import os
import json
import uuid
from typing import List, Literal, Optional, AsyncGenerator

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import uvicorn

from langchain_core.messages import (
    HumanMessage,
    AIMessage,
    SystemMessage,
    ToolMessage
)

from cometchat_langgraph_agent.agent import graph

app = FastAPI(
    title="CometChat LangGraph Weather API",
    version="1.0.0",
)

class IncomingMessage(BaseModel):
    role: Literal["user", "assistant", "system"]
    content: str

class KickoffRequest(BaseModel):
    thread_id: str
    run_id: str
    messages: List[IncomingMessage]

def to_langchain_messages(messages: List[IncomingMessage]):
    converted = []
    for msg in messages:
        if msg.role == "user":
            converted.append(HumanMessage(content=msg.content))
        elif msg.role == "assistant":
            converted.append(AIMessage(content=msg.content))
        elif msg.role == "system":
            converted.append(SystemMessage(content=msg.content))
    return converted

def ndjson(event: dict) -> str:
    return json.dumps(event) + "\n"

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/kickoff")
async def kickoff(request: KickoffRequest):
    langchain_messages = to_langchain_messages(request.messages)
    message_id = str(uuid.uuid4())

    async def stream() -> AsyncGenerator[str, None]:
        try:
            yield ndjson({"type": "text_start", "message_id": message_id})
            pending_tool_name: Optional[str] = None
            pending_tool_args: Optional[dict] = None
            async for event in graph.astream_events({"messages": langchain_messages}, version="v1"):
                kind = event["event"]
                if kind == "on_chat_model_stream":
                    chunk = event["data"]["chunk"]
                    if chunk.content:
                        yield ndjson({"type": "text_delta", "message_id": message_id, "content": chunk.content})
                elif kind == "on_tool_start":
                    pending_tool_name = event["name"]
                    pending_tool_args = event["data"].get("input")
                elif kind == "on_tool_end":
                    output: ToolMessage = event["data"]["output"]
                    result = output.content if hasattr(output, "content") else output
                    tool_call_id: Optional[str] = None
                    try:
                        parsed = json.loads(result)
                        tool_call_id = parsed.get("tool_call_id")
                    except Exception:
                        pass
                    if pending_tool_name and tool_call_id:
                        yield ndjson({"type": "tool_call_start", "tool_call_id": tool_call_id, "tool_name": pending_tool_name})
                        if pending_tool_args:
                            yield ndjson({"type": "tool_call_args", "tool_call_id": tool_call_id, "tool_name": pending_tool_name, "args": pending_tool_args})
                        yield ndjson({"type": "tool_call_end", "tool_call_id": tool_call_id, "tool_name": pending_tool_name})
                        yield ndjson({"type": "tool_result", "tool_call_id": tool_call_id, "tool_name": pending_tool_name, "result": result})
                    pending_tool_name = None
                    pending_tool_args = None
            yield ndjson({"type": "text_end", "message_id": message_id})
            yield ndjson({"type": "done"})
        except Exception as e:
            yield ndjson({"type": "error", "message": str(e)})
    return StreamingResponse(stream(), media_type="application/x-ndjson")

def run():
    port = int(os.getenv("PORT", "8000"))
    host = os.getenv("HOST", "0.0.0.0")
    uvicorn.run(app, host=host, port=port)

if __name__ == "__main__":
    run()
