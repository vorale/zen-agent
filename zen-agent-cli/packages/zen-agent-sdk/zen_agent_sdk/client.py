"""Zen Agent SDK Client.

This module provides the main client class for interacting with zen-agent,
following the pattern established by claude-agent-sdk-python.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterable, AsyncIterator
from dataclasses import replace
from typing import Any

from .types import (
    HookEvent,
    HookMatcher,
    Message,
    ResultMessage,
    ZenAgentOptions,
)
from ._internal.transport import Transport
from ._internal.transport.http import HTTPTransport
from ._internal.query import Query
from ._internal.message_parser import parse_message


class ZenAgentClient:
    """Client for bidirectional, interactive conversations with zen-agent.
    
    This client provides full control over the conversation flow with support
    for streaming, interrupts, and dynamic message sending. For simple one-shot
    queries, consider using the query() function instead.
    
    Key features:
    - Bidirectional: Send and receive messages at any time
    - Stateful: Maintains conversation context across messages
    - Interactive: Send follow-ups based on responses
    - Control flow: Support for interrupts and session management
    
    When to use ZenAgentClient:
    - Building chat interfaces or conversational UIs
    - Interactive debugging or exploration sessions
    - Multi-turn conversations with context
    - When you need to react to agent's responses
    - Real-time applications with user input
    - When you need interrupt capabilities
    
    When to use query() instead:
    - Simple one-off questions
    - Batch processing of prompts
    - Fire-and-forget automation scripts
    - When all inputs are known upfront
    - Stateless operations
    
    Example:
        ```python
        async with ZenAgentClient("http://127.0.0.1:8080") as client:
            await client.query("What files are in this directory?")
            async for msg in client.receive_response():
                if isinstance(msg, AssistantMessage):
                    for block in msg.content:
                        if isinstance(block, TextBlock):
                            print(block.text)
        ```
    """

    def __init__(
        self,
        base_url: str | None = None,
        options: ZenAgentOptions | None = None,
        transport: Transport | None = None,
    ):
        """Initialize Zen Agent SDK client.
        
        Args:
            base_url: Base URL of zen-agent server (for HTTP transport)
            options: Agent options for configuration
            transport: Custom transport implementation (optional)
        """
        self.base_url = base_url
        self.options = options or ZenAgentOptions()
        self._custom_transport = transport
        self._transport: Transport | None = None
        self._query: Query | None = None

    def _convert_hooks_to_internal_format(
        self, hooks: dict[HookEvent, list[HookMatcher]]
    ) -> dict[str, list[dict[str, Any]]]:
        """Convert HookMatcher format to internal Query format."""
        internal_hooks: dict[str, list[dict[str, Any]]] = {}
        for event, matchers in hooks.items():
            internal_hooks[event] = []
            for matcher in matchers:
                internal_matcher: dict[str, Any] = {
                    "matcher": matcher.matcher if hasattr(matcher, "matcher") else None,
                    "hooks": matcher.hooks if hasattr(matcher, "hooks") else [],
                }
                if hasattr(matcher, "timeout") and matcher.timeout is not None:
                    internal_matcher["timeout"] = matcher.timeout
                internal_hooks[event].append(internal_matcher)
        return internal_hooks

    async def connect(
        self, prompt: str | AsyncIterable[dict[str, Any]] | None = None
    ) -> None:
        """Connect to zen-agent with a prompt or message stream.
        
        Args:
            prompt: Initial prompt string or async iterable of messages.
                   If None, connects with empty stream for interactive use.
        """
        # Auto-connect with empty async iterable if no prompt is provided
        async def _empty_stream() -> AsyncIterator[dict[str, Any]]:
            return
            yield {}  # type: ignore[unreachable]

        actual_prompt = _empty_stream() if prompt is None else prompt

        # Configure options for permission handling
        options = self.options
        if options.can_use_tool:
            if isinstance(prompt, str):
                raise ValueError(
                    "can_use_tool callback requires streaming mode. "
                    "Please provide prompt as an AsyncIterable instead of a string."
                )

        # Use provided custom transport or create HTTP transport
        if self._custom_transport:
            self._transport = self._custom_transport
        elif self.base_url:
            self._transport = HTTPTransport(
                base_url=self.base_url,
                prompt=actual_prompt,
                options=options,
            )
        else:
            raise ValueError("Either base_url or custom transport must be provided")

        await self._transport.connect()

        # Create Query to handle control protocol
        self._query = Query(
            transport=self._transport,
            is_streaming_mode=True,
            can_use_tool=options.can_use_tool,
            hooks=self._convert_hooks_to_internal_format(options.hooks)
            if options.hooks
            else None,
        )

        # Start reading messages and initialize
        await self._query.start()
        await self._query.initialize()

        # If we have an initial prompt stream, start streaming it
        if prompt is not None and isinstance(prompt, AsyncIterable) and self._query._tg:
            self._query._tg.start_soon(self._query.stream_input, prompt)

    async def receive_messages(self) -> AsyncIterator[Message]:
        """Receive all messages from zen-agent.
        
        Yields:
            Message objects as they arrive from the agent.
        """
        if not self._query:
            raise RuntimeError("Not connected. Call connect() first.")

        async for data in self._query.receive_messages():
            yield parse_message(data)

    async def query(
        self, prompt: str | AsyncIterable[dict[str, Any]], session_id: str = "default"
    ) -> None:
        """Send a new request in streaming mode.
        
        Args:
            prompt: Either a string message or an async iterable of message dictionaries
            session_id: Session identifier for the conversation
        """
        if not self._query or not self._transport:
            raise RuntimeError("Not connected. Call connect() first.")

        if isinstance(prompt, str):
            message = {
                "type": "user",
                "message": {"role": "user", "content": prompt},
                "parent_tool_use_id": None,
                "session_id": session_id,
            }
            await self._transport.write(json.dumps(message) + "\n")
        else:
            async for msg in prompt:
                if "session_id" not in msg:
                    msg["session_id"] = session_id
                await self._transport.write(json.dumps(msg) + "\n")

    async def interrupt(self) -> None:
        """Send interrupt signal to stop current execution."""
        if not self._query:
            raise RuntimeError("Not connected. Call connect() first.")
        await self._query.interrupt()

    async def set_permission_mode(self, mode: str) -> None:
        """Change permission mode during conversation.
        
        Args:
            mode: The permission mode to set ('default', 'acceptEdits', 'bypassPermissions')
        """
        if not self._query:
            raise RuntimeError("Not connected. Call connect() first.")
        await self._query.set_permission_mode(mode)

    async def set_model(self, model: str | None = None) -> None:
        """Change the AI model during conversation.
        
        Args:
            model: The model to use, or None to use default
        """
        if not self._query:
            raise RuntimeError("Not connected. Call connect() first.")
        await self._query.set_model(model)

    async def get_server_info(self) -> dict[str, Any] | None:
        """Get server initialization info.
        
        Returns:
            Dictionary with server info, or None if not in streaming mode
        """
        if not self._query:
            raise RuntimeError("Not connected. Call connect() first.")
        return getattr(self._query, "_initialization_result", None)

    async def receive_response(self) -> AsyncIterator[Message]:
        """Receive messages until and including a ResultMessage.
        
        This async iterator yields all messages in sequence and automatically
        terminates after yielding a ResultMessage.
        
        Yields:
            Message objects (UserMessage, AssistantMessage, SystemMessage, ResultMessage)
        """
        async for message in self.receive_messages():
            yield message
            if isinstance(message, ResultMessage):
                return

    async def disconnect(self) -> None:
        """Disconnect from zen-agent."""
        if self._query:
            await self._query.close()
            self._query = None
        self._transport = None

    async def __aenter__(self) -> "ZenAgentClient":
        """Enter async context - automatically connects."""
        await self.connect()
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> bool:
        """Exit async context - always disconnects."""
        await self.disconnect()
        return False


__all__ = ["ZenAgentClient"]
