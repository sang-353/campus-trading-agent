"""商品搜索 Workflow — 4 步流水线：提取条件 → 多策略搜索 → 合并去重 → 重排序"""
import json
from langgraph.graph import StateGraph, START, END
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage

from src.graph.state import AgentState
from src.graph.llm import get_llm
from src.tools.goods import search_similar_goods
from src.tools.goods import get_categories
from src.graph.utils import _get_recent_user_messages
import logging

logger = logging.getLogger(__name__)

SEARCH_CRITERIA_PROMPT = """你是校园淘淘的商品搜索助手。从用户消息中提取搜索条件，返回 JSON：

{
  "keyword": "核心搜索词（必填）",
  "category": "期望分类名称，未知填 null",
  "min_price": 最低价格数字，未知填 null,
  "max_price": 最高价格数字，未知填 null,
  "condition": "期望成色，未知填 null",
  "sort_by": "排序方式（price_asc/price_desc/time），默认 price_asc"
}

只返回 JSON，不要其他文字。"""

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
    """Step 1: LLM 从用户消息提取结构化搜索条件，支持渐进细化。"""
    logger.info("开始提取搜索条件")
    llm = get_llm(streaming=False)

    existing = state.get("search_criteria", {})
    user_msg = _get_recent_user_messages(state, limit=5)

    # ── 构造 Prompt ──
    def _build_prompt(base_criteria: dict) -> str:
        has_existing = bool(base_criteria)
        return (
            f"{SEARCH_CRITERIA_PROMPT}\n\n"
            f"## 已有搜索条件\n"
            f"{json.dumps(base_criteria, ensure_ascii=False) if has_existing else '（无 — 全新搜索）'}\n\n"
            f"## 规则\n"
            f"- 已有条件为空 → 这是全新搜索，从用户消息从头提取\n"
            f"- 已有条件非空 → 用户在细化之前的搜索，将新条件与已有条件合并（新值覆盖旧值）\n"
            f"- 用户说\"200以内\"→ 设置 max_price:200，保持 keyword 不变\n"
            f"- 用户说\"九成新\"→ 设置 condition:\"九成新\"，保持其他字段不变\n"
            f"- 用户切换搜索目标（如从耳机换成手机）→ keyword 变化，其他字段全部清空为 null\n"
        )

    resp = llm.invoke([
        SystemMessage(content=_build_prompt(existing)),
        HumanMessage(content=user_msg),
    ])

    new_criteria = _extract_json(resp.content.strip())
    if new_criteria is None or not isinstance(new_criteria, dict):
        logger.warning("搜索条件 JSON 提取失败，使用已有条件")
        return {"search_criteria": existing} if existing else {
            "search_criteria": {
                "keyword": user_msg[:80], "category": None,
                "min_price": None, "max_price": None,
                "condition": None, "sort_by": "price_asc",
            }
        }

    new_keyword = new_criteria.get("keyword")

    # ── keyword 变了 → 用空已有条件重新请求，消除 LLM 的历史污染 ──
    if new_keyword and existing and new_keyword != existing.get("keyword"):
        logger.info("搜索目标切换: %s → %s，清空已有条件重新提取", existing.get("keyword"), new_keyword)
        resp2 = llm.invoke([
            SystemMessage(content=_build_prompt({})),
            HumanMessage(content=user_msg),
        ])
        retry = _extract_json(resp2.content.strip())
        if retry and isinstance(retry, dict):
            new_criteria = retry
            new_keyword = new_criteria.get("keyword")

    # ── 合并 ──
    if new_keyword and new_keyword != existing.get("keyword"):
        merged = {}  # 搜索目标变了，丢弃旧条件
    else:
        merged = dict(existing)  # 同目标细化，保留旧条件

    for k, v in new_criteria.items():
        if v is not None:
            merged[k] = v

    logger.info("搜索条件: %s", {k: v for k, v in merged.items() if v})
    return {"search_criteria": merged}


async def multi_search_node(state: AgentState) -> dict:
    """Step 2: 关键词搜索 + 推荐补充。"""
    logger.info("开始多策略搜索")
    criteria = state.get("search_criteria", {})
    keyword = criteria.get("keyword", "")
    category = criteria.get("category")
    min_price = criteria.get("min_price")
    max_price = criteria.get("max_price")

    # 将 LLM 提取的分类名称映射为分类 ID
    category_id: int | None = None
    if category and isinstance(category, str):
        logger.info("开始分类映射: %s", category)
        categories = await get_categories.ainvoke({})
        for cat in (categories if isinstance(categories, list) else []):
            if str(cat.get("categoryName", "")).strip() == category.strip():
                category_id = cat.get("categoryId")
                logger.info("分类映射: %s → id=%s", category, category_id)
                break
        if category_id is None:
            logger.warning("未找到匹配的分类: %s", category)

    # 主搜索：关键词 + 过滤条件
    search_result = await search_similar_goods.ainvoke({
        "keyword": keyword,
        "category_id": category_id,
        "min_price": min_price,
        "max_price": max_price,
    })
    if not isinstance(search_result, list):
        search_result = []

    all_results = list(search_result)

    logger.info("搜索完成, 原始结果数=%d", len(all_results))

    return {
        "search_results": all_results,
    }


