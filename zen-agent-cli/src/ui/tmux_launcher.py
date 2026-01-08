"""tmux launcher for Zen Agent CLI"""

import os
import shutil
import subprocess
import sys


def is_tmux_available() -> bool:
    """Check if tmux is installed"""
    return shutil.which("tmux") is not None


def is_inside_tmux() -> bool:
    """Check if we're running inside a tmux session"""
    return os.environ.get("TMUX") is not None


def launch_in_tmux(session_name: str = "zen-agent") -> bool:
    """
    Launch the CLI inside a new tmux session.
    
    Returns True if successfully launched, False otherwise.
    """
    if not is_tmux_available():
        print("tmux is not installed. Install it with:")
        print("  macOS: brew install tmux")
        print("  Ubuntu: sudo apt install tmux")
        return False
    
    if is_inside_tmux():
        # Already in tmux, no need to launch
        return True
    
    # Get the command to run
    # Use the same Python and script that was used to launch
    python_path = sys.executable
    script_path = os.path.abspath(sys.argv[0])
    
    # Build the command to run inside tmux
    if script_path.endswith(".py"):
        cmd = f"{python_path} {script_path}"
    else:
        # Probably running via entry point
        cmd = " ".join(sys.argv)
    
    try:
        # Check if session already exists
        result = subprocess.run(
            ["tmux", "has-session", "-t", session_name],
            capture_output=True
        )
        
        if result.returncode == 0:
            # Session exists, attach to it
            print(f"Attaching to existing tmux session '{session_name}'...")
            os.execvp("tmux", ["tmux", "attach-session", "-t", session_name])
        else:
            # Create new session
            print(f"Starting zen-agent in tmux session '{session_name}'...")
            os.execvp("tmux", [
                "tmux", "new-session", "-s", session_name, cmd
            ])
        
        return True
        
    except Exception as e:
        print(f"Failed to launch tmux: {e}")
        return False


def ensure_tmux_status_bar():
    """
    Ensure tmux status bar is configured for subagent display.
    Call this at CLI startup when inside tmux.
    """
    if not is_inside_tmux():
        return
    
    try:
        # Configure status bar for better subagent display
        subprocess.run(["tmux", "set", "-g", "status", "on"], capture_output=True)
        subprocess.run(["tmux", "set", "-g", "status-interval", "1"], capture_output=True)
        subprocess.run(["tmux", "set", "-g", "status-right-length", "100"], capture_output=True)
        
        # Set a nice style
        subprocess.run([
            "tmux", "set", "-g", "status-style", "bg=black,fg=white"
        ], capture_output=True)
        subprocess.run([
            "tmux", "set", "-g", "status-right-style", "fg=cyan"
        ], capture_output=True)
        
    except Exception:
        pass  # Silently fail if tmux commands don't work
