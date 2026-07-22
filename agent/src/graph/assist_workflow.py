"""助手 Workflow — 规则咨询 + 用户数据查询"""
import json
from langgraph.graph import StateGraph, START, END
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage

from src.graph.state import AgentState
from src.graph.llm import get_llm
from src.tools.user import get_my_goods, get_my_favorites, get_my_trades, get_user_info
from src.graph.utils import _get_user_messages, _get_last_user_message
import logging

logger = logging.getLogger(__name__)

# ─── 平台规则摘要（嵌入 System Prompt）───────────────────

RULES_SUMMARY = """你是校园淘淘平台的智能助手，请根据以下规则回答用户问题：

## 平台核心规则

1. **实名认证**：发布商品和发起交易前必须完成实名认证，未认证用户只能浏览。
2. **违规商品**：禁止发布烟酒、药品、处方药、违禁品、虚拟物品（游戏账号/课程码等）、活体动物、食品（无许可证）。
3. **商品信息**：商品描述必须真实准确，禁止盗用他人图片或虚假描述，发现将下架并扣信誉分。
4. **价格规范**：商品定价不得明显偏离市场均价（超过 200% 或低于 20% 将被标记）。
5. **交易流程**：站内沟通 → 约定线下看货/面交 → 双方确认成交 → 互相评价。平台不代收款项。
6. **退款规定**：二手商品原则上不支持无理由退货。若商品与描述严重不符，可提交申诉由平台仲裁。
7. **纠纷处理**：交易纠纷双方先自行协商，协商不成可申请平台介入。平台依据聊天记录和商品描述仲裁。
8. **评价规则**：交易完成后双方互评（1-5 星 + 文字），评价不可修改或删除，恶意差评可申诉。
9. **账号安全**：禁止共享账号或将账号借给他人发布商品，违规将冻结账号。
10. **发布限制**：每位用户每日最多发布 5 件商品，每周最多 20 件。
11. **联系方式**：建议通过站内私信沟通，避免过早透露手机号/微信号，谨防诈骗。
12. **面交安全**：建议在校园内公共区域（如图书馆、食堂、教学楼大厅）面交，避免偏僻地点。
13. **收藏功能**：可收藏感兴趣的商品，收藏后商品降价或下架时会收到通知。
14. **搜索技巧**：支持按关键词、分类、价格区间筛选商品，默认按价格从低到高排列。
15. **预购模式**：如想收某件商品但平台上没有，可发布"预购"信息，卖家看到后可联系。
16. **信誉分**：每位用户有信誉分（满分 100），违规行为扣分，低于 60 分限制发布和交易。
17. **商品下架**：已售出或不再出售的商品请及时下架，避免无效信息干扰其他用户。

## 个人数据查询

如需查询个人数据（我的商品、收藏、交易记录、个人信息），告诉用户你正在帮他查询，然后等待数据返回。

请根据以上规则，用简洁友好的中文回答用户问题。若问题超出以上范围，诚实告知并建议联系平台客服。"""

CLASSIFY_PROMPT = """根据用户消息判断问题类型，只输出一个词：

- rule: 咨询平台规则、交易流程、操作指南、功能说明
- data: 查询个人数据（我的商品、收藏、交易记录、账户信息）
- mixed: 同时涉及规则咨询和数据查询

示例：
"怎么退款" → rule
"我发布了哪些商品" → data
"我收藏的东西降价了吗" → data
"怎么退货？我的那个 MacBook 交易怎么办" → mixed"""

TOOL_SELECTION_PROMPT = """根据用户消息选择需要调用的工具，只输出一个词：

- goods: 查询用户发布的商品
- favorites: 查询用户收藏的商品
- trades: 查询用户交易记录
- info: 查询用户基本信息

示例：
"我发了哪些东西" → goods
"我的收藏" → favorites
"我买过什么" → trades
"我的信誉分多少" → info"""


# ─── 节点 ───────────────────────────────────────────────

def classify_assist_node(state: AgentState) -> dict:
    """LLM 分类用户意图：rule / data / mixed。"""
    logger.info("开始助手意图分类")
    llm = get_llm(streaming=False)
    user_msg = str(state["messages"][-1].content)

    resp = llm.invoke([
        SystemMessage(content=CLASSIFY_PROMPT),
        HumanMessage(content=user_msg),
    ])
    topic = resp.content.strip().lower()
    logger.info("助手分类: "%s" → %s", user_msg[:50], topic)
    if topic not in ("rule", "data", "mixed"):
        topic = "rule"

    return {"assist_topic": topic}


async def execute_assist_node(state: AgentState) -> dict:
    """根据分类执行：规则咨询走 LLM，数据查询走 Tool。"""
    topic = state.get("assist_topic", "rule")
    logger.info("执行助手操作, topic=%s", topic)
    user_id = state["user_id"]
    user_msg = _get_last_user_message(state)

    if topic == "rule":
        # 纯规则咨询：LLM 直接基于规则摘要回答
        logger.info("规则咨询，直接 LLM 回答")
        llm = get_llm()
        messages = [
            SystemMessage(content=RULES_SUMMARY),
            HumanMessage(content=user_msg),
        ]
        response = llm.invoke(messages)
        return {
            "messages": [response],
            "final_response": str(response.content),
        }

    # data 或 mixed：先判断需要哪个 Tool
    logger.info("数据查询/混合模式，选择工具")
    llm_no_stream = get_llm(streaming=False)
    tool_resp = llm_no_stream.invoke([
        SystemMessage(content=TOOL_SELECTION_PROMPT),
        HumanMessage(content=user_msg),
    ])
    tool_choice = tool_resp.content.strip().lower()

    logger.info("工具选择: %s", tool_choice)

    if tool_choice == "favorites":
        logger.info("查询收藏列表 user=%s", user_id)
        data = await get_my_favorites.ainvoke({"user_id": user_id})
        data_label = "收藏的商品"
    elif tool_choice == "trades":
        logger.info("查询交易记录 user=%s", user_id)
        data = await get_my_trades.ainvoke({"user_id": user_id})
        data_label = "交易记录"
    elif tool_choice == "info":
        logger.info("查询用户信息 user=%s", user_id)
        data = await get_user_info.ainvoke({"user_id": user_id})
        data_label = "账户信息"
    else:
        logger.info("查询商品列表 user=%s", user_id)
        data = await get_my_goods.ainvoke({"user_id": user_id})
        data_label = "发布的商品"

    # LLM 格式化回复
    llm = get_llm()
    base_prompt = RULES_SUMMARY if topic == "mixed" else ""
    format_prompt = (
        f"{base_prompt}\n\n"
        f"用户查询了{data_label}，数据如下：\n"
        f"{json.dumps(data, ensure_ascii=False, indent=2)}\n\n"
        f"请用友好简洁的中文展示这些信息。如果是 mixed 类型，同时结合规则回答用户的问题。"
    )

    response = llm.invoke([
        SystemMessage(content=format_prompt),
        HumanMessage(content=user_msg),
    ])
    return {
        "messages": [response],
        "final_response": str(response.content),
    }


# ─── 构建子图 ───────────────────────────────────────────

def build_assist_workflow() -> StateGraph:
    wf = StateGraph(AgentState)

    wf.add_node("classify_assist", classify_assist_node)
    wf.add_node("execute_assist", execute_assist_node)

    wf.add_edge(START, "classify_assist")
    wf.add_edge("classify_assist", "execute_assist")
    wf.add_edge("execute_assist", END)

    return wf


assist_workflow = build_assist_workflow()
