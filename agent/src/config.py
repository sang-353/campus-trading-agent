"""Agent 配置管理"""

from pydantic_settings import BaseSettings
from pathlib import Path
import logging
import sys

class Settings(BaseSettings):
    # 通用LLM（对话 / 路由 / 草稿生成）
    llm_api_key: str = ""
    llm_base_url: str = "https://api.deepseek.com"
    llm_model: str = "deepseek-v4-flash"

    # 多模态 LLM（图片分析，可选，未配置时走 Mock）
    vision_api_key: str = ""
    vision_base_url: str = "https://api.xiaomimimo.com/v1"
    vision_model: str = "mimo-v2.5"

    # Java Backend
    java_backend_url: str = "http://127.0.0.1:8080"
    java_context_path: str = "/api/v1/campus-taotao"
    internal_secret: str = ""

    # Server
    host: str = "0.0.0.0"
    port: int = 8100

    model_config = {"env_file": str(Path(__file__).resolve().parent.parent / ".env"),}


settings = Settings()


def setup_logging(level: int = logging.INFO):
    """统一日志配置，所有模块通过 logging.getLogger(__name__) 获取 logger。"""
    fmt = logging.Formatter(
        fmt="%(asctime)s [%(levelname)-5s] [%(name)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(fmt)
    root = logging.getLogger()
    root.setLevel(level)
    root.handlers.clear()
    root.addHandler(handler)

    # 抑制第三方库 DEBUG 噪音
    for name in ("httpx", "httpcore", "urllib3", "openai", "asyncio"):
        logging.getLogger(name).setLevel(logging.WARNING)
