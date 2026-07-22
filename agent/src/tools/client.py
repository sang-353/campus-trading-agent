"""Java Backend HTTP 客户端 — 统一封装 Internal API 调用"""
import httpx
from src.config import settings
import logging

logger = logging.getLogger(__name__)

# Mock 模式开关：Java Backend 未启动时设为 True，返回模拟数据
MOCK_MODE = False


_client: httpx.AsyncClient | None = None


def get_client() -> httpx.AsyncClient:
    if _client is None:
        raise RuntimeError("HTTP Client 未初始化")
    return _client


async def startup_client():
    global _client
    if MOCK_MODE:
        logger.info("Mock 模式已启用，跳过 HTTP Client 初始化")
        return
    _client = httpx.AsyncClient(
        timeout=10.0,
        headers={
            "X-Internal-Secret": settings.internal_secret,
            "Content-Type": "application/json",
        },
    )
    logger.info("HTTP Client 初始化完成, base_url=%s", settings.java_backend_url)


async def shutdown_client():
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None
    logger.info("HTTP Client 已关闭")


def _build_url(path: str) -> str:
    return f"{settings.java_backend_url}{settings.java_context_path}{path}"


async def internal_get(path: str, params: dict | None = None) -> dict:
    """GET Internal API，返回 Result.data 字段"""
    if MOCK_MODE:
        logger.debug("Mock GET %s params=%s", path, params)
        return _mock_get(path, params)
    client = get_client()
    logger.debug("GET %s params=%s", path, params)
    resp = await client.get(_build_url(path), params=params)
    logger.info("GET %s → %d", path, resp.status_code)
    resp.raise_for_status()
    result = resp.json()
    if result.get("code") != 200:
        logger.error("Java API 返回错误 [%s]: code=%s msg=%s", path, result.get("code"), result.get("msg"))
        raise RuntimeError(f"Java API 错误 [{path}]: {result.get('msg')}")
    return result.get("data", {})


async def internal_post(path: str, body: dict) -> dict:
    """POST Internal API，返回 Result.data 字段"""
    if MOCK_MODE:
        logger.debug("Mock POST %s body_keys=%s", path, list(body.keys()))
        return _mock_post(path, body)
    client = get_client()
    logger.debug("POST %s", path)
    resp = await client.post(_build_url(path), json=body)
    logger.info("POST %s → %d", path, resp.status_code)
    resp.raise_for_status()
    result = resp.json()
    if result.get("code") != 200:
        logger.error("Java API 返回错误 [%s]: code=%s msg=%s", path, result.get("code"), result.get("msg"))
        raise RuntimeError(f"Java API 错误 [{path}]: {result.get('msg')}")
    return result.get("data", {})


# ─── Mock 数据 ───────────────────────────────────────────

def _mock_get(path: str, params: dict | None = None) -> dict | list:
    if "/internal/categories" in path:
        return [
            {"categoryId": 1, "categoryName": "学习用品", "sort": 1},
            {"categoryId": 2, "categoryName": "娱乐用品", "sort": 2},
            {"categoryId": 3, "categoryName": "宿舍用品", "sort": 3},
            {"categoryId": 4, "categoryName": "电子产品", "sort": 4},
            {"categoryId": 5, "categoryName": "预售", "sort": 5},
        ]

    if "/internal/goods/search" in path:
        return {
            "records": [
                {"goodsId": 1001, "goodsName": "MacBook Pro 2022 M2 8G", "price": 5500, "categoryName": "学习用品"},
                {"goodsId": 1002, "goodsName": "MacBook Air 2024 M3 8G", "price": 6800, "categoryName": "学习用品"},
                {"goodsId": 1003, "goodsName": "ThinkPad X1 Carbon", "price": 4200, "categoryName": "学习用品"},
            ],
            "total": 3,
        }

    if "/internal/recommend" in path:
        return {
            "records": [
                {"goodsId": 2001, "goodsName": "二手自行车 26寸", "price": 180, "categoryName": "娱乐用品"},
                {"goodsId": 2002, "goodsName": "台灯 LED 护眼", "price": 35, "categoryName": "宿舍用品"},
                {"goodsId": 2003, "goodsName": "经济学原理 曼昆 第8版", "price": 25, "categoryName": "学习用品"},
            ],
            "total": 3,
        }

    if "/internal/user" in path:
        if "favorites" in path:
            return {
                "records": [
                    {"goodsId": 1001, "goodsName": "MacBook Pro 2022 M2 8G", "price": 5500, "categoryName": "学习用品", "status": "在售"},
                    {"goodsId": 2001, "goodsName": "二手自行车 26寸", "price": 180, "categoryName": "娱乐用品", "status": "在售"},
                ],
                "total": 2,
            }
        if "trades" in path:
            return {
                "records": [
                    {"tradeId": 5001, "goodsName": "iPad Air 4 64G", "price": 2800, "type": "sell", "status": "已完成", "tradeTime": "2026-07-15"},
                    {"tradeId": 5002, "goodsName": "罗技鼠标 MX Master 3", "price": 150, "type": "buy", "status": "已完成", "tradeTime": "2026-07-10"},
                ],
                "total": 2,
            }
        if "info" in path:
            return {
                "userId": "mock_user_001",
                "nickname": "校园小淘",
                "creditScore": 95,
                "verified": True,
                "goodsCount": 5,
                "tradeCount": 12,
            }
        # /internal/user/goods
        return {
            "records": [
                {"goodsId": 3001, "goodsName": "iPhone 14 Pro 256G", "price": 4800, "categoryName": "电子产品", "status": "在售", "createTime": "2026-07-20"},
                {"goodsId": 3002, "goodsName": "宿舍用小冰箱", "price": 200, "categoryName": "宿舍用品", "status": "在售", "createTime": "2026-07-18"},
                {"goodsId": 3003, "goodsName": "高等数学 同济第七版", "price": 15, "categoryName": "学习用品", "status": "已售", "createTime": "2026-07-12"},
            ],
            "total": 3,
        }

    return {}


def _mock_post(path: str, body: dict) -> dict:
    if "/internal/goods" in path:
        return {
            "goodsId": 9999,
            "goodsName": body.get("name", ""),
        }
    return {}