def merge_dedup_node(state: AgentState) -> dict:
    """Step 3: 按 goodsId 去重，同名商品保留价格更低的。"""
    logger.info("开始合并去重")
    results = state.get("search_results", [])
    if not results:
        logger.info("无搜索结果，返回空")
        return {
            "search_results": [],
            "messages": [AIMessage(content="😔 没有找到匹配的商品，试试换个关键词或放宽条件？")],
        }

    # 诊断：输出第一条 item 的字段名，用于发现 Java API 实际返回的键名
    if results:
        logger.debug("merge_dedup 首条 item 键: %s", list(results[0].keys())[:10])

    # 按 goodsId 分组，同名取最低价
    by_id: dict[int, dict] = {}
    for item in results:
        # 兼容多种字段名：id (Java) / goodsId (camelCase) / goods_id (snake_case)
        gid = item.get("id") or item.get("goodsId") or item.get("goods_id")
        if gid is None:
            continue
        if gid not in by_id or item.get("price", float("inf")) < by_id[gid].get("price", float("inf")):
            by_id[gid] = item

    deduped = list(by_id.values())

    # 无结果时直接返回
    if not deduped:
        logger.info("去重后无结果")
        return {
            "search_results": [],
            "messages": [AIMessage(content="😔 没有找到匹配的商品，试试换个关键词或放宽条件？")],
        }
    logger.info("去重完成: 去重前=%d 去重后=%d", len(results), len(deduped))
    return {"search_results": deduped}



def rerank_node(state: AgentState) -> dict:
    """Step 4: LLM 重排序 + 生成推荐理由。"""
    results = state.get("search_results", [])
    logger.info("开始 LLM 重排序, 商品数=%d", len(results))
    if not results:
        logger.info("无商品，跳过重排序")
        return {
            "messages": [AIMessage(content="😔 没有找到匹配的商品，试试换个关键词或放宽条件？")],
        }

    llm = get_llm(streaming=False)

    # 使用结构化的搜索条件 + 最近用户消息作为排序意图
    criteria = state.get("search_criteria", {})
    intent_parts = []
    if criteria.get("keyword"):
        intent_parts.append(f"搜索: {criteria['keyword']}")
    if criteria.get("condition"):
        intent_parts.append(f"成色: {criteria['condition']}")
    has_min = criteria.get("min_price") is not None
    has_max = criteria.get("max_price") is not None
    if has_min or has_max:
        lo = criteria.get("min_price", "")
        hi = criteria.get("max_price", "")
        intent_parts.append(f"价格范围: {lo}-{hi}")
    intent_str = "; ".join(intent_parts) if intent_parts else _get_recent_user_messages(state, limit=3)[:200]

    # 精简传给 LLM 的数据，只保留关键字段
    slim_results = []
    for r in results:
        slim_results.append({
            # Java Internal API 返回字段: id, name, remark, price, imgUrl, publishTime, publisherName, publisherId
            "id": r.get("id") or r.get("goodsId") or r.get("goods_id"),
            "name": r.get("name") or r.get("goodsName") or r.get("goods_name", ""),
            "price": r.get("price", 0),
            "remark": (r.get("remark") or r.get("desc") or "")[:100],
            "publisherName": r.get("publisherName", ""),
            "publishTime": r.get("publishTime", ""),
        })

    prompt = RERANK_PROMPT.format(
        intent=intent_str,
        results=json.dumps(slim_results, ensure_ascii=False, indent=2),
    )

    resp = llm.invoke([HumanMessage(content=prompt)])
    reranked = _extract_json(resp.content.strip())

    if reranked is None or not isinstance(reranked, list):
        logger.warning("重排序 JSON 提取失败，使用原始顺序")
        reranked = slim_results
        for r in reranked:
            r.setdefault("reason", "")

    # 格式化输出
    lines = [f"🔍 为你找到 {len(reranked)} 件商品：\n"]
    for i, item in enumerate(reranked, 1):
        name = item.get("name") or item.get("goodsName") or item.get("goods_name", "未知商品")
        price = item.get("price", 0)
        reason = item.get("reason", "")
        gid = item.get("id") or item.get("goodsId") or item.get("goods_id", "")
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
