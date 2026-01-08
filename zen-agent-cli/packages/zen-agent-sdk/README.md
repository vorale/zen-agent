# Zen Agent SDK

Python SDK for zen-agent-cli, following the patterns established by [claude-agent-sdk-python](https://github.com/anthropics/claude-agent-sdk-python).

## Installation

```bash
pip install zen-agent-sdk
```

## Quick Start

### One-Shot Query

For simple, stateless queries:

```python
import asyncio
from zen_agent_sdk import query

async def main():
    async for message in query(
        prompt="What files are in this directory?",
        base_url="http://127.0.0.1:8080"
    ):
        print(message)

asyncio.run(main())
```

### Interactive Client

For bidirectional, stateful conversations:

```python
import asyncio
from zen_agent_sdk import ZenAgentClient, AssistantMessage, TextBlock

async def main():
    async with ZenAgentClient("http://127.0.0.1:8080") as client:
        await client.query("What files are in this directory?")
        
        async for msg in client.receive_response():
            if isinstance(msg, AssistantMessage):
                for block in msg.content:
                    if isinstance(block, TextBlock):
                        print(block.text)

asyncio.run(main())
```

### Spawn Server Programmatically

```python
import asyncio
from zen_agent_sdk import spawn_server, ZenAgentClient

async def main():
    # Spawn a new server
    server = await spawn_server(
        workspace="./my-project",
        port=8080
    )
    
    try:
        async with ZenAgentClient(server.url) as client:
            await client.query("List all Python files")
            async for msg in client.receive_response():
                print(msg)
    finally:
        server.close()

asyncio.run(main())
```

## API Reference

### `query()`

Simple one-shot query function for stateless interactions.

```python
async def query(
    *,
    prompt: str | AsyncIterable[dict[str, Any]],
    base_url: str | None = None,
    options: ZenAgentOptions | None = None,
    transport: Transport | None = None,
) -> AsyncIterator[Message]:
```

**When to use:**
- Simple one-off questions
- Batch processing of independent prompts
- Automated scripts and CI/CD pipelines
- When all inputs are known upfront

### `ZenAgentClient`

Full-featured client for interactive, bidirectional conversations.

```python
class ZenAgentClient:
    async def connect(self, prompt: str | AsyncIterable[dict] | None = None) -> None
    async def query(self, prompt: str | AsyncIterable[dict], session_id: str = "default") -> None
    async def receive_messages(self) -> AsyncIterator[Message]
    async def receive_response(self) -> AsyncIterator[Message]
    async def interrupt(self) -> None
    async def set_permission_mode(self, mode: str) -> None
    async def set_model(self, model: str | None) -> None
    async def disconnect(self) -> None
```

**When to use:**
- Building chat interfaces
- Interactive debugging sessions
- Multi-turn conversations with context
- When you need interrupt capabilities

### `ZenAgentOptions`

Configuration options for the SDK.

```python
@dataclass
class ZenAgentOptions:
    allowed_tools: list[str]           # Tools to allow
    disallowed_tools: list[str]        # Tools to disallow
    system_prompt: str | None          # Custom system prompt
    permission_mode: PermissionMode    # Permission handling mode
    continue_conversation: bool        # Continue existing conversation
    resume: str | None                 # Resume session by ID
    max_turns: int | None              # Maximum conversation turns
    model: str | None                  # Model to use
    cwd: str | Path | None             # Working directory
    can_use_tool: CanUseTool | None    # Tool permission callback
    hooks: dict[HookEvent, list[HookMatcher]] | None  # Hook configurations
```

### Message Types

```python
# User message
@dataclass
class UserMessage:
    content: str | list[ContentBlock]
    uuid: str | None
    parent_tool_use_id: str | None

# Assistant message with content blocks
@dataclass
class AssistantMessage:
    content: list[ContentBlock]
    model: str
    parent_tool_use_id: str | None

# System message
@dataclass
class SystemMessage:
    subtype: str
    data: dict[str, Any]

# Result message (end of response)
@dataclass
class ResultMessage:
    subtype: str
    duration_ms: int
    is_error: bool
    num_turns: int
    session_id: str
    total_cost_usd: float | None
    usage: dict[str, Any] | None
```

### Content Blocks

```python
@dataclass
class TextBlock:
    text: str

@dataclass
class ToolUseBlock:
    id: str
    name: str
    input: dict[str, Any]

@dataclass
class ToolResultBlock:
    tool_use_id: str
    content: str | list[dict] | None
    is_error: bool | None
```

## Tool Permission Callbacks

Control tool execution with custom permission logic:

```python
from zen_agent_sdk import (
    ZenAgentClient,
    ZenAgentOptions,
    PermissionResultAllow,
    PermissionResultDeny,
)

async def my_permission_handler(tool_name, tool_input, context):
    if tool_name == "bash" and "rm" in tool_input.get("command", ""):
        return PermissionResultDeny(message="Destructive commands not allowed")
    return PermissionResultAllow()

options = ZenAgentOptions(can_use_tool=my_permission_handler)

async with ZenAgentClient("http://127.0.0.1:8080", options=options) as client:
    # Tool calls will go through permission handler
    await client.query("Delete all temp files")
```

## Hooks

React to agent events with hooks:

```python
from zen_agent_sdk import ZenAgentOptions, HookMatcher

async def log_tool_use(input_data, tool_use_id, context):
    print(f"Tool called: {input_data.get('tool_name')}")
    return {"continue": True}

options = ZenAgentOptions(
    hooks={
        "PreToolUse": [
            HookMatcher(matcher="*", hooks=[log_tool_use])
        ]
    }
)
```

## Custom Transport

Implement custom transport for specialized communication:

```python
from zen_agent_sdk import Transport, ZenAgentClient

class MyCustomTransport(Transport):
    async def connect(self) -> None: ...
    async def write(self, data: str) -> None: ...
    def read_messages(self) -> AsyncIterator[dict]: ...
    async def close(self) -> None: ...
    def is_ready(self) -> bool: ...
    async def end_input(self) -> None: ...

transport = MyCustomTransport()
client = ZenAgentClient(transport=transport)
```

## Architecture

The SDK follows a layered architecture similar to claude-agent-sdk-python:

```
┌─────────────────────────────────────┐
│         ZenAgentClient              │  High-level API
│         query() function            │
├─────────────────────────────────────┤
│            Query                    │  Control protocol
│   (hooks, permissions, routing)     │
├─────────────────────────────────────┤
│          Transport                  │  Low-level I/O
│   (HTTP, Subprocess, Custom)        │
└─────────────────────────────────────┘
```

## License

MIT
