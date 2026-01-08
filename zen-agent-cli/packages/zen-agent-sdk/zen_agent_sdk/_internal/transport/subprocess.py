"""Subprocess transport for Zen Agent SDK.

This transport spawns the zen-agent CLI process and communicates
via stdin/stdout using JSON messages.
"""

import asyncio
import json
import logging
import sys
from collections.abc import AsyncIterable, AsyncIterator
from pathlib import Path
from typing import Any

from . import Transport
from ...types import ZenAgentOptions

logger = logging.getLogger(__name__)


class SubprocessTransport(Transport):
    """Transport that spawns zen-agent CLI and communicates via stdin/stdout.
    
    This follows the same pattern as claude-agent-sdk's SubprocessCLITransport,
    enabling bidirectional JSON communication with the agent process.
    """

    def __init__(
        self,
        prompt: str | AsyncIterable[dict[str, Any]],
        options: ZenAgentOptions,
    ):
        """Initialize subprocess transport.
        
        Args:
            prompt: Initial prompt string or async iterable of messages
            options: Agent options including server path, cwd, etc.
        """
        self.prompt = prompt
        self.options = options
        self._process: asyncio.subprocess.Process | None = None
        self._stdin_closed = False

    def _build_command(self) -> list[str]:
        """Build the command to spawn the zen-agent process."""
        # Find the zen-agent CLI
        if self.options.server_path:
            cli_path = Path(self.options.server_path)
        else:
            # Default to python -m src.cli in the zen-agent-cli directory
            cli_path = None
        
        cmd = [sys.executable, "-m", "src.cli"]
        
        # Add streaming mode flag
        cmd.append("--streaming")
        
        # Add working directory
        if self.options.cwd:
            cmd.extend(["--cwd", str(self.options.cwd)])
        
        # Add model if specified
        if self.options.model:
            cmd.extend(["--model", self.options.model])
        
        # Add permission mode
        if self.options.permission_mode:
            cmd.extend(["--permission-mode", self.options.permission_mode])
        
        # Add system prompt
        if self.options.system_prompt:
            cmd.extend(["--system-prompt", self.options.system_prompt])
        
        # Add resume session
        if self.options.resume:
            cmd.extend(["--resume", self.options.resume])
        
        # Add max turns
        if self.options.max_turns:
            cmd.extend(["--max-turns", str(self.options.max_turns)])
        
        # For string prompts, add as argument
        if isinstance(self.prompt, str):
            cmd.extend(["--prompt", self.prompt])
        
        return cmd

    async def connect(self) -> None:
        """Start the zen-agent subprocess."""
        cmd = self._build_command()
        
        # Build environment
        env = dict(self.options.env) if self.options.env else {}
        
        logger.debug(f"Starting subprocess: {' '.join(cmd)}")
        
        self._process = await asyncio.create_subprocess_exec(
            *cmd,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env if env else None,
        )

    async def write(self, data: str) -> None:
        """Write data to the subprocess stdin."""
        if not self._process or not self._process.stdin:
            raise RuntimeError("Transport not connected")
        
        if self._stdin_closed:
            raise RuntimeError("stdin is closed")
        
        self._process.stdin.write(data.encode())
        await self._process.stdin.drain()

    async def read_messages(self) -> AsyncIterator[dict[str, Any]]:
        """Read JSON messages from subprocess stdout."""
        if not self._process or not self._process.stdout:
            raise RuntimeError("Transport not connected")
        
        buffer = ""
        
        while True:
            try:
                chunk = await self._process.stdout.read(4096)
                if not chunk:
                    break
                
                buffer += chunk.decode()
                
                # Process complete lines
                while "\n" in buffer:
                    line, buffer = buffer.split("\n", 1)
                    line = line.strip()
                    
                    if not line:
                        continue
                    
                    try:
                        message = json.loads(line)
                        yield message
                    except json.JSONDecodeError as e:
                        logger.warning(f"Failed to parse JSON: {e}")
                        # Yield as raw text message
                        yield {"type": "text", "content": line}
                        
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error reading from subprocess: {e}")
                yield {"type": "error", "error": str(e)}
                break

    async def close(self) -> None:
        """Close the subprocess."""
        if self._process:
            if self._process.stdin and not self._stdin_closed:
                self._process.stdin.close()
                self._stdin_closed = True
            
            # Give process time to exit gracefully
            try:
                await asyncio.wait_for(self._process.wait(), timeout=5.0)
            except asyncio.TimeoutError:
                self._process.terminate()
                try:
                    await asyncio.wait_for(self._process.wait(), timeout=2.0)
                except asyncio.TimeoutError:
                    self._process.kill()
            
            self._process = None

    def is_ready(self) -> bool:
        """Check if subprocess is running."""
        return self._process is not None and self._process.returncode is None

    async def end_input(self) -> None:
        """Close stdin to signal end of input."""
        if self._process and self._process.stdin and not self._stdin_closed:
            self._process.stdin.close()
            self._stdin_closed = True


__all__ = ["SubprocessTransport"]
