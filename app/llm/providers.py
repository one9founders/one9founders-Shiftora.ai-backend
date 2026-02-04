from abc import ABC, abstractmethod
from enum import Enum
from typing import Dict, List

from app.config import settings


class LLMProvider(str, Enum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    AZURE_OPENAI = "azure_openai"


class BaseLLM(ABC):

    @abstractmethod
    async def complete(
        self,
        prompt: str,
        system_prompt: str = None,
        temperature: float = 0.7,
        max_tokens: int = 1000,
        response_format: str = "text",
    ) -> str:
        pass

    @abstractmethod
    async def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 1000,
        tools: List[Dict] = None,
    ) -> Dict:
        pass

    @abstractmethod
    async def embed(self, text: str) -> List[float]:
        pass


class OpenAILLM(BaseLLM):

    def __init__(self, api_key: str = None, model: str = "gpt-4-turbo-preview"):
        import openai

        self.client = openai.AsyncOpenAI(api_key=api_key or settings.OPENAI_API_KEY)
        self.model = model

    async def complete(
        self,
        prompt: str,
        system_prompt: str = None,
        temperature: float = 0.7,
        max_tokens: int = 1000,
        response_format: str = "text",
    ) -> str:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        kwargs = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        if response_format == "json":
            kwargs["response_format"] = {"type": "json_object"}

        response = await self.client.chat.completions.create(**kwargs)
        return response.choices[0].message.content

    async def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 1000,
        tools: List[Dict] = None,
    ) -> Dict:
        kwargs = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if tools:
            kwargs["tools"] = tools

        response = await self.client.chat.completions.create(**kwargs)
        choice = response.choices[0]

        return {
            "content": choice.message.content,
            "tool_calls": choice.message.tool_calls,
            "finish_reason": choice.finish_reason,
            "usage": {
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
            },
        }

    async def embed(self, text: str) -> List[float]:
        response = await self.client.embeddings.create(model="text-embedding-ada-002", input=text)
        return response.data[0].embedding


class AnthropicLLM(BaseLLM):

    def __init__(self, api_key: str = None, model: str = "claude-3-opus-20240229"):
        import anthropic

        self.client = anthropic.AsyncAnthropic(api_key=api_key or settings.ANTHROPIC_API_KEY)
        self.model = model

    async def complete(
        self,
        prompt: str,
        system_prompt: str = None,
        temperature: float = 0.7,
        max_tokens: int = 1000,
        response_format: str = "text",
    ) -> str:
        kwargs = {
            "model": self.model,
            "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": prompt}],
        }
        if system_prompt:
            kwargs["system"] = system_prompt

        response = await self.client.messages.create(**kwargs)
        return response.content[0].text

    async def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 1000,
        tools: List[Dict] = None,
    ) -> Dict:
        kwargs = {
            "model": self.model,
            "max_tokens": max_tokens,
            "messages": messages,
        }

        response = await self.client.messages.create(**kwargs)

        return {
            "content": response.content[0].text if response.content else None,
            "tool_calls": None,
            "finish_reason": response.stop_reason,
            "usage": {
                "prompt_tokens": response.usage.input_tokens,
                "completion_tokens": response.usage.output_tokens,
            },
        }

    async def embed(self, text: str) -> List[float]:
        raise NotImplementedError("Anthropic does not provide embedding models")


def get_llm(provider: LLMProvider = LLMProvider.OPENAI, **kwargs) -> BaseLLM:
    if provider == LLMProvider.OPENAI:
        return OpenAILLM(**kwargs)
    elif provider == LLMProvider.ANTHROPIC:
        return AnthropicLLM(**kwargs)
    else:
        raise ValueError(f"Unknown provider: {provider}")
