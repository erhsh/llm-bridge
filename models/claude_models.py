"""Claude API 数据模型（接收请求用）"""
from typing import Optional, List, Dict, Any, Literal, Union
from pydantic import BaseModel, Field


class ClaudeContent(BaseModel):
    """Claude 消息内容块"""
    type: Literal["text", "image", "tool_use", "tool_result"]
    text: Optional[str] = None
    source: Optional[Dict[str, Any]] = None  # 用于图片
    id: Optional[str] = None
    name: Optional[str] = None
    input: Optional[Dict[str, Any]] = None
    tool_use_id: Optional[str] = None
    content: Optional[Union[str, List["ClaudeContent"]]] = None

    class Config:
        extra = "allow"


class ClaudeMessage(BaseModel):
    """Claude 消息格式"""
    role: Literal["user", "assistant"]
    content: Union[str, List[ClaudeContent]]

    class Config:
        extra = "allow"


class ClaudeRequest(BaseModel):
    """Claude Messages API 请求格式"""
    model: str
    messages: List[ClaudeMessage]
    max_tokens: int = 4096
    system: Optional[str] = None
    temperature: Optional[float] = None
    top_p: Optional[float] = None
    top_k: Optional[int] = None
    stream: Optional[bool] = False
    stop_sequences: Optional[List[str]] = None
    tools: Optional[List[Dict[str, Any]]] = None
    tool_choice: Optional[Dict[str, Any]] = None
    metadata: Optional[Dict[str, Any]] = None

    class Config:
        extra = "allow"


class ClaudeUsage(BaseModel):
    """Claude Token 使用统计"""
    input_tokens: int
    output_tokens: int


class ClaudeResponse(BaseModel):
    """Claude Messages API 响应格式"""
    id: str
    type: str = "message"
    role: str = "assistant"
    content: List[ClaudeContent]
    model: str
    stop_reason: Optional[str] = None
    stop_sequence: Optional[str] = None
    usage: ClaudeUsage

    class Config:
        extra = "allow"