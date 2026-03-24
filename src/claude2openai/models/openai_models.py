"""OpenAI API 数据模型（转发请求用）"""
from typing import Optional, List, Dict, Any, Literal, Union
from pydantic import BaseModel, Field


class OpenAIMessage(BaseModel):
    """OpenAI 消息格式"""
    role: Literal["system", "user", "assistant", "tool"]
    content: Union[str, List[Dict[str, Any]], None] = None

    class Config:
        extra = "allow"


class OpenAIRequest(BaseModel):
    """OpenAI Chat Completions 请求格式"""
    model: str
    messages: List[OpenAIMessage]
    max_tokens: Optional[int] = Field(default=None, alias="max_tokens")
    temperature: Optional[float] = None
    top_p: Optional[float] = None
    stream: Optional[bool] = False
    stop: Optional[Union[str, List[str]]] = None
    presence_penalty: Optional[float] = None
    frequency_penalty: Optional[float] = None
    user: Optional[str] = None
    tools: Optional[List[Dict[str, Any]]] = None
    tool_choice: Optional[Union[str, Dict[str, Any]]] = None

    class Config:
        populate_by_name = True
        extra = "allow"


class OpenAIUsage(BaseModel):
    """Token 使用统计"""
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


class OpenAIChoice(BaseModel):
    """单个选择结果"""
    index: int
    message: OpenAIMessage
    finish_reason: Optional[str] = None


class OpenAIResponse(BaseModel):
    """OpenAI Chat Completions 响应格式"""
    id: str
    object: str = "chat.completion"
    created: int
    model: str
    choices: List[OpenAIChoice]
    usage: Optional[OpenAIUsage] = None

    class Config:
        extra = "allow"


class OpenAIDelta(BaseModel):
    """流式响应的增量内容"""
    role: Optional[str] = None
    content: Optional[str] = None


class OpenAIStreamChoice(BaseModel):
    """流式响应的选择结果"""
    index: int
    delta: OpenAIDelta
    finish_reason: Optional[str] = None


class OpenAIStreamResponse(BaseModel):
    """OpenAI 流式响应格式"""
    id: str
    object: str = "chat.completion.chunk"
    created: int
    model: str
    choices: List[OpenAIStreamChoice]

    class Config:
        extra = "allow"