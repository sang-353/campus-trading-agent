from langchain_core.messages import HumanMessage
from src.graph.state import AgentState

# 保留用于调试和向后兼容，新代码优先使用 _get_recent_user_messages
def _get_user_messages(state: AgentState) -> str:
    """提取对话中所有用户消息，拼接为完整描述。"""
    user_messages = [
        str(m.content) for m in state["messages"]
        if isinstance(m, HumanMessage)
    ]
    return "\n".join(user_messages)

def _get_last_user_message(state: AgentState) -> str:
    """提取最后一条用户消息（当前轮次的输入），不包含历史。"""
    user_msgs = [m for m in state["messages"] if isinstance(m, HumanMessage)]
    return str(user_msgs[-1].content) if user_msgs else ""


def _get_recent_user_messages(state: AgentState, limit: int = 5) -> str:
    """提取最近 N 条用户消息，避免上下文过长。"""
    user_msgs = [m for m in state["messages"] if isinstance(m, HumanMessage)]
    recent = user_msgs[-limit:] if len(user_msgs) > limit else user_msgs
    return "\n".join(str(m.content) for m in recent)
