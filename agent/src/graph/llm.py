from langchain_openai import ChatOpenAI
from src.config import settings


def get_llm(streaming: bool = True) -> ChatOpenAI:
    return ChatOpenAI(
        model=settings.llm_model,
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
        temperature=0.7,
        streaming=streaming,
    )
