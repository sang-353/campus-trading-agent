"""商品发布 Workflow — 5 步流水线：分析 → 补全 → 草稿 → 确认 → 发布"""
import json
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage

from src.graph.state import AgentState
from src.graph.llm import get_llm
from src.tools.vision import analyze_image
from src.tools.goods import search_similar_goods, get_categories, publish_goods
from src.graph.utils import _get_recent_user_messages, _get_last_user_message
import logging

logger = logging.getLogger(__name__)

PUBLISH_PROMPT = """你是校园淘淘平台的商品发布助手。根据以下信息生成商品发布草稿。
要求：
- name: 简洁标题，突出品牌/型号/成色
- desc: 详细描述（成色、使用情况、配件、购买时间等）
- remark: 备注（交易方式偏好、看货时间等）
- price: 建议价格（参考同类商品，数字类型）
- category_name: 从可用分类中选择最匹配的
- exchange_addr: 默认"校内"

只返回 JSON，不要其他文字：
```json
{"name": "...", "desc": "...", "remark": "...", "price": 0, "category_name": "...", "exchange_addr": "...", "purpose": "..."}
```"""


# ─── 节点 ───────────────────────────────────────────────

async def analyze_images_node(state: AgentState) -> dict:
    """Step 1: 图片分析。有图片则调多模态 LLM，无图片跳过。"""
    images = state.get("publish_images", [])
    if not images:
        return {}

    logger.info("开始图片分析, count=%d", len(images))

    results = []
    for img in images:
        result = await analyze_image.ainvoke({"image_base64": img})
        results.append(result)
    logger.info("图片分析完成, 识别结果: %s", [{k: v for k, v in r.items() if v} for r in results])

    return {"publish_analysis": {"images": results}}


async def search_reference_node(state: AgentState) -> dict:
    """Step 2: 查分类 + 搜同类商品作为参考。"""
    logger.info("开始查询分类和同类商品参考")

    categories = await get_categories.ainvoke({})
    keyword = _get_last_user_message(state)
    similar = await search_similar_goods.ainvoke({"keyword": keyword[:80]})
    logger.info("分类数=%d, 同类商品参考数=%d", len(categories), len(similar))

    prev = state.get("publish_analysis") or {}
    prev["categories"] = categories
    prev["similar_goods"] = similar[:5]
    return {"publish_analysis": prev}


def generate_draft_node(state: AgentState) -> dict:
    """Step 3: LLM 综合所有信息生成/更新发布草稿。"""
    logger.info("开始生成发布草稿")
    llm = get_llm(streaming=False)
    analysis = state.get("publish_analysis", {})

    user_msg = _get_recent_user_messages(state, limit=3)
    existing_draft = state.get("publish_draft", {})
    is_modify = state.get("publish_action") == "modify"

    if is_modify:
        # 修改模式：基于已有草稿 + 用户反馈来更新
        feedback = state.get("publish_user_feedback", "")
        prompt = (
            f"{PUBLISH_PROMPT}\n\n"
            f"## 当前草稿\n{json.dumps(existing_draft, ensure_ascii=False, indent=2)}\n\n"
            f"## 用户修改意见\n{feedback}\n\n"
            f"## 完整对话历史（参考）\n{user_msg}\n\n"
            f"请在当前草稿基础上，根据用户的修改意见更新字段。"
            f"未被提到的字段保持不变。只返回完整 JSON。\n\n"
            f"## 可用分类\n{json.dumps(analysis.get('categories', []), ensure_ascii=False, indent=2)}\n\n"
            f"## 同类参考\n{json.dumps(analysis.get('similar_goods', []), ensure_ascii=False, indent=2)}"
        )
    else:
        # 首次生成模式
        prompt = (
            f"{PUBLISH_PROMPT}\n\n"
            f"## 注意\n以下用户描述可能含有多轮对话历史，"
            f"请综合**所有相关消息**提取商品信息来生成草稿。\n\n"
            f"## 用户描述\n{user_msg}\n\n"
            f"## 图片分析\n{json.dumps(analysis.get('images', []), ensure_ascii=False, indent=2)}\n\n"
            f"## 可用分类\n{json.dumps(analysis.get('categories', []), ensure_ascii=False, indent=2)}\n\n"
            f"## 同类参考\n{json.dumps(analysis.get('similar_goods', []), ensure_ascii=False, indent=2)}"
        )

    resp = llm.invoke([HumanMessage(content=prompt)])
    content = resp.content.strip()
    for marker in ("```json", "```"):
        if marker in content:
            content = content.split(marker, 1)[1].split("```", 1)[0].strip()
            break

    try:
        draft = json.loads(content)
    except json.JSONDecodeError:
        logger.error("草稿 JSON 解析失败。LLM 原始输出前200字: %s", content[:200])
        draft = existing_draft if is_modify else {
            "name": "", "desc": "", "remark": "", "price": 0,
            "category_name": "", "exchange_addr": "校内", "purpose": "",
        }

    logger.info("草稿生成完成: name=%s price=%s", draft.get("name"), draft.get("price"))
    preview = (
        f"📋 **商品发布草稿**\n\n"
        f"**标题**：{draft.get('name', '')}\n"
        f"**分类**：{draft.get('category_name', '')}\n"
        f"**价格**：¥{draft.get('price', 0)}\n"
        f"**描述**：{draft.get('desc', '')}\n"
        f"**交易地点**：{draft.get('exchange_addr', '')}\n"
        f"**用途**：{draft.get('purpose', '')}\n"
        f"**备注**：{draft.get('remark', '')}"
    )

    return {
        "publish_draft": draft,
        "messages": [AIMessage(content=preview)],
        "publish_action": "",  # 重置 action
    }


