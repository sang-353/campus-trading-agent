"""用户相关 Tool：我的商品、收藏、交易记录、用户信息"""
from langchain_core.tools import tool
from src.tools.client import internal_get
import logging

logger = logging.getLogger(__name__)


@tool
async def get_my_goods(user_id: str) -> list[dict]:
    """查询当前用户发布的商品列表。

    Args:
        user_id: 用户ID
    """
    data = await internal_get("/internal/user/goods", params={"userId": user_id})
    if isinstance(data, dict) and "records" in data:
        logger.info("查询用户商品 user=%s, 返回 %d 条", user_id, len(data["records"]))
        return data["records"]
    return data if isinstance(data, list) else []


@tool
async def get_my_favorites(user_id: str) -> list[dict]:
    """查询当前用户的收藏商品列表。

    Args:
        user_id: 用户ID
    """
    data = await internal_get("/internal/user/favorites", params={"userId": user_id})
    if isinstance(data, dict) and "records" in data:
        logger.info("查询收藏 user=%s, 返回 %d 条", user_id, len(data["records"]))
        return data["records"]
    return data if isinstance(data, list) else []


@tool
async def get_my_trades(user_id: str) -> list[dict]:
    """查询当前用户的交易记录（买入/卖出）。

    Args:
        user_id: 用户ID
    """
    data = await internal_get("/internal/user/trades", params={"userId": user_id})
    if isinstance(data, dict) and "records" in data:
        logger.info("查询交易记录 user=%s, 返回 %d 条", user_id, len(data["records"]))
        return data["records"]
    return data if isinstance(data, list) else []


@tool
async def get_user_info(user_id: str) -> dict:
    """查询用户基本信息（昵称、信誉分、认证状态等）。

    Args:
        user_id: 用户ID
    """
    data = await internal_get("/internal/user/info", params={"userId": user_id})
    logger.info("查询用户信息 user=%s", user_id)
    return data if isinstance(data, dict) else {}
