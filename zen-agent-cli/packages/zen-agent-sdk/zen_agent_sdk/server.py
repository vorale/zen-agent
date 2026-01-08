"""Server spawning utilities for the Zen Agent SDK.

This module provides functions to spawn and manage zen-agent server
processes programmatically.
"""

import asyncio
import subprocess
import sys
import time
from pathlib import Path

import httpx


class ZenAgentServer:
    """Represents a spawned zen-agent server process.
    
    Example:
        ```python
        server = await spawn_server(workspace="./my-project")
        try:
            client = ZenAgentClient(server.url)
            # ... use client ...
        finally:
            server.close()
        ```
    """
    
    def __init__(
        self,
        process: subprocess.Popen,
        host: str,
        port: int,
    ):
        """Initialize the server wrapper.
        
        Args:
            process: The subprocess running the server.
            host: The host the server is bound to.
            port: The port the server is bound to.
        """
        self._process = process
        self._host = host
        self._port = port
    
    @property
    def url(self) -> str:
        """Get the server URL."""
        return f"http://{self._host}:{self._port}"
    
    @property
    def host(self) -> str:
        """Get the server host."""
        return self._host
    
    @property
    def port(self) -> int:
        """Get the server port."""
        return self._port
    
    @property
    def pid(self) -> int:
        """Get the server process ID."""
        return self._process.pid
    
    @property
    def is_running(self) -> bool:
        """Check if the server is still running."""
        return self._process.poll() is None
    
    def close(self):
        """Stop the server process."""
        if self._process.poll() is None:
            self._process.terminate()
            try:
                self._process.wait(timeout=5.0)
            except subprocess.TimeoutExpired:
                self._process.kill()
                self._process.wait()
    
    def __enter__(self) -> "ZenAgentServer":
        """Enter context manager."""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Exit context manager."""
        self.close()


async def spawn_server(
    workspace: str | Path = ".",
    host: str = "127.0.0.1",
    port: int = 8080,
    timeout: float = 30.0,
    python_executable: str | None = None,
    zen_agent_path: str | Path | None = None,
) -> ZenAgentServer:
    """Spawn a new zen-agent server process.
    
    This function starts a new server process and waits for it to become
    ready before returning.
    
    Args:
        workspace: The workspace directory for the server.
        host: The host to bind to.
        port: The port to bind to.
        timeout: Maximum time to wait for server to start (seconds).
        python_executable: Python executable to use (defaults to sys.executable).
        zen_agent_path: Path to zen-agent-cli directory (optional).
    
    Returns:
        ZenAgentServer instance wrapping the spawned process.
    
    Raises:
        TimeoutError: If server doesn't start within timeout.
        RuntimeError: If server fails to start.
    
    Example:
        ```python
        server = await spawn_server(workspace="./my-project", port=9000)
        print(f"Server running at {server.url}")
        # ... use server ...
        server.close()
        ```
    """
    workspace = Path(workspace).resolve()
    
    if not workspace.exists():
        raise ValueError(f"Workspace directory does not exist: {workspace}")
    
    python = python_executable or sys.executable
    
    # Build command to run the server
    cmd = [
        python, "-m", "src.cli",
        "serve",
        "--host", host,
        "--port", str(port),
        "--workspace", str(workspace),
    ]
    
    # Determine working directory
    cwd = None
    if zen_agent_path:
        cwd = str(Path(zen_agent_path).resolve())
    
    # Start the server process
    process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=cwd,
    )
    
    # Wait for server to become ready
    server_url = f"http://{host}:{port}"
    start_time = time.time()
    
    async with httpx.AsyncClient() as client:
        while time.time() - start_time < timeout:
            # Check if process died
            if process.poll() is not None:
                stdout, stderr = process.communicate()
                raise RuntimeError(
                    f"Server process exited unexpectedly.\n"
                    f"stdout: {stdout.decode()}\n"
                    f"stderr: {stderr.decode()}"
                )
            
            try:
                response = await client.get(f"{server_url}/health", timeout=1.0)
                if response.status_code == 200:
                    return ZenAgentServer(process, host, port)
            except (httpx.ConnectError, httpx.TimeoutException):
                pass
            
            await asyncio.sleep(0.1)
    
    # Timeout - kill the process
    process.terminate()
    try:
        process.wait(timeout=5.0)
    except subprocess.TimeoutExpired:
        process.kill()
    
    raise TimeoutError(
        f"Server did not start within {timeout} seconds"
    )


async def find_available_port(
    start_port: int = 8080,
    max_attempts: int = 100,
) -> int:
    """Find an available port starting from start_port.
    
    Args:
        start_port: Port to start searching from.
        max_attempts: Maximum number of ports to try.
    
    Returns:
        An available port number.
    
    Raises:
        RuntimeError: If no available port found.
    """
    import socket
    
    for port in range(start_port, start_port + max_attempts):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(("127.0.0.1", port))
                return port
        except OSError:
            continue
    
    raise RuntimeError(
        f"Could not find available port in range {start_port}-{start_port + max_attempts}"
    )


__all__ = ["ZenAgentServer", "spawn_server", "find_available_port"]
