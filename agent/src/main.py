"""Campus Trading Agent — FastAPI 入口"""

import json
import sys
import uuid
from pathlib import Path

from contextlib import asynccontextmanager
import logging

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

logger = logging.getLogger(__name__)


from fastapi import FastAPI, Header
from fastapi.middleware.cors import CORSMiddleware
from langchain_core.messages import HumanMessage
from langgraph.types import Command
from sse_starlette.sse import EventSourceResponse
from pydantic import BaseModel
from src.graph import compiled_graph
from src.config import settings
from src.config import setup_logging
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


async def _sse_event_generator(astream_iter, config: dict, thread_id: str):
    """通用的 SSE 事件生成器：消费 astream，产出 data/interrupt/error 事件。"""
    try:
        async for event in astream_iter:
            for node_name, update in event.items():
                if "messages" in update:
                    msg = update["messages"][-1]
                    content = msg.content if hasattr(msg, "content") else str(msg)
                    if content:
                        yield {"data": content}
    except Exception as e:
        logger.error("SSE 流异常 session=%s: %s", thread_id, e, exc_info=True)
        yield {"event": "error", "data": str(e)}

    # 执行完毕后检查是否有新 interrupt
    state = compiled_graph.get_state(config)
    if state and state.interrupts:
        logger.info("触发 interrupt session=%s count=%d", thread_id, len(state.interrupts))
        for entry in state.interrupts:
            yield {
                "event": "interrupt",
                "data": json.dumps(entry.value, ensure_ascii=False),
            }


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动
    setup_logging()
    logger.info("Agent 服务启动中...")
    await startup_client()

    logger.info("Agent 服务准备就绪")
    yield

    # 关闭
    logger.info("Agent 服务正在关闭...")
    await shutdown_client()
    logger.info("Agent 服务已关闭")

app = FastAPI(title="Campus Trading Agent", version="0.1.0", lifespan=lifespan,)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


async def _resume_chat(thread_id: str, message: str, images: list[str], config: dict):
    """在 interrupt 期间，用户通过 /chat 发送新消息 → 作为 modify 恢复。"""
    resume_data = {
        "action": "modify",
        "feedback": message,
    }

    command = Command(
        resume=resume_data,
        update={
            "messages": [HumanMessage(content=message)],
            "publish_images": images or [],
        },
    )

    async def event_generator():
        async for event in _sse_event_generator(
            compiled_graph.astream(command, config=config, stream_mode="updates"),
            config, thread_id,
        ):
            yield event

    return EventSourceResponse(event_generator())


@app.post("/chat")
async def chat(req: ChatRequest, authorization: str | None = Header(None)):
    user_id = await verify_token(authorization)
    thread_id = req.session_id or str(uuid.uuid4())
    logger.info("收到 chat 请求 session=%s user=%s msg_len=%d", thread_id, user_id, len(req.message))

    config = {"configurable": {"thread_id": thread_id}}

    # 检测未决 interrupt
    existing_state = compiled_graph.get_state(config)
    if existing_state and existing_state.interrupts:
        logger.info("检测到未决 interrupt，以 modify 模式 resume")
        return await _resume_chat(thread_id, req.message, req.images, config)

    initial_state = {
        "session_id": thread_id,
        "user_id": user_id,
        "messages": [HumanMessage(content=req.message)],
        "publish_images": req.images or [],
        "final_response": "",
    }

    async def event_generator():
        async for event in _sse_event_generator(
            compiled_graph.astream(initial_state, config=config, stream_mode="updates"),
            config, thread_id,
        ):
            yield event

    return EventSourceResponse(event_generator())


@app.post("/confirm")
async def confirm(req: ConfirmRequest):
    """用户通过 ConfirmCard 确认/拒绝/修改发布草稿。"""
    thread_id = req.session_id
    logger.info("收到 confirm 请求 session=%s confirmed=%s", thread_id, req.confirmed)
    config = {"configurable": {"thread_id": thread_id}}

    resume_data = {
        "confirmed": req.confirmed,
        "modified_fields": req.modified_fields or {},
    }

    async def event_generator():
        async for event in _sse_event_generator(
            compiled_graph.astream(Command(resume=resume_data), config=config, stream_mode="updates"),
            config, thread_id,
        ):
            yield event

    return EventSourceResponse(event_generator())


if __name__ == "__main__":
    setup_logging()
    import uvicorn
    uvicorn.run(app, host=settings.host, port=settings.port)
