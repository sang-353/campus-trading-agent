"""商品发布 Workflow — 5 步流水线：分析 → 补全 → 草稿 → 确认 → 发布"""
import json
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage

from src.graph.state import AgentState
from src.graph.llm import get_llm
from src.tools.vision import analyze_image
from src.tools.goods import search_similar_goods, get_categories, publish_goods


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

def _get_user_messages(state: AgentState) -> str:
    """提取对话中所有用户消息，拼接为完整描述。"""
    user_messages = [
        str(m.content) for m in state["messages"]
        if isinstance(m, HumanMessage)
    ]
    return "\n".join(user_messages)

# ─── 节点 ───────────────────────────────────────────────

async def analyze_images_node(state: AgentState) -> dict:
    """Step 1: 图片分析。有图片则调多模态 LLM，无图片跳过。"""
    images = state.get("publish_images", [])
    if not images:
        return {}

    results = []
    for img in images:
        result = await analyze_image.ainvoke({"image_base64": img})
        results.append(result)

    return {"publish_analysis": {"images": results}}


async def search_reference_node(state: AgentState) -> dict:
    """Step 2: 查分类 + 搜同类商品作为参考。"""
    # 提取所有用户消息，拼成完整描述
    user_msg = _get_user_messages(state)

    categories = await get_categories.ainvoke({})
    similar = await search_similar_goods.ainvoke({"keyword": user_msg[:80]})

    prev = state.get("publish_analysis") or {}
    prev["categories"] = categories
    prev["similar_goods"] = similar[:5]
    return {"publish_analysis": prev}


def generate_draft_node(state: AgentState) -> dict:
    """Step 3: LLM 综合所有信息生成发布草稿。"""
    llm = get_llm(streaming=False)
    analysis = state.get("publish_analysis", {})

    # 提取所有用户消息
    user_msg = _get_user_messages(state)

    prompt = (
        f"{PUBLISH_PROMPT}\n\n"
        f"## 用户描述\n{user_msg}\n\n"
        f"## 图片分析\n{json.dumps(analysis.get('images', []), ensure_ascii=False, indent=2)}\n\n"
        f"## 可用分类\n{json.dumps(analysis.get('categories', []), ensure_ascii=False, indent=2)}\n\n"
        f"## 同类参考\n{json.dumps(analysis.get('similar_goods', []), ensure_ascii=False, indent=2)}"
    )

    resp = llm.invoke([HumanMessage(content=prompt)])
    content = resp.content.strip()
    # 提取 JSON
    for marker in ("```json", "```"):
        if marker in content:
            content = content.split(marker, 1)[1].split("```", 1)[0].strip()
            break

    try:
        draft = json.loads(content)
    except json.JSONDecodeError:
        print("JSON 解析失败，返回空草稿。内容：", content)
        draft = {
            "name": "", "desc": "", "remark": "", "price": 0,
            "category_name": "", "exchange_addr": "校内", "purpose": "",
        }

    # 发送草稿预览消息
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
    }


def confirm_node(state: AgentState) -> dict:
    """Step 4: 暂停等待用户确认，支持字段修改。"""
    draft = state.get("publish_draft", {})

    user_decision = interrupt({
        "type": "confirm_draft",
        "draft": draft,
    })

    if isinstance(user_decision, dict):
        confirmed = user_decision.get("confirmed", False)
        if confirmed and user_decision.get("modified_fields"):
            draft.update(user_decision["modified_fields"])
        return {"publish_confirmed": confirmed, "publish_draft": draft}

    return {"publish_confirmed": False}


async def execute_publish_node(state: AgentState) -> dict:
    """Step 5: 调 Java 接口完成发布。"""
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
    msg = f"✅ 商品已成功发布！商品ID：{goods_id}" if goods_id else "✅ 商品已成功发布！"

    return {"messages": [AIMessage(content=msg)], "final_response": msg}


def cancel_publish_node(state: AgentState) -> dict:
    msg = "已取消发布。如需重新发布，请再次描述商品。"
    return {"messages": [AIMessage(content=msg)], "final_response": msg}


def route_after_confirm(state: AgentState) -> str:
    return "execute_publish" if state.get("publish_confirmed") else "cancel_publish"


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
        "execute_publish": "execute_publish",
        "cancel_publish": "cancel_publish",
    })
    wf.add_edge("execute_publish", END)
    wf.add_edge("cancel_publish", END)

    return wf


publish_workflow = build_publish_workflow()
