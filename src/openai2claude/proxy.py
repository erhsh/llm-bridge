"""OpenAI API 客户端代理"""
import json
import os
from typing import AsyncIterator, Optional, Dict, Any
import httpx
from openai import AsyncOpenAI

from .models import OpenAIRequest, OpenAIResponse


class OpenAIProxy:
    """OpenAI API 代理客户端"""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
    ):
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.base_url = base_url or os.environ.get("OPENAI_BASE_URL")
        self._client: Optional[AsyncOpenAI] = None

    @property
    def client(self) -> AsyncOpenAI:
        """懒加载 OpenAI 客户端"""
        if self._client is None:
            kwargs = {"api_key": self.api_key}
            if self.base_url:
                kwargs["base_url"] = self.base_url
            self._client = AsyncOpenAI(**kwargs)
        return self._client

    async def create_chat_completion(
        self,
        request: OpenAIRequest,
    ) -> OpenAIResponse:
        """非流式调用 OpenAI API"""
        params = request.model_dump(exclude_none=True, mode="json", by_alias=True)
        params.pop("stream", None)  # 移除 stream 参数

        response = await self.client.chat.completions.create(**params)
        return OpenAIResponse.model_validate(response.model_dump())

    async def create_chat_completion_stream(
        self,
        request: OpenAIRequest,
    ) -> AsyncIterator[Dict[str, Any]]:
        """流式调用 OpenAI API"""
        params = request.model_dump(exclude_none=True, mode="json", by_alias=True)
        params["stream"] = True

        stream = await self.client.chat.completions.create(**params)
        async for chunk in stream:
            yield chunk.model_dump()

    async def close(self):
        """关闭客户端"""
        if self._client:
            await self._client.close()
            self._client = None


class OpenAIHTTPProxy:
    """直接使用 HTTP 调用 OpenAI API（备用方案）"""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
    ):
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.base_url = base_url or os.environ.get("OPENAI_BASE_URL", "https://api.openai.com")

    async def create_chat_completion(
        self,
        request: OpenAIRequest,
    ) -> OpenAIResponse:
        """非流式调用 OpenAI API"""
        url = f"{self.base_url}/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        params = request.model_dump(exclude_none=True, mode="json", by_alias=True)
        params.pop("stream", None)

        async with httpx.AsyncClient() as client:
            response = await client.post(url, headers=headers, json=params)
            response.raise_for_status()
            return OpenAIResponse.model_validate(response.json())

    async def create_chat_completion_stream(
        self,
        request: OpenAIRequest,
    ) -> AsyncIterator[str]:
        """流式调用 OpenAI API，返回 SSE 格式"""
        url = f"{self.base_url}/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        params = request.model_dump(exclude_none=True, mode="json", by_alias=True)
        params["stream"] = True

        async with httpx.AsyncClient() as client:
            async with client.stream("POST", url, headers=headers, json=params) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if line.startswith("data: ") and line != "data: [DONE]":
                        yield line[6:]  # 去掉 "data: " 前缀