from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from langchain_core.messages import SystemMessage
import logging

from src.graph.state import AgentState
from src.graph.llm import get_llm
from src.graph.router import route_intent, select_workflow
from src.graph.publish_workflow import publish_workflow
from src.graph.search_workflow import search_workflow
from src.graph.assist_workflow import assist_workflow

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """你是校园淘淘（Campus Trading）的智能助手。
你可以帮助用户：
- 发布二手商品（上传图片或文字描述）
- 搜索和浏览商品（按关键词、分类、价格筛选）
- 查询个人数据（我的商品、收藏、交易记录）
- 咨询平台规则和使用指南
请用中文友好地回复用户。"""


def reply_node(state: AgentState) -> dict:
    """通用聊天回复，兜底节点。"""
    llm = get_llm()
    recent = state["messages"][-10:]  # 只保留最近10条
    messages = [SystemMessage(content=SYSTEM_PROMPT)] + recent
    response = llm.invoke(messages)
    return {"messages": [response]}


# ─── 主图 ───────────────────────────────────────────────

memory = MemorySaver()

main_graph = StateGraph(AgentState)

main_graph.add_node("route_intent", route_intent)
main_graph.add_node("publish_workflow", publish_workflow.compile())
main_graph.add_node("search_workflow", search_workflow.compile())
main_graph.add_node("assist_workflow", assist_workflow.compile())
main_graph.add_node("reply", reply_node)

main_graph.add_edge(START, "route_intent")
main_graph.add_conditional_edges("route_intent", select_workflow, {
    "publish_workflow": "publish_workflow",
    "search_workflow": "search_workflow",
    "assist_workflow": "assist_workflow",
    "reply": "reply",
})
main_graph.add_edge("publish_workflow", END)
main_graph.add_edge("search_workflow", END)
main_graph.add_edge("assist_workflow", END)
main_graph.add_edge("reply", END)

compiled_graph = main_graph.compile(checkpointer=memory)
logger.info("主图编译完成，已注册 5 个节点: route_intent, publish_workflow, search_workflow, assist_workflow, reply")
