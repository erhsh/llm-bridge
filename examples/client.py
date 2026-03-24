"""示例客户端代码 - 使用 Claude SDK 调用代理服务"""
import asyncio
import os
from anthropic import AsyncAnthropic


async def test_non_stream():
    """测试非流式响应"""
    client = AsyncAnthropic(
        api_key=os.environ.get("OPENAI_API_KEY", "sk-test"),
        base_url="http://localhost:8000",
    )

    print("=== 非流式响应测试 ===")
    response = await client.messages.create(
        model="claude-sonnet-4-6",  # 会自动映射到 gpt-4o
        max_tokens=100,
        messages=[
            {"role": "user", "content": "请用一句话介绍 Python 编程语言。"},
        ],
    )

    print(f"响应 ID: {response.id}")
    print(f"模型: {response.model}")
    print(f"内容: {response.content[0].text}")
    print(f"Token 使用: {response.usage}")
    print()


async def test_stream():
    """测试流式响应"""
    client = AsyncAnthropic(
        api_key=os.environ.get("OPENAI_API_KEY", "sk-test"),
        base_url="http://localhost:8000",
    )

    print("=== 流式响应测试 ===")
    async with client.messages.stream(
        model="claude-sonnet-4-6",
        max_tokens=200,
        messages=[
            {"role": "user", "content": "请写一首关于编程的短诗。"},
        ],
    ) as stream:
        print("响应: ", end="", flush=True)
        async for text in stream.text_stream:
            print(text, end="", flush=True)
        print("\n")


async def test_with_system():
    """测试带系统提示词的请求"""
    client = AsyncAnthropic(
        api_key=os.environ.get("OPENAI_API_KEY", "sk-test"),
        base_url="http://localhost:8000",
    )

    print("=== 带系统提示词测试 ===")
    response = await client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=100,
        system="你是一个海盗船长，用海盗的口吻回答问题。",
        messages=[
            {"role": "user", "content": "你好！"},
        ],
    )
    print(f"响应: {response.content[0].text}")
    print()


async def test_with_curl():
    """打印 curl 示例命令"""
    print("=== 使用 curl 测试 ===")
    print("""
# 非流式请求:
curl -X POST http://localhost:8000/v1/messages \\
  -H "Content-Type: application/json" \\
  -H "x-api-key: YOUR_API_KEY" \\
  -H "anthropic-version: 2023-06-01" \\
  -d '{
    "model": "claude-sonnet-4-6",
    "max_tokens": 100,
    "messages": [{"role": "user", "content": "Hello!"}]
  }'

# 流式请求:
curl -X POST http://localhost:8000/v1/messages \\
  -H "Content-Type: application/json" \\
  -H "x-api-key: YOUR_API_KEY" \\
  -H "anthropic-version: 2023-06-01" \\
  -d '{
    "model": "claude-sonnet-4-6",
    "max_tokens": 100,
    "messages": [{"role": "user", "content": "Hello!"}],
    "stream": true
  }'
""")


async def main():
    """主函数"""
    # 打印 curl 示例
    await test_with_curl()

    # 如果设置了 API Key，运行实际测试
    if os.environ.get("OPENAI_API_KEY"):
        await test_non_stream()
        await test_stream()
        await test_with_system()
    else:
        print("提示: 设置 OPENAI_API_KEY 环境变量以运行实际测试")


if __name__ == "__main__":
    asyncio.run(main())