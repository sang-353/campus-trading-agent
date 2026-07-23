"""Intent Router — LLM 四分类：publish / search / assist / chat"""
from langchain_core.messages import SystemMessage, HumanMessage
from src.graph.state import AgentState
from src.graph.llm import get_llm
import logging

logger = logging.getLogger(__name__)


ROUTER_PROMPT = """你是校园淘淘平台的意图路由器。根据用户消息输出意图标签（只输出一个词）：

- publish: 发布/出售/卖东西/展示物品
- search: 搜索/查找/浏览/买东西
- assist: 规则咨询/查个人数据（收藏、订单、交易）/寻求帮助
- chat: 闲聊/问候/其他

示例：
"卖一台 MacBook，九成新" → publish
"有没有二手自行车" → search
"怎么退款" → assist
"你好" → chat"""


def route_intent(state: AgentState) -> dict:
    """分析用户消息，返回意图分类。"""
    llm = get_llm(streaming=False)
    msg = str(state["messages"][-1].content)

    resp = llm.invoke([
        SystemMessage(content=ROUTER_PROMPT),
        HumanMessage(content=msg),
    ])
    intent = resp.content.strip().lower()

    valid = {"publish", "search", "assist", "chat"}
    result = intent if intent in valid else "chat"
    logger.info("意图路由: %s → %s", msg[:50], result)
    return {"intent": result}


def select_workflow(state: AgentState) -> str:
    """根据 intent 路由到对应 Workflow。"""
    intent = state.get("intent", "chat")
    logger.debug("工作流选择: intent=%s", intent)
    if intent == "publish":
        return "publish_workflow"
    if intent == "search":
        return "search_workflow"
    if intent == "assist":
        return "assist_workflow"
    return "reply"

# TODO: 不同 workflow 之间，前一个 workflow 的专用状态字段（publish_*, search_*）
# 仍残留在 state 中。后续可在 main_graph 中添加意图切换清理节点，统一重置冗余字段。
