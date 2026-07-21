from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from langchain_core.messages import SystemMessage, AIMessage

from src.graph.state import AgentState
from src.graph.llm import get_llm
from src.graph.router import route_intent, select_workflow
from src.graph.publish_workflow import publish_workflow

SYSTEM_PROMPT = """你是校园淘淘（Campus Trading）的智能助手。
当前你可以帮助用户发布二手商品——直接描述你要卖什么即可。
搜索商品、规则咨询等功能正在开发中，暂时无法使用。
请用中文友好地回复用户。"""


def reply_node(state: AgentState) -> dict:
    """通用聊天回复，兜底节点。"""
    intent = state.get("intent", "chat")

    # 未实现的能力边界提示
    if intent == "search":
        return {"messages": [AIMessage(content=
            "🔍 商品搜索功能正在开发中，暂时无法使用。\n\n"
            "你可以先发布商品，或关注后续更新～有其他需要帮忙的吗？"
        )]}
    if intent == "assist":
        return {"messages": [AIMessage(content=
            "📋 帮助与咨询功能正在开发中，暂时无法使用。\n\n"
            "目前你可以直接描述商品来发布，或聊聊天～"
        )]}

    llm = get_llm()
    messages = [SystemMessage(content=SYSTEM_PROMPT)] + state["messages"]
    response = llm.invoke(messages)
    return {"messages": [response]}


# ─── 主图 ───────────────────────────────────────────────

memory = MemorySaver()

main_graph = StateGraph(AgentState)

main_graph.add_node("route_intent", route_intent)
main_graph.add_node("publish_workflow", publish_workflow.compile())
main_graph.add_node("reply", reply_node)

main_graph.add_edge(START, "route_intent")
main_graph.add_conditional_edges("route_intent", select_workflow, {
    "publish_workflow": "publish_workflow",
    "reply": "reply",
})
main_graph.add_edge("publish_workflow", END)
main_graph.add_edge("reply", END)

compiled_graph = main_graph.compile(checkpointer=memory)
