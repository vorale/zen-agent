"""Query function for one-shot interactions with zen-agent.

This module provides the simple query() function for stateless,
one-shot interactions with zen-agent.
"""

from collections.abc import AsyncIterable, AsyncIterator
from typing import Any

from .types import Message, ZenAgentOptions
from ._internal.transport import Transport
from ._internal.transport.http import HTTPTransport
from ._internal.query import Query
from ._internal.message_parser import parse_message


async def query(
    *,
    prompt: str | AsyncIterable[dict[str, Any]],
    base_url: str | None = None,
    options: ZenAgentOptions | None = None,
    transport: Transport | None = None,
) -> AsyncIterator[Message]:
    """Query zen-agent for one-shot or unidirectional streaming interactions.
    
    This function is ideal for simple, stateless queries where you don't need
    bidirectional communication or conversation management. For interactive,
    stateful conversations, use ZenAgentClient instead.
    
    Key differences from ZenAgentClient:
    - Unidirectional: Send all messages upfront, receive all responses
    - Stateless: Each query is independent, no conversation state
    - Simple: Fire-and-forget style, no connection management
    - No interrupts: Cannot interrupt or send follow-up messages
    
    When to use query():
    - Simple one-off questions
    - Batch processing of independent prompts
    - Code generation or analysis tasks
    - Automated scripts and CI/CD pipelines
    - When you know all inputs upfront
    
    When to use ZenAgentClient:
    - Interactive conversations with follow-ups
    - Chat applications or REPL-like interfaces
    - When you need to send messages based on responses
    - When you need interrupt capabilities
    - Long-running sessions with state
    
    Args:
        prompt: The prompt to send. Can be a string for single-shot queries
                or an AsyncIterable[dict] for streaming mode.
        base_url: Base URL of the zen-agent server
        options: Optional configuration (defaults to ZenAgentOptions() if None)
        transport: Optional custom transport implementation
    
    Yields:
        Messages from the conversation
    
    Example - Simple query:
        ```python
        async for message in query(
            prompt="What files are in this directory?",
            base_url="http://127.0.0.1:8080"
        ):
            print(message)
        ```
    
    Example - With options:
        ```python
        async for message in query(
            prompt="Create a Python web server",
            base_url="http://127.0.0.1:8080",
            options=ZenAgentOptions(
                system_prompt="You are an expert Python developer",
                cwd="/home/user/project"
            )
        ):
            print(message)
        ```
    """
    if options is None:
        options = ZenAgentOptions()

    # Use provided transport or create HTTP transport
    if transport is not None:
        chosen_transport = transport
    elif base_url:
        chosen_transport = HTTPTransport(
            base_url=base_url,
            prompt=prompt,
            options=options,
        )
    else:
        raise ValueError("Either base_url or transport must be provided")

    # Connect transport
    await chosen_transport.connect()

    # Create Query to handle control protocol
    is_streaming = not isinstance(prompt, str)
    query_handler = Query(
        transport=chosen_transport,
        is_streaming_mode=is_streaming,
        can_use_tool=options.can_use_tool,
        hooks=None,  # One-shot queries don't support hooks
    )

    try:
        # Start reading messages
        await query_handler.start()

        # Initialize if streaming
        if is_streaming:
            await query_handler.initialize()

        # Stream input if it's an AsyncIterable
        if isinstance(prompt, AsyncIterable) and query_handler._tg:
            query_handler._tg.start_soon(query_handler.stream_input, prompt)

        # Yield parsed messages
        async for data in query_handler.receive_messages():
            yield parse_message(data)

    finally:
        await query_handler.close()


__all__ = ["query"]
