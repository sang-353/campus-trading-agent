"""商品相关 Tool：搜索同类商品、获取分类、发布商品"""
from langchain_core.tools import tool
from src.tools.client import internal_get, internal_post
import logging

logger = logging.getLogger(__name__)


@tool
async def search_similar_goods(
    keyword: str = "",
    category_id: int | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
) -> list[dict]:
    """搜索相似商品用于价格参考和信息补全。传空 keyword 时将不查询，返回空列表。。

    Args:
        keyword: 搜索关键词（必填，空字符串返回空列表）
        category_id: 分类ID（可选）
        min_price: 最低价格（可选）
        max_price: 最高价格（可选）
    """
    if not keyword.strip():
        return []

    params: dict = {"keyword": keyword, "page": 1, "size": 10}
    if category_id is not None:
        params["categoryId"] = category_id
    if min_price is not None:
        params["minPrice"] = min_price
    if max_price is not None:
        params["maxPrice"] = max_price

    data = await internal_get("/internal/goods/search", params=params)
    if isinstance(data, dict) and "records" in data:
        logger.info("搜索商品 keyword=%s, 返回 %d 条", keyword, len(data["records"]))
        return data["records"]
    logger.info("搜索商品 keyword=%s, 返回 %d 条", keyword, len(data) if isinstance(data, list) else 0)
    return data if isinstance(data, list) else []


@tool
async def get_categories() -> list[dict]:
    """获取平台全部商品分类列表。"""
    data = await internal_get("/internal/categories")
    logger.info("获取分类列表, 返回 %d 个", len(data) if isinstance(data, list) else 0)
    return data if isinstance(data, list) else []


@tool
async def publish_goods(
    user_id: str,
    name: str,
    desc: str,
    remark: str,
    price: float,
    purpose: str,
    exchange_addr: str,
    img_urls: list[str],
    type: str = "sell",
    category_name: str = "",
    draft_id: str | None = None,
) -> dict:
    """发布商品到校园淘淘平台。

    Args:
        user_id: 发布者用户ID
        name: 商品名称
        desc: 商品描述
        remark: 备注
        price: 价格
        purpose: 用途
        exchange_addr: 交易地点
        img_urls: 图片URL列表
        type: 商品类型，sell=出售，buy=预购
        category_name: 分类名称
        draft_id: 草稿ID（可选）
    """
    body = {
        "userId": user_id,
        "name": name,
        "desc": desc,
        "remark": remark,
        "price": price,
        "purpose": purpose,
        "exchangeAddr": exchange_addr,
        "imgUrls": img_urls,
        "type": type,
        "categoryName": category_name,
        "draftId": draft_id,
    }
    logger.info("发布商品 name=%s price=%s user=%s", name, price, user_id)
    return await internal_post("/internal/goods", body)