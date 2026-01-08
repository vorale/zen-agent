"""Zen Agent SDK - Python client for zen-agent-cli.

This package provides a Python SDK for interacting with zen-agent,
following the pattern established by claude-agent-sdk-python.

Example usage - Interactive client:
    ```python
    from zen_agent_sdk import ZenAgentClient, ZenAgentOptions
    
    async with ZenAgentClient("http://127.0.0.1:8080") as client:
        await client.query("What files are in this directory?")
        async for msg in client.receive_response():
            if isinstance(msg, AssistantMessage):
                for block in msg.content:
                    if isinstance(block, TextBlock):
                        print(block.text)
    ```

Example usage - One-shot query:
    ```python
    from zen_agent_sdk import query
    
    async for message in query(
        prompt="List all Python files",
        base_url="http://127.0.0.1:8080"
    ):
        print(message)
    ```

Example usage - Spawn server and connect:
    ```python
    from zen_agent_sdk import spawn_server, ZenAgentClient
    
    server = await spawn_server(workspace="./my-project")
    async with ZenAgentClient(server.url) as client:
        # ... use client ...
    server.close()
    ```
"""

from ._internal.transport import Transport
from .client import ZenAgentClient
from .query import query
from .server import spawn_server, ZenAgentServer, find_available_port
from .types import (
    # Message types
    Message,
    UserMessage,
    AssistantMessage,
    SystemMessage,
    ResultMessage,
    StreamEvent,
    # Content blocks
    ContentBlock,
    TextBlock,
    ToolUseBlock,
    ToolResultBlock,
    # Options
    ZenAgentOptions,
    PermissionMode,
    # Permission types
    CanUseTool,
    ToolPermissionContext,
    PermissionResult,
    PermissionResultAllow,
    PermissionResultDeny,
    # Hook types
    HookEvent,
    HookCallback,
    HookContext,
    HookInput,
    HookMatcher,
    BaseHookInput,
    PreToolUseHookInput,
    PostToolUseHookInput,
    UserPromptSubmitHookInput,
    StopHookInput,
    # Backward compatibility types (Pydantic models)
    Session,
    MessageResponse,
    StreamChunk,
    FileContent,
    DirectoryEntry,
    Subagent,
    Config,
    Event,
    # Control protocol
    ControlRequest,
    ControlResponse,
)

__version__ = "0.2.0"

__all__ = [
    "__version__",
    # Main exports
    "query",
    "ZenAgentClient",
    # Transport
    "Transport",
    # Server
    "spawn_server",
    "ZenAgentServer",
    "find_available_port",
    # Message types
    "Message",
    "UserMessage",
    "AssistantMessage",
    "SystemMessage",
    "ResultMessage",
    "StreamEvent",
    # Content blocks
    "ContentBlock",
    "TextBlock",
    "ToolUseBlock",
    "ToolResultBlock",
    # Options
    "ZenAgentOptions",
    "PermissionMode",
    # Permission types
    "CanUseTool",
    "ToolPermissionContext",
    "PermissionResult",
    "PermissionResultAllow",
    "PermissionResultDeny",
    # Hook types
    "HookEvent",
    "HookCallback",
    "HookContext",
    "HookInput",
    "HookMatcher",
    "BaseHookInput",
    "PreToolUseHookInput",
    "PostToolUseHookInput",
    "UserPromptSubmitHookInput",
    "StopHookInput",
    # Backward compatibility
    "Session",
    "MessageResponse",
    "StreamChunk",
    "FileContent",
    "DirectoryEntry",
    "Subagent",
    "Config",
    "Event",
    # Control protocol
    "ControlRequest",
    "ControlResponse",
]
