"""Claude API 兼容服务 - 将请求转发到 OpenAI 兼容 API"""
import json
import time
import uuid
from typing import AsyncIterator, Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Header, Request
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from .models import ClaudeRequest, ClaudeResponse, OpenAIStreamResponse
from .converter import (
    convert_claude_request_to_openai,
    convert_openai_response_to_claude,
    convert_openai_stream_to_claude,
    format_sse,
    format_sse_done,
    StreamChunk,
)
from .proxy import OpenAIProxy


# 全局代理客户端
proxy: Optional[OpenAIProxy] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    global proxy
    proxy = OpenAIProxy()
    yield
    # 清理资源
    if proxy:
        await proxy.close()


app = FastAPI(
    title="Claude to OpenAI API Proxy",
    description="将 Claude API 请求转换为 OpenAI API 请求",
    version="1.0.0",
    lifespan=lifespan,
)

# 添加 CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_api_key(authorization: Optional[str] = Header(None)) -> str:
    """从请求头获取 API Key"""
    if authorization:
        if authorization.startswith("Bearer "):
            return authorization[7:]
        return authorization
    return ""


@app.post("/v1/messages")
async def create_messages(
    request: ClaudeRequest,
    authorization: Optional[str] = Header(None),
    x_api_key: Optional[str] = Header(None, alias="x-api-key"),
):
    """处理 Claude Messages API 请求"""
    # 支持多种认证方式
    api_key = get_api_key(authorization) or x_api_key

    # 使用请求中的 API Key 或默认配置
    client = OpenAIProxy(api_key=api_key) if api_key else proxy

    if not client or not (client.api_key or api_key):
        raise HTTPException(status_code=401, detail="API Key is required")

    # 转换请求格式：Claude -> OpenAI
    openai_request = convert_claude_request_to_openai(request)

    try:
        if request.stream:
            # 流式响应
            return StreamingResponse(
                stream_claude_response(client, openai_request, request.model),
                media_type="text/event-stream",
                headers={
                    "Cache-Control": "no-cache",
                    "Connection": "keep-alive",
                    "X-Accel-Buffering": "no",
                },
            )
        else:
            # 非流式响应
            openai_response = await client.create_chat_completion(openai_request)
            claude_response = convert_openai_response_to_claude(
                openai_response, request.model
            )
            return JSONResponse(content=claude_response.model_dump(exclude_none=True))

    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


async def stream_claude_response(
    client: OpenAIProxy,
    openai_request: "OpenAIRequest",
    model: str,
) -> AsyncIterator[str]:
    """生成 Claude 格式的流式响应"""
    response_id = f"msg_{uuid.uuid4().hex[:24]}"
    created = int(time.time())

    first_chunk_sent = False
    content_block_started = False
    output_tokens = 0

    try:
        # 使用流式 API
        stream = await client.client.chat.completions.create(
            **openai_request.model_dump(exclude_none=True, mode="json", by_alias=True),
            stream=True,
        )

        async for chunk in stream:
            chunk_dict = chunk.model_dump()

            # 发送 message_start（仅第一次）
            if not first_chunk_sent:
                message_start = {
                    "type": "message_start",
                    "message": {
                        "id": response_id,
                        "type": "message",
                        "role": "assistant",
                        "content": [],
                        "model": model,
                        "stop_reason": None,
                        "stop_sequence": None,
                        "usage": {
                            "input_tokens": 0,
                            "output_tokens": 0,
                        },
                    },
                }
                yield format_sse(json.dumps(message_start))
                first_chunk_sent = True

            # 处理内容
            if chunk_dict.get("choices"):
                choice = chunk_dict["choices"][0]
                delta = choice.get("delta", {})

                # 发送 content_block_start（仅第一次有内容时）
                content = delta.get("content")
                if content and not content_block_started:
                    block_start = {
                        "type": "content_block_start",
                        "index": 0,
                        "content_block": {
                            "type": "text",
                            "text": "",
                        },
                    }
                    yield format_sse(json.dumps(block_start))
                    content_block_started = True

                # 发送内容增量
                if content:
                    block_delta = {
                        "type": "content_block_delta",
                        "index": 0,
                        "delta": {
                            "type": "text_delta",
                            "text": content,
                        },
                    }
                    yield format_sse(json.dumps(block_delta))
                    output_tokens += 1

                # 处理结束
                finish_reason = choice.get("finish_reason")
                if finish_reason:
                    # 发送 content_block_stop
                    if content_block_started:
                        block_stop = {
                            "type": "content_block_stop",
                            "index": 0,
                        }
                        yield format_sse(json.dumps(block_stop))

                    # 转换 stop_reason
                    claude_stop_reason = None
                    if finish_reason == "stop":
                        claude_stop_reason = "end_turn"
                    elif finish_reason == "length":
                        claude_stop_reason = "max_tokens"
                    else:
                        claude_stop_reason = finish_reason

                    # 发送 message_delta
                    message_delta = {
                        "type": "message_delta",
                        "delta": {
                            "stop_reason": claude_stop_reason,
                            "stop_sequence": None,
                        },
                        "usage": {
                            "output_tokens": output_tokens,
                        },
                    }
                    yield format_sse(json.dumps(message_delta))

                    # 发送 message_stop
                    message_stop = {
                        "type": "message_stop",
                    }
                    yield format_sse(json.dumps(message_stop))

        # 如果没有正常结束，确保发送结束事件
        if first_chunk_sent:
            if content_block_started:
                block_stop = {
                    "type": "content_block_stop",
                    "index": 0,
                }
                yield format_sse(json.dumps(block_stop))

            message_delta = {
                "type": "message_delta",
                "delta": {
                    "stop_reason": "end_turn",
                    "stop_sequence": None,
                },
                "usage": {
                    "output_tokens": output_tokens,
                },
            }
            yield format_sse(json.dumps(message_delta))

            message_stop = {
                "type": "message_stop",
            }
            yield format_sse(json.dumps(message_stop))

    except Exception as e:
        # 错误处理
        error_response = {
            "type": "error",
            "error": {
                "type": "internal_error",
                "message": str(e),
            },
        }
        yield format_sse(json.dumps(error_response))


@app.get("/v1/models")
async def list_models():
    """列出可用模型"""
    from .converter import MODEL_MAPPING

    models = []
    seen = set()

    for claude_model, openai_model in MODEL_MAPPING.items():
        if claude_model not in seen:
            models.append({
                "id": claude_model,
                "type": "model",
                "display_name": claude_model,
            })
            seen.add(claude_model)

    return {
        "data": models,
        "has_more": False,
    }


@app.get("/health")
async def health_check():
    """健康检查"""
    return {"status": "ok"}


@app.get("/")
async def root():
    """根路径"""
    return {
        "message": "Claude to OpenAI API Proxy",
        "version": "1.0.0",
        "endpoints": {
            "messages": "/v1/messages",
            "models": "/v1/models",
            "health": "/health",
        },
    }