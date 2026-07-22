from langchain_core.messages import HumanMessage
from src.graph.state import AgentState

def _get_user_messages(state: AgentState) -> str:
    """提取对话中所有用户消息，拼接为完整描述。"""
    user_messages = [
        str(m.content) for m in state["messages"]
        if isinstance(m, HumanMessage)
    ]
    return "\n".join(user_messages)