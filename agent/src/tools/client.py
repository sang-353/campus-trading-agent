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
    logger.debug("GET %s response keys: %s, data type: %s", path, list(result.keys()), type(result.get("data")).__name__)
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
            "total": 3,
            "pages": 1,
            "list": [
                {"id": 1001, "name": "MacBook Pro 2022 M2 8G", "remark": "九成新，配件齐全", "price": 5500, "imgUrl": "", "publishTime": "2026-07-20", "publisherName": "张三", "publisherId": "user_001"},
                {"id": 1002, "name": "MacBook Air 2024 M3 8G", "remark": "几乎全新", "price": 6800, "imgUrl": "", "publishTime": "2026-07-21", "publisherName": "李四", "publisherId": "user_002"},
                {"id": 1003, "name": "ThinkPad X1 Carbon", "remark": "正常使用痕迹", "price": 4200, "imgUrl": "", "publishTime": "2026-07-19", "publisherName": "王五", "publisherId": "user_003"},
            ],
        }

    if "/internal/recommend" in path:
        return {
            "total": 3,
            "pages": 1,
            "list": [
                {"id": 2001, "name": "二手自行车 26寸", "remark": "八成新，好骑", "price": 180, "imgUrl": "", "publishTime": "2026-07-15", "publisherName": "赵六", "publisherId": "user_006"},
                {"id": 2002, "name": "台灯 LED 护眼", "remark": "几乎全新", "price": 35, "imgUrl": "", "publishTime": "2026-07-17", "publisherName": "孙七", "publisherId": "user_007"},
                {"id": 2003, "name": "经济学原理 曼昆 第8版", "remark": "有少量笔记", "price": 25, "imgUrl": "", "publishTime": "2026-07-14", "publisherName": "周八", "publisherId": "user_008"},
            ],
        }

    if "/internal/user" in path:
        if "favorites" in path:
            return {
                "total": 2,
                "pages": 1,
                "list": [
                    {"id": 1001, "name": "MacBook Pro 2022 M2 8G", "remark": "九成新", "price": 5500, "imgUrl": "", "publishTime": "2026-07-20", "publisherName": "张三", "publisherId": "user_001"},
                    {"id": 2001, "name": "二手自行车 26寸", "remark": "八成新", "price": 180, "imgUrl": "", "publishTime": "2026-07-18", "publisherName": "赵六", "publisherId": "user_006"},
                ],
            }
        if "trades" in path:
            return {
                "total": 2,
                "list": [
                    {"tradeId": 5001, "goodsId": 1001, "tradePrice": 2800, "tradePlace": "图书馆", "tradeTime": "2026-07-15", "role": "seller", "counterpartyId": "user_002", "counterpartyName": "李四", "goodsName": "iPad Air 4 64G", "imgUrl": ""},
                    {"tradeId": 5002, "goodsId": 2001, "tradePrice": 150, "tradePlace": "食堂", "tradeTime": "2026-07-10", "role": "buyer", "counterpartyId": "user_005", "counterpartyName": "钱七", "goodsName": "罗技鼠标 MX Master 3", "imgUrl": ""},
                ],
            }
        if "info" in path:
            return {
                "userId": "mock_user_001",
                "userName": "校园小淘",
                "avatar": "",
                "creditScore": 95,
                "creditStar": 4.5,
                "status": "正常",
            }
        # /internal/user/goods
        return {
            "total": 3,
            "pages": 1,
            "list": [
                {"id": 3001, "name": "iPhone 14 Pro 256G", "remark": "九成新，带原装充电器", "price": 4800, "imgUrl": "", "publishTime": "2026-07-20", "publisherName": "校园小淘", "publisherId": "mock_user_001", "goodsStatus": "在售"},
                {"id": 3002, "name": "宿舍用小冰箱", "remark": "用了半年", "price": 200, "imgUrl": "", "publishTime": "2026-07-18", "publisherName": "校园小淘", "publisherId": "mock_user_001", "goodsStatus": "在售"},
                {"id": 3003, "name": "高等数学 同济第七版", "remark": "有笔记", "price": 15, "imgUrl": "", "publishTime": "2026-07-12", "publisherName": "校园小淘", "publisherId": "mock_user_001", "goodsStatus": "已售"},
            ],
        }

    return {}


def _mock_post(path: str, body: dict) -> dict:
    if "/internal/goods" in path:
        return {
            "goodsId": 9999,
            "goodsName": body.get("name", ""),
        }
    return {}
