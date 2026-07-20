"""Java Backend HTTP 客户端 — 统一封装 Internal API 调用"""
import httpx
from src.config import settings

# Mock 模式开关：Java Backend 未启动时设为 True，返回模拟数据
MOCK_MODE = True


_client: httpx.AsyncClient | None = None


def get_client() -> httpx.AsyncClient:
    if _client is None:
        raise RuntimeError("HTTP Client 未初始化")
    return _client


async def startup_client():
    global _client
    if MOCK_MODE:
        return
    _client = httpx.AsyncClient(
        timeout=10.0,
        headers={
            "X-Internal-Secret": settings.internal_secret,
            "Content-Type": "application/json",
        },
    )


async def shutdown_client():
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None


def _build_url(path: str) -> str:
    return f"{settings.java_backend_url}{settings.java_context_path}{path}"


async def internal_get(path: str, params: dict | None = None) -> dict:
    """GET Internal API，返回 Result.data 字段"""
    if MOCK_MODE:
        return _mock_get(path, params)
    client = get_client()
    resp = await client.get(_build_url(path), params=params)
    resp.raise_for_status()
    result = resp.json()
    if result.get("code") != 200:
        raise RuntimeError(f"Java API 错误 [{path}]: {result.get('msg')}")
    return result.get("data", {})


async def internal_post(path: str, body: dict) -> dict:
    """POST Internal API，返回 Result.data 字段"""
    if MOCK_MODE:
        return _mock_post(path, body)
    client = get_client()
    resp = await client.post(_build_url(path), json=body)
    resp.raise_for_status()
    result = resp.json()
    if result.get("code") != 200:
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
        return {"records": [], "total": 0}

    if "/internal/user" in path:
        return {"records": [], "total": 0}

    return {}


def _mock_post(path: str, body: dict) -> dict:
    if "/internal/goods" in path:
        return {
            "goodsId": 9999,
            "goodsName": body.get("name", ""),
        }
    return {}
