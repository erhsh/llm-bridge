"""Claude 与 OpenAI 格式转换器"""
import time
import uuid
import json
from typing import List, Dict, Any, Optional, AsyncIterator

from .models import (
    ClaudeContent,
    ClaudeMessage,
    ClaudeRequest,
    ClaudeResponse,
    ClaudeUsage,
    OpenAIMessage,
    OpenAIRequest,
    OpenAIResponse,
)


# 模型名称映射：Claude 名称 -> OpenAI 名称
MODEL_MAPPING = {
    "claude-opus-4-6": "gpt-4o",
    "claude-sonnet-4-6": "gpt-4o",
    "claude-sonnet-4-5": "gpt-4o",
    "claude-haiku-4-5": "gpt-4o-mini",
    "claude-3-5-sonnet-20241022": "gpt-4o",
    "claude-3-5-sonnet-20240620": "gpt-4o",
    "claude-3-5-haiku-20241022": "gpt-4o-mini",
    "claude-3-opus-20240229": "gpt-4-turbo",
    "claude-3-sonnet-20240229": "gpt-4o",
    "claude-3-haiku-20240307": "gpt-4o-mini",
    # 直接透传，如果 OpenAI 服务支持 Claude 模型名
    "gpt-4": "gpt-4",
    "gpt-4-turbo": "gpt-4-turbo",
    "gpt-4o": "gpt-4o",
    "gpt-4o-mini": "gpt-4o-mini",
    "gpt-3.5-turbo": "gpt-3.5-turbo",
}


def map_model(claude_model: str) -> str:
    """将 Claude 模型名称映射为 OpenAI 模型名称"""
    return MODEL_MAPPING.get(claude_model, claude_model)


def convert_claude_content_to_openai(content: Any) -> Any:
    """将 Claude 内容转换为 OpenAI 内容格式"""
    if isinstance(content, str):
        return content

    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, dict):
                block_type = block.get("type", "")

                if block_type == "text":
                    text = block.get("text", "")
                    parts.append({"type": "text", "text": text})

                elif block_type == "image":
                    source = block.get("source", {})
                    if source.get("type") == "base64":
                        media_type = source.get("media_type", "image/png")
                        data = source.get("data", "")
                        # OpenAI image_url 格式
                        parts.append({
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:{media_type};base64,{data}"
                            }
                        })
                    elif source.get("type") == "url":
                        parts.append({
                            "type": "image_url",
                            "image_url": {
                                "url": source.get("url", "")
                            }
                        })

                elif block_type == "tool_use":
                    # 工具调用
                    parts.append({
                        "type": "tool_call",
                        "id": block.get("id", ""),
                        "function": {
                            "name": block.get("name", ""),
                            "arguments": json.dumps(block.get("input", {}))
                        }
                    })

                elif block_type == "tool_result":
                    # 工具结果
                    parts.append({
                        "type": "tool_result",
                        "tool_use_id": block.get("tool_use_id", ""),
                        "content": block.get("content", "")
                    })

            elif isinstance(block, ClaudeContent):
                # 处理 Pydantic 模型
                if block.type == "text":
                    parts.append({"type": "text", "text": block.text or ""})
                # ... 其他类型类似处理

        # 如果只有文本，简化为字符串
        if len(parts) == 1 and parts[0].get("type") == "text":
            return parts[0].get("text", "")
        elif all(p.get("type") == "text" for p in parts):
            return "\n".join(p.get("text", "") for p in parts)

        return parts

    return str(content)


def convert_claude_messages_to_openai(
    messages: List[ClaudeMessage],
    system: Optional[str] = None,
) -> List[OpenAIMessage]:
    """将 Claude 消息列表转换为 OpenAI 消息列表"""
    openai_messages: List[OpenAIMessage] = []

    # 添加系统消息
    if system:
        openai_messages.append(OpenAIMessage(
            role="system",
            content=system,
        ))

    for msg in messages:
        role = msg.role
        content = convert_claude_content_to_openai(msg.content)

        openai_messages.append(OpenAIMessage(
            role=role,
            content=content,
        ))

    return openai_messages


def convert_claude_request_to_openai(request: ClaudeRequest) -> OpenAIRequest:
    """将 Claude 请求转换为 OpenAI 请求"""
    openai_messages = convert_claude_messages_to_openai(
        request.messages,
        request.system,
    )

    return OpenAIRequest(
        model=map_model(request.model),
        messages=openai_messages,
        max_tokens=request.max_tokens,
        temperature=request.temperature,
        top_p=request.top_p,
        stream=request.stream,
        stop=request.stop_sequences[0] if request.stop_sequences and len(request.stop_sequences) == 1 else request.stop_sequences,
        tools=request.tools,
        tool_choice=request.tool_choice,
    )


