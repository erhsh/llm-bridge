# OpenAI to Claude API Proxy

将 Claude Code API 格式转换为 OpenAI API 格式的代理服务。让你的 OpenAI 兼容服务可以被 Claude Code 使用。

## 功能特性

- 完整的 Claude Messages API 兼容（`/v1/messages` 端点）
- 支持流式（SSE）和非流式响应
- 自动模型名称映射
- 支持多模态内容（文本、Base64 图片）
- 正确处理系统提示词
- 兼容 Claude SDK 和 Claude Code

## 安装

### 从 PyPI 安装（推荐）

```bash
pip install openai2claude
```

### 从源码安装

```bash
git clone https://github.com/erhsh/llm-bridge.git
cd openai2claude
pip install -e .
```

## 快速开始

### 1. 配置环境变量

```bash
export OPENAI_API_KEY=your-api-key-here
# 可选：自定义 OpenAI 兼容 API 地址
export OPENAI_BASE_URL=https://api.openai.com
```

### 2. 启动服务

```bash
# 使用命令行工具
openai2claude

# 指定端口
openai2claude --port 3000

# 开发模式（自动重载）
openai2claude --reload
```

或使用环境变量：

```bash
export HOST=0.0.0.0
export PORT=8000
openai2claude
```

### 3. 使用示例

#### Python (Claude SDK / Anthropic SDK)

```python
from anthropic import Anthropic

client = Anthropic(
    api_key="your-openai-api-key",  # 会被转发到 OpenAI 服务
    base_url="http://localhost:8000",  # 指向代理服务
)

# 非流式
response = client.messages.create(
    model="claude-sonnet-4-6",  # 自动映射到 gpt-4o
    max_tokens=100,
    messages=[{"role": "user", "content": "Hello!"}],
)
print(response.content[0].text)

# 流式
with client.messages.stream(
    model="claude-sonnet-4-6",
    max_tokens=100,
    messages=[{"role": "user", "content": "Hello!"}],
) as stream:
    for text in stream.text_stream:
        print(text, end="", flush=True)
```

#### cURL

```bash
# 非流式请求
curl -X POST http://localhost:8000/v1/messages \
  -H "Content-Type: application/json" \
  -H "x-api-key: YOUR_API_KEY" \
  -H "anthropic-version: 2023-06-01" \
  -d '{
    "model": "claude-sonnet-4-6",
    "max_tokens": 100,
    "messages": [{"role": "user", "content": "Hello!"}]
  }'

# 流式请求
curl -X POST http://localhost:8000/v1/messages \
  -H "Content-Type: application/json" \
  -H "x-api-key: YOUR_API_KEY" \
  -H "anthropic-version: 2023-06-01" \
  -d '{
    "model": "claude-sonnet-4-6",
    "max_tokens": 100,
    "messages": [{"role": "user", "content": "Hello!"}],
    "stream": true
  }'
```

## 配合 Claude Code 使用

设置环境变量：

```bash
export ANTHROPIC_API_KEY=your-openai-api-key
export ANTHROPIC_BASE_URL=http://localhost:8000
```

然后正常使用 Claude Code 即可。

## 命令行选项

```
usage: openai2claude [-h] [--host HOST] [--port PORT] [--api-key API_KEY] [--base-url BASE_URL] [--reload] [--version]

Claude to OpenAI API Proxy - Convert Claude API requests to OpenAI compatible API

options:
  --host HOST         Host to bind the server to (default: 0.0.0.0)
  --port PORT         Port to bind the server to (default: 8000)
  --api-key API_KEY   OpenAI API key (default: from OPENAI_API_KEY env var)
  --base-url BASE_URL OpenAI compatible API base URL (default: https://api.openai.com)
  --reload            Enable auto-reload for development
  --version           Show version and exit
```

示例：

```bash
# 使用命令行参数配置
openai2claude --api-key sk-xxx --base-url https://api.deepseek.com

# 指定端口和 API
openai2claude --port 3000 --api-key sk-xxx --base-url https://api.openai.com

# 混合使用：命令行参数优先级高于环境变量
export OPENAI_API_KEY=sk-xxx
openai2claude --base-url https://api.deepseek.com  # 使用环境变量的 key，命令行的 URL
```

## API 端点

| 端点 | 方法 | 描述 |
|------|------|------|
| `/v1/messages` | POST | Claude Messages API |
| `/v1/models` | GET | 列出可用模型 |
| `/health` | GET | 健康检查 |

## 模型映射

| Claude 模型 | OpenAI 模型 |
|------------|-------------|
| claude-opus-4-6 | gpt-4o |
| claude-sonnet-4-6 | gpt-4o |
| claude-haiku-4-5 | gpt-4o-mini |
| claude-3-5-sonnet-* | gpt-4o |
| claude-3-5-haiku-* | gpt-4o-mini |

你也可以通过修改源码中的 `MODEL_MAPPING` 自定义映射。

## 环境变量

| 变量 | 描述 | 默认值 |
|------|------|--------|
| OPENAI_API_KEY | OpenAI API Key | - |
| OPENAI_BASE_URL | OpenAI API 基础 URL | https://api.openai.com |
| HOST | 服务监听地址 | 0.0.0.0 |
| PORT | 服务监听端口 | 8000 |

## 支持的 OpenAI 兼容服务

本代理可以配合任何 OpenAI 兼容的服务使用：

- OpenAI API
- Azure OpenAI
- 本地模型（如 Ollama、vLLM、LM Studio）
- 第三方 API（如 Together、Groq、DeepSeek）

只需设置正确的 `OPENAI_BASE_URL` 和 `OPENAI_API_KEY`。

## 注意事项

1. **API Key**: 需要设置 `OPENAI_API_KEY` 环境变量
2. **max_tokens**: Claude API 要求此参数，会直接传递给 OpenAI
3. **系统提示词**: Claude 的 `system` 参数会被转换为 OpenAI 的 system 消息
4. **图片支持**: 支持 Base64 编码的图片格式转换

## 开发

```bash
# 克隆仓库
git clone https://github.com/erhsh/llm-bridge.git
cd openai2claude

# 安装开发依赖
pip install -e ".[dev]"

# 运行开发服务器
openai2claude --reload
```

## License

MIT