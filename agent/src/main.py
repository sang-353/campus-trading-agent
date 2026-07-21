"""Campus Trading Agent — FastAPI 入口"""

import json
import sys
import uuid
from pathlib import Path

from contextlib import asynccontextmanager

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi import FastAPI, Header
from fastapi.middleware.cors import CORSMiddleware
from langchain_core.messages import HumanMessage
from langgraph.types import Command
from sse_starlette.sse import EventSourceResponse
from pydantic import BaseModel
from src.graph import compiled_graph
from src.config import settings
from src.tools.client import startup_client, shutdown_client

class ChatRequest(BaseModel):
    message: str
    images: list[str] = []
    session_id: str | None = None


class ConfirmRequest(BaseModel):
    session_id: str
    confirmed: bool
    modified_fields: dict | None = None


async def verify_token(authorization: str | None) -> str:
    if not authorization:
        return "anonymous"
    return "mock_user_001"

@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动
    await startup_client()

    yield

    # 关闭
    await shutdown_client()

app = FastAPI(title="Campus Trading Agent", version="0.1.0", lifespan=lifespan,)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/chat")
async def chat(req: ChatRequest, authorization: str | None = Header(None)):
    user_id = await verify_token(authorization)
    thread_id = req.session_id or str(uuid.uuid4())

    initial_state = {
        "session_id": thread_id,
        "user_id": user_id,
        "messages": [HumanMessage(content=req.message)],
        "publish_images": req.images or [],
        "final_response": "",
    }

    config = {"configurable": {"thread_id": thread_id}}

    async def event_generator():
        try:
            async for event in compiled_graph.astream(
                initial_state,
                config=config,
                stream_mode="updates",
            ):
                # event 格式: {node_name: state_update}
                for node_name, update in event.items():
                    if "messages" in update:
                        for msg in update["messages"]:
                            content = msg.content if hasattr(msg, "content") else str(msg)
                            if content:
                                yield {"data": content}
        except Exception as e:
            yield {"event": "error", "data": str(e)}

        # 检查是否有 interrupt（确认草稿等待中）
        state = compiled_graph.get_state(config)
        if state and state.interrupts:
            for entry in state.interrupts:
                yield {
                    "event": "interrupt",
                    "data": json.dumps(entry.value, ensure_ascii=False),
                }

    return EventSourceResponse(event_generator())


@app.post("/confirm")
async def confirm(req: ConfirmRequest):
    """用户确认或拒绝发布草稿。"""
    thread_id = req.session_id
    config = {"configurable": {"thread_id": thread_id}}

    resume_data = {
        "confirmed": req.confirmed,
        "modified_fields": req.modified_fields or {},
    }

    async def event_generator():
        try:
            async for event in compiled_graph.astream(
                Command(resume=resume_data),
                config=config,
                stream_mode="updates",
            ):
                for node_name, update in event.items():
                    if "messages" in update:
                        for msg in update["messages"]:
                            content = msg.content if hasattr(msg, "content") else str(msg)
                            if content:
                                yield {"data": content}
        except Exception as e:
            yield {"event": "error", "data": str(e)}

    return EventSourceResponse(event_generator())


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.host, port=settings.port)
