from typing import TypedDict, Annotated,NotRequired
from langgraph.graph.message import add_messages
from langchain_core.messages import BaseMessage


class AgentState(TypedDict):
    # 会话
    session_id: str
    user_id: str
    messages: Annotated[list[BaseMessage], add_messages]
    final_response: str

    # 意图路由
    intent: NotRequired[str]

    # 发布流程
    publish_images: NotRequired[list[str]]
    publish_analysis: NotRequired[dict]
    publish_draft: NotRequired[dict]
    publish_confirmed: NotRequired[bool]
    publish_action: NotRequired[str]         # modify / confirm / cancel
    publish_user_feedback: NotRequired[str]  # 用户补充的反馈文本

    # 搜索流程
    search_criteria: NotRequired[dict]
    search_results: NotRequired[list[dict]]
    search_reranked: NotRequired[list[dict]]

    # 助手流程
    assist_topic: NotRequired[str]
