"""商品搜索 Workflow — 4 步流水线：提取条件 → 多策略搜索 → 合并去重 → 重排序"""
import json
from langgraph.graph import StateGraph, START, END
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage

from src.graph.state import AgentState
from src.graph.llm import get_llm
from src.tools.goods import search_similar_goods
from src.graph.utils import _get_user_messages

SEARCH_CRITERIA_PROMPT = """你是校园淘淘的商品搜索助手。从用户消息中提取结构化搜索条件，返回 JSON：

{
  "keyword": "核心搜索词（必填）",
  "category": "期望分类名称，未知填 null",
  "min_price": 最低价格数字，未知填 null,
  "max_price": 最高价格数字，未知填 null,
  "condition": "期望成色（全新/九成新/八成新/无所谓），未知填 null",
  "sort_by": "排序方式（price_asc/price_desc/time），默认 price_asc"
}

只返回 JSON，不要其他文字：
```json
{...}
```"""

RERANK_PROMPT = """你是校园淘淘的推荐助手。根据用户搜索意图对商品列表排序，并为每件商品生成一句简短推荐理由。

用户搜索意图：{intent}

商品列表（JSON 数组）：
{results}

要求：
1. 按与用户意图的匹配度重新排序
2. 每件商品添加 "reason" 字段，一句话说明推荐原因（如"价格最低"、"同型号成色最好"、"性价比高"）
3. 保留原商品所有字段，仅添加 "reason" 和重新排列顺序

只返回 JSON 数组，不要其他文字：
```json
[...]
```"""


def _extract_json(content: str) -> dict | list | None:
    """从 LLM 输出中提取 JSON 块。"""
    content = content.strip()
    for marker in ("```json", "```"):
        if marker in content:
            content = content.split(marker, 1)[1].split("```", 1)[0].strip()
            break
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        return None


# ─── 节点 ───────────────────────────────────────────────

def extract_criteria_node(state: AgentState) -> dict:
    """Step 1: LLM 从用户消息提取结构化搜索条件。"""
    llm = get_llm(streaming=False)
    user_msg = _get_user_messages(state)

    resp = llm.invoke([
        SystemMessage(content=SEARCH_CRITERIA_PROMPT),
        HumanMessage(content=user_msg),
    ])

    criteria = _extract_json(resp.content.strip())
    if criteria is None or not isinstance(criteria, dict):
        # 降级：直接用原始消息做关键词搜索
        criteria = {
            "keyword": user_msg[:80],
            "category": None,
            "min_price": None,
            "max_price": None,
            "condition": None,
            "sort_by": "price_asc",
        }

    return {"search_criteria": criteria}


async def multi_search_node(state: AgentState) -> dict:
    """Step 2: 关键词搜索 + 推荐补充。"""
    criteria = state.get("search_criteria", {})
    keyword = criteria.get("keyword", "")
    category = criteria.get("category")
    min_price = criteria.get("min_price")
    max_price = criteria.get("max_price")

    # 主搜索：关键词 + 过滤条件
    search_result = await search_similar_goods.ainvoke({
        "keyword": keyword,
        "category_id": category,
        "min_price": min_price,
        "max_price": max_price,
    })
    if not isinstance(search_result, list):
        search_result = []

    all_results = list(search_result)

    return {
        "search_results": all_results,
    }


def merge_dedup_node(state: AgentState) -> dict:
    """Step 3: 按 goodsId 去重，同名商品保留价格更低的。"""
    results = state.get("search_results", [])
    if not results:
        return {"search_results": []}

    # 按 goodsId 分组，同名取最低价
    by_id: dict[int, dict] = {}
    for item in results:
        gid = item.get("goodsId")
        if gid is None:
            continue
        if gid not in by_id or item.get("price", float("inf")) < by_id[gid].get("price", float("inf")):
            by_id[gid] = item

    deduped = list(by_id.values())

    # 无结果时直接返回
    if not deduped:
        return {
            "search_results": [],
            "messages": [AIMessage(content="😔 没有找到匹配的商品，试试换个关键词或放宽条件？")],
        }

    return {"search_results": deduped}


def rerank_node(state: AgentState) -> dict:
    """Step 4: LLM 重排序 + 生成推荐理由。"""
    results = state.get("search_results", [])
    if not results:
        return {}

    llm = get_llm(streaming=False)
    user_msg = _get_user_messages(state)

    # 精简传给 LLM 的数据，只保留关键字段
    slim_results = []
    for r in results:
        slim_results.append({
            "goodsId": r.get("goodsId"),
            "goodsName": r.get("goodsName", ""),
            "price": r.get("price", 0),
            "categoryName": r.get("categoryName", ""),
            "condition": r.get("condition", ""),
            "desc": (r.get("desc", "") or "")[:100],
        })

    prompt = RERANK_PROMPT.format(
        intent=user_msg[:200],
        results=json.dumps(slim_results, ensure_ascii=False, indent=2),
    )

    resp = llm.invoke([HumanMessage(content=prompt)])
    reranked = _extract_json(resp.content.strip())

    if reranked is None or not isinstance(reranked, list):
        reranked = slim_results
        for r in reranked:
            r.setdefault("reason", "")

    # 格式化输出
    lines = [f"🔍 为你找到 {len(reranked)} 件商品：\n"]
    for i, item in enumerate(reranked, 1):
        name = item.get("goodsName", "未知商品")
        price = item.get("price", 0)
        reason = item.get("reason", "")
        gid = item.get("goodsId", "")
        lines.append(
            f"**{i}. {name}**\n"
            f"💰 ¥{price}　|　🆔 #{gid}\n"
            f"{'📌 ' + reason if reason else ''}\n"
        )

    if reranked:
        lines.append("---\n💡 输入商品编号可查看详情，或换个关键词继续搜索～")

    return {
        "search_reranked": reranked,
        "messages": [AIMessage(content="\n".join(lines))],
        "final_response": "\n".join(lines),
    }


# ─── 构建子图 ───────────────────────────────────────────

def build_search_workflow() -> StateGraph:
    wf = StateGraph(AgentState)

    wf.add_node("extract_criteria", extract_criteria_node)
    wf.add_node("multi_search", multi_search_node)
    wf.add_node("merge_dedup", merge_dedup_node)
    wf.add_node("rerank", rerank_node)

    wf.add_edge(START, "extract_criteria")
    wf.add_edge("extract_criteria", "multi_search")
    wf.add_edge("multi_search", "merge_dedup")
    wf.add_edge("merge_dedup", "rerank")
    wf.add_edge("rerank", END)

    return wf


search_workflow = build_search_workflow()
