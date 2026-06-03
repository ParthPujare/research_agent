import json
from abc import ABC, abstractmethod

from google import genai
from google.genai import types as genai_types
from openai import AsyncOpenAI
from pydantic import BaseModel

from research_agent.config import settings


class LLM(ABC):
    @abstractmethod
    async def generate(self, prompt: str, system: str | None = None) -> str: ...

    async def generate_structured(self, prompt: str, model: type[BaseModel], system: str | None = None) -> BaseModel:
        raw = await self.generate(prompt, system)
        cleaned = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        return model.model_validate_json(cleaned)


class GeminiLLM(LLM):
    def __init__(self):
        self.client = genai.Client(api_key=settings.gemini_api_key)
        self.model = settings.gemini_model

    async def generate(self, prompt: str, system: str | None = None) -> str:
        config = None
        if system:
            config = genai_types.GenerateContentConfig(system_instruction=system)
        response = await self.client.aio.models.generate_content(
            model=self.model,
            contents=prompt,
            config=config,
        )
        return response.text


class OpenAICompatibleLLM(LLM):
    def __init__(self):
        self.client = AsyncOpenAI(
            base_url=settings.openai_api_base,
            api_key=settings.openai_api_key,
        )
        self.model = settings.openai_model

    async def generate(self, prompt: str, system: str | None = None) -> str:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        extra = {}
        if settings.reasoning_effort:
            extra["reasoning_effort"] = settings.reasoning_effort
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            extra_body=extra if extra else None,
        )
        return response.choices[0].message.content or ""


def get_llm() -> LLM:
    if settings.llm_provider == "gemini":
        return GeminiLLM()
    return OpenAICompatibleLLM()