def confirm_node(state: AgentState) -> dict:
    """Step 4: 暂停等待用户确认/修改/取消。"""
    draft = state.get("publish_draft", {})
    logger.info("发布草稿等待用户确认")

    user_decision = interrupt({
        "type": "confirm_draft",
        "draft": draft,
    })

    if not isinstance(user_decision, dict):
        return {"publish_confirmed": False}

    # ── 三路分发 ──
    action = user_decision.get("action", "confirm")

    if action == "modify":
        # 用户通过 /chat 补充了信息 → 记录反馈，循环回 generate_draft
        feedback = user_decision.get("feedback", "")
        new_images = user_decision.get("new_images", [])
        logger.info("用户修改草稿, feedback=%s", feedback[:80])
        result = {
            "publish_action": "modify",
            "publish_user_feedback": feedback,
        }
        if new_images:
            result["publish_images"] = new_images
        return result

    if action == "confirm":
        confirmed = user_decision.get("confirmed", False)
        logger.info("用户确认结果: confirmed=%s modified_fields=%s",
                     confirmed, user_decision.get("modified_fields", {}))
        if confirmed and user_decision.get("modified_fields"):
            draft.update(user_decision["modified_fields"])
        return {
            "publish_confirmed": confirmed,
            "publish_draft": draft,
        }

    # action == "cancel" 或未知
    return {"publish_confirmed": False}


async def execute_publish_node(state: AgentState) -> dict:
    """Step 5: 调 Java 接口完成发布。"""
    logger.info("开始执行商品发布")
    draft = state["publish_draft"]
    user_id = state["user_id"]

    result = await publish_goods.ainvoke({
        "user_id": user_id,
        "name": draft.get("name", ""),
        "desc": draft.get("desc", ""),
        "remark": draft.get("remark", ""),
        "price": float(draft.get("price", 0)),
        "purpose": draft.get("purpose", ""),
        "exchange_addr": draft.get("exchange_addr", "校内"),
        "img_urls": [],
        "type": "sell",
        "category_name": draft.get("category_name", ""),
    })

    goods_id = result.get("goodsId") if isinstance(result, dict) else None
    logger.info("商品发布完成 goodsId=%s", goods_id)
    msg = f"✅ 商品已成功发布！商品ID：{goods_id}" if goods_id else "✅ 商品已成功发布！"

    return {
        "messages": [AIMessage(content=msg)],
        "final_response": msg,
        "publish_images": [],
        "publish_analysis": {},
        "publish_draft": {},
        "publish_confirmed": False,
        "publish_action": "",
        "publish_user_feedback": "",
    }


def cancel_publish_node(state: AgentState) -> dict:
    logger.info("用户取消发布")
    msg = "已取消发布。如需重新发布，请再次描述商品。"
    return {
        "messages": [AIMessage(content=msg)],
        "final_response": msg,
        "publish_images": [],
        "publish_analysis": {},
        "publish_draft": {},
        "publish_confirmed": False,
        "publish_action": "",
        "publish_user_feedback": "",
    }


def route_after_confirm(state: AgentState) -> str:
    """确认节点后的路由：modify → 重新生成草稿，confirm → 发布，cancel → 取消。"""
    action = state.get("publish_action", "")
    if action == "modify":
        # 如果有新上传的图片，先回到 analyze_images 分析
        if state.get("publish_images"):
            return "analyze_images"
        # 无新图片，只刷新参考数据（同类商品 + 分类）
        return "search_reference"
    if state.get("publish_confirmed"):
        return "execute_publish"
    return "cancel_publish"


# ─── 构建子图 ───────────────────────────────────────────

def build_publish_workflow() -> StateGraph:
    wf = StateGraph(AgentState)

    wf.add_node("analyze_images", analyze_images_node)
    wf.add_node("search_reference", search_reference_node)
    wf.add_node("generate_draft", generate_draft_node)
    wf.add_node("confirm", confirm_node)
    wf.add_node("execute_publish", execute_publish_node)
    wf.add_node("cancel_publish", cancel_publish_node)

    wf.add_edge(START, "analyze_images")
    wf.add_edge("analyze_images", "search_reference")
    wf.add_edge("search_reference", "generate_draft")
    wf.add_edge("generate_draft", "confirm")
    wf.add_conditional_edges("confirm", route_after_confirm, {
        "analyze_images": "analyze_images",
        "search_reference": "search_reference",
        "execute_publish": "execute_publish",
        "cancel_publish": "cancel_publish",
    })
    wf.add_edge("execute_publish", END)
    wf.add_edge("cancel_publish", END)

    return wf


publish_workflow = build_publish_workflow()
