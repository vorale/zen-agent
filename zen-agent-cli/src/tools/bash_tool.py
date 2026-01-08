"""Bash execution tool for Research Agent"""

import subprocess
from strands import tool


@tool
def bash(command: str, workspace_dir: str = "./workspace") -> str:
    """Execute bash command
    
    Args:
        command: Bash command to execute
        workspace_dir: Working directory for command execution
    
    Returns:
        Command output (stdout + stderr)
    """
    # Block some commands - use ripgrep_search instead for basic searches
    blocked_patterns = ['ack', 'ag']
    command_lower = command.lower()
    
    for pattern in blocked_patterns:
        if pattern in command_lower:
            return f"Error: '{pattern}' commands are blocked. Use ripgrep_search() or ripgrep_files() instead for better performance."
    
    try:
        result = subprocess.run(
            command,
            shell=True,
            cwd=workspace_dir,
            capture_output=True,
            text=True,
            timeout=30
        )
        
        output = []
        if result.stdout:
            output.append(f"stdout:\n{result.stdout}")
        if result.stderr:
            output.append(f"stderr:\n{result.stderr}")
        if result.returncode != 0:
            output.append(f"Exit code: {result.returncode}")
        
        return "\n".join(output) if output else "Command executed successfully (no output)"
    
    except subprocess.TimeoutExpired:
        return "Error: Command timed out (30s limit)"
    except Exception as e:
        return f"Error executing command: {e}"