def convert_openai_response_to_claude(
    response: OpenAIResponse,
    request_model: str,
) -> ClaudeResponse:
    """将 OpenAI 响应转换为 Claude 响应格式"""
    # 提取内容
    content_blocks: List[ClaudeContent] = []

    if response.choices:
        choice = response.choices[0]
        msg = choice.message

        if msg.content:
            if isinstance(msg.content, str):
                content_blocks.append(ClaudeContent(
                    type="text",
                    text=msg.content,
                ))
            elif isinstance(msg.content, list):
                for item in msg.content:
                    if isinstance(item, dict) and item.get("type") == "text":
                        content_blocks.append(ClaudeContent(
                            type="text",
                            text=item.get("text", ""),
                        ))

        # 处理工具调用
        # TODO: 如果需要支持工具调用

    # 转换 finish_reason
    stop_reason = None
    if response.choices:
        finish_reason = response.choices[0].finish_reason
        if finish_reason == "stop":
            stop_reason = "end_turn"
        elif finish_reason == "length":
            stop_reason = "max_tokens"
        elif finish_reason == "tool_calls":
            stop_reason = "tool_use"
        else:
            stop_reason = finish_reason

    # 构建 usage
    usage = ClaudeUsage(
        input_tokens=response.usage.prompt_tokens if response.usage else 0,
        output_tokens=response.usage.completion_tokens if response.usage else 0,
    )

    return ClaudeResponse(
        id=response.id,
        model=request_model,
        content=content_blocks if content_blocks else [ClaudeContent(type="text", text="")],
        stop_reason=stop_reason,
        usage=usage,
    )


def format_sse(data: str) -> str:
    """格式化为 SSE 格式"""
    return f"data: {data}\n\n"


def format_sse_done() -> str:
    """格式化 SSE 结束标记"""
    return "data: [DONE]\n\n"


class StreamChunk:
    """流式响应块"""

    def __init__(self, response_id: str, model: str):
        self.response_id = response_id
        self.model = model
        self.created = int(time.time())
        self.content_index = 0
        self.accumulated_text = ""
        self.input_tokens = 0
        self.output_tokens = 0
        self.sent_message_start = False

    def create_message_start(self, input_tokens: int = 0) -> dict:
        """创建消息开始事件"""
        self.input_tokens = input_tokens
        return {
            "type": "message_start",
            "message": {
                "id": self.response_id,
                "type": "message",
                "role": "assistant",
                "content": [],
                "model": self.model,
                "stop_reason": None,
                "stop_sequence": None,
                "usage": {
                    "input_tokens": input_tokens,
                    "output_tokens": 0,
                },
            },
        }

    def create_content_block_start(self) -> dict:
        """创建内容块开始事件"""
        return {
            "type": "content_block_start",
            "index": 0,
            "content_block": {
                "type": "text",
                "text": "",
            },
        }

    def create_content_block_delta(self, text: str) -> dict:
        """创建内容块增量事件"""
        return {
            "type": "content_block_delta",
            "index": 0,
            "delta": {
                "type": "text_delta",
                "text": text,
            },
        }

    def create_content_block_stop(self) -> dict:
        """创建内容块结束事件"""
        return {
            "type": "content_block_stop",
            "index": 0,
        }

    def create_message_delta(self, stop_reason: Optional[str], output_tokens: int) -> dict:
        """创建消息增量事件"""
        # 转换 stop_reason
        claude_stop_reason = None
        if stop_reason == "stop":
            claude_stop_reason = "end_turn"
        elif stop_reason == "length":
            claude_stop_reason = "max_tokens"
        elif stop_reason == "tool_calls":
            claude_stop_reason = "tool_use"
        else:
            claude_stop_reason = stop_reason

        return {
            "type": "message_delta",
            "delta": {
                "stop_reason": claude_stop_reason,
                "stop_sequence": None,
            },
            "usage": {
                "output_tokens": output_tokens,
            },
        }

    def create_message_stop(self) -> dict:
        """创建消息结束事件"""
        return {
            "type": "message_stop",
        }


async def convert_openai_stream_to_claude(
    stream: AsyncIterator[dict],
    model: str,
) -> AsyncIterator[str]:
    """将 OpenAI 流式响应转换为 Claude 流式响应"""
    response_id = f"msg_{uuid.uuid4().hex[:24]}"
    chunk = StreamChunk(response_id, model)

    first_chunk_sent = False
    content_block_started = False
    output_tokens = 0

    async for event in stream:
        # 发送 message_start（仅第一次）
        if not first_chunk_sent:
            message_start = chunk.create_message_start()
            yield format_sse(json.dumps(message_start))
            first_chunk_sent = True

        # 处理内容
        if event.get("choices"):
            choice = event["choices"][0]
            delta = choice.get("delta", {})

            # 发送 content_block_start（仅第一次有内容时）
            content = delta.get("content")
            if content and not content_block_started:
                block_start = chunk.create_content_block_start()
                yield format_sse(json.dumps(block_start))
                content_block_started = True

            # 发送内容增量
            if content:
                block_delta = chunk.create_content_block_delta(content)
                yield format_sse(json.dumps(block_delta))
                output_tokens += 1  # 近似计数

            # 处理结束
            finish_reason = choice.get("finish_reason")
            if finish_reason:
                # 发送 content_block_stop
                if content_block_started:
                    block_stop = chunk.create_content_block_stop()
                    yield format_sse(json.dumps(block_stop))

                # 发送 message_delta
                message_delta = chunk.create_message_delta(finish_reason, output_tokens)
                yield format_sse(json.dumps(message_delta))

                # 发送 message_stop
                message_stop = chunk.create_message_stop()
                yield format_sse(json.dumps(message_stop))

    # 确保发送结束事件
    if first_chunk_sent and not any(event.get("choices", [{}])[0].get("finish_reason") async for event in stream):
        if content_block_started:
            block_stop = chunk.create_content_block_stop()
            yield format_sse(json.dumps(block_stop))

        message_delta = chunk.create_message_delta(None, output_tokens)
        yield format_sse(json.dumps(message_delta))

        message_stop = chunk.create_message_stop()
        yield format_sse(json.dumps(message_stop))