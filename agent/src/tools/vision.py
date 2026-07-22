"""图片分析 Tool — 多模态 LLM 提取商品特征，预留 Mock 降级"""
import json
from langchain_core.tools import tool
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from src.config import settings
import logging

logger = logging.getLogger(__name__)


VISION_SYSTEM_PROMPT = """你是一个商品图片分析助手。分析商品图片，提取以下信息并返回 JSON：

{
  "category": "商品品类（电子产品 / 学习用品 / 宿舍用品 / 娱乐用品 / 服装鞋帽 / 其他）",
  "brand": "品牌名称",
  "model": "具体型号",
  "condition": "成色（全新 / 九成新 / 八成新 / 有明显使用痕迹）",
  "accessories": "配件信息",
  "specs": "规格参数（尺寸、颜色、容量等）"
}

无法确定的字段设为空字符串。只返回 JSON，不要其他文字。"""

_vision_llm: ChatOpenAI | None = None
_vision_llm_initialized: bool = False

def _get_vision_llm() -> ChatOpenAI | None:
    global _vision_llm, _vision_llm_initialized
    if _vision_llm_initialized:
        return _vision_llm
    if not settings.vision_api_key:
        return None
    _vision_llm = ChatOpenAI(
        model=settings.vision_model,
        api_key=settings.vision_api_key,
        base_url=settings.vision_base_url or settings.llm_base_url,
        temperature=0.3,
        streaming=False,
    )
    _vision_llm_initialized = True
    return _vision_llm


@tool
async def analyze_image(image_base64: str) -> dict:
    """分析商品图片，提取品类、品牌、型号、成色等信息。

    Args:
        image_base64: 图片的 base64 编码字符串
    """
    vision_llm = _get_vision_llm()

    if vision_llm is None:
        logger.info("Vision LLM 未配置 (vision_api_key 为空)，使用 Mock 降级")
        return {
            "category": "", "brand": "", "model": "",
            "condition": "", "accessories": "", "specs": "",
            "_mock": True,
        }

    messages = [
        SystemMessage(content=VISION_SYSTEM_PROMPT),
        HumanMessage(content=[
            {"type": "text", "text": "请分析这张商品图片"},
            {"type": "image_url", "image_url": {
                "url": f"data:image/jpeg;base64,{image_base64}"
            }},
        ]),
    ]

    response = await vision_llm.ainvoke(messages)
    content = response.content.strip()
    if content.startswith("```"):
        content = content.split("\n", 1)[1].rsplit("```", 1)[0].strip()
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        logger.warning("Vision LLM 返回非 JSON 内容，返回原始文本。前100字: %s", content[:100])
        return {"_raw": content}
