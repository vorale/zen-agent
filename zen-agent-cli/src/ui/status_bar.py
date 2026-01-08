"""Sticky Status Bar for Subagent Status using tmux"""

import os
import shutil
import subprocess
import threading
import time
from typing import Dict, Optional, Callable
from rich.console import Console


def is_tmux_available() -> bool:
    """Check if tmux is installed"""
    return shutil.which("tmux") is not None


def is_inside_tmux() -> bool:
    """Check if we're running inside a tmux session"""
    return os.environ.get("TMUX") is not None


def run_tmux_command(args: list[str]) -> bool:
    """Run a tmux command, return True if successful"""
    try:
        result = subprocess.run(
            ["tmux"] + args,
            capture_output=True,
            text=True,
            timeout=5
        )
        return result.returncode == 0
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return False


class SubagentStatusBar:
    """
    A sticky status bar that shows subagent status.
    
    Uses tmux status-right when running inside tmux for a true sticky bar.
    Falls back to inline printing when not in tmux.
    """
    
    _instance: Optional['SubagentStatusBar'] = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        
        self.console = Console()
        self.subagents: Dict[str, dict] = {}  # agent_id -> status info
        self._lock = threading.Lock()
        self._on_complete_callback: Optional[Callable] = None
        self._update_thread: Optional[threading.Thread] = None
        self._running = False
        self._last_line_len = 0
        
        # tmux state
        self._use_tmux = is_inside_tmux()
        self._original_status_right: Optional[str] = None
        self._tmux_initialized = False
    
    def _init_tmux(self):
        """Initialize tmux status bar settings"""
        if not self._use_tmux or self._tmux_initialized:
            return
        
        # Save original status-right
        try:
            result = subprocess.run(
                ["tmux", "show-option", "-gv", "status-right"],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0:
                self._original_status_right = result.stdout.strip()
        except Exception:
            self._original_status_right = ""
        
        # Enable status bar and set refresh interval
        run_tmux_command(["set", "-g", "status", "on"])
        run_tmux_command(["set", "-g", "status-interval", "1"])
        run_tmux_command(["set", "-g", "status-right-length", "100"])
        
        self._tmux_initialized = True
    
    def _restore_tmux(self):
        """Restore original tmux status bar"""
        if not self._use_tmux or not self._tmux_initialized:
            return
        
        if self._original_status_right is not None:
            run_tmux_command(["set", "-g", "status-right", self._original_status_right])
    
    def set_on_complete_callback(self, callback: Callable[[str, str], None]):
        """Set callback for when a subagent completes. Args: (agent_id, status)"""
        self._on_complete_callback = callback
    
    def update_status(self, agent_id: str, status: str, task: str = "", elapsed: float = 0):
        """Update the status of a subagent"""
        with self._lock:
            old_status = self.subagents.get(agent_id, {}).get("status")
            
            self.subagents[agent_id] = {
                "status": status,
                "task": task[:50] + "..." if len(task) > 50 else task,
                "elapsed": elapsed,
                "start_time": self.subagents.get(agent_id, {}).get("start_time", time.time()),
                "updated_at": time.time()
            }
            
            # Start the update loop if we have running agents
            if status == "running" and not self._running:
                self._start_status_updates()
            
            # Immediate update
            self._update_display()
            
            # Trigger callback and notification if status changed to completed
            if old_status != status and status in ["completed", "error"]:
                # Stop updates first to clear the line
                running_count = sum(1 for s in self.subagents.values() if s["status"] == "running")
                if running_count == 0:
                    self._stop_status_updates()
                
                if self._on_complete_callback:
                    try:
                        self._on_complete_callback(agent_id, status)
                    except Exception:
                        pass
    
    def remove_agent(self, agent_id: str):
        """Remove an agent from the status bar"""
        with self._lock:
            if agent_id in self.subagents:
                del self.subagents[agent_id]
            
            # Update display
            self._update_display()
            
            # Stop updates if no running agents
            running_count = sum(1 for s in self.subagents.values() if s["status"] == "running")
            if running_count == 0:
                self._stop_status_updates()
    
    def clear_completed(self):
        """Remove all completed/error agents from status bar"""
        with self._lock:
            to_remove = [
                aid for aid, info in self.subagents.items()
                if info["status"] in ["completed", "error"]
            ]
            for aid in to_remove:
                del self.subagents[aid]
            
            self._update_display()
    
    def _start_status_updates(self):
        """Start the background status update loop"""
        if self._running:
            return
        
        self._running = True
        
        # Initialize tmux if available
        if self._use_tmux:
            self._init_tmux()
        
        def update_loop():
            while self._running:
                self._update_display()
                time.sleep(1.0)  # Update every second
        
        self._update_thread = threading.Thread(target=update_loop, daemon=True)
        self._update_thread.start()
    
    def _stop_status_updates(self):
        """Stop the background status update loop"""
        self._running = False
        
        if self._use_tmux:
            self._restore_tmux()
        else:
            self._clear_inline()
    
    def _update_display(self):
        """Update the status display (tmux or inline)"""
        if self._use_tmux:
            self._update_tmux_status()
        else:
            self._update_inline_status()
    
    def _build_status_text(self) -> str:
        """Build the status text string"""
        with self._lock:
            running_agents = {
                aid: info for aid, info in self.subagents.items()
                if info["status"] == "running"
            }
            
            if not running_agents:
                return ""
            
            parts = []
            for agent_id, info in running_agents.items():
                elapsed = time.time() - info.get("start_time", time.time())
                parts.append(f"⏳ {agent_id} ({elapsed:.0f}s)")
            
            return " │ ".join(parts)
    
    def _update_tmux_status(self):
        """Update tmux status-right with subagent status"""
        status_text = self._build_status_text()
        
        if status_text:
            # Format for tmux with colors
            # tmux uses #[fg=colour] syntax
            tmux_status = f"#[fg=cyan]🤖 [{status_text}]#[default]"
            run_tmux_command(["set", "-g", "status-right", tmux_status])
        else:
            # Restore original or clear
            if self._original_status_right:
                run_tmux_command(["set", "-g", "status-right", self._original_status_right])
            else:
                run_tmux_command(["set", "-g", "status-right", ""])
    
    def _update_inline_status(self):
        """Update inline status (fallback when not in tmux)"""
        import sys
        
        status_text = self._build_status_text()
        
        if not status_text:
            self._clear_inline()
            return
        
        line = f"\033[36m[🤖 Subagents: {status_text}]\033[0m"
        
        # Clear previous line and print new one
        clear_str = "\r" + " " * self._last_line_len + "\r"
        sys.stdout.write(clear_str + line)
        sys.stdout.flush()
        
        # Store length for next clear
        self._last_line_len = len(f"[🤖 Subagents: {status_text}]") + 2
    
    def _clear_inline(self):
        """Clear the inline status line"""
        import sys
        if self._last_line_len > 0:
            sys.stdout.write("\r" + " " * self._last_line_len + "\r")
            sys.stdout.flush()
            self._last_line_len = 0
    
    def print_notification(self, agent_id: str, status: str):
        """Print a notification when subagent completes"""
        # Clear any inline status first
        if not self._use_tmux:
            self._clear_inline()
        
        if status == "completed":
            self.console.print(
                f"\n[bold green]🔔 Sub-agent '{agent_id}' completed![/bold green]"
            )
            self.console.print(
                "[dim]   Result ready for next interaction.[/dim]\n"
            )
        elif status == "error":
            self.console.print(
                f"\n[bold red]⚠️ Sub-agent '{agent_id}' failed![/bold red]"
            )
            self.console.print(
                "[dim]   Check error details in next response.[/dim]\n"
            )
    
    def get_status_line(self) -> str:
        """Get a simple one-line status string"""
        with self._lock:
            if not self.subagents:
                return ""
            
            parts = []
            for agent_id, info in self.subagents.items():
                status = info["status"]
                elapsed = time.time() - info.get("start_time", time.time())
                if status == "running":
                    parts.append(f"⏳{agent_id} ({elapsed:.0f}s)")
                elif status == "completed":
                    parts.append(f"✅{agent_id}")
                elif status == "error":
                    parts.append(f"❌{agent_id}")
            
            if parts:
                return f"[Subagents: {' | '.join(parts)}]"
            return ""
    
    def has_running_agents(self) -> bool:
        """Check if there are any running agents"""
        with self._lock:
            return any(info["status"] == "running" for info in self.subagents.values())
    
    def is_using_tmux(self) -> bool:
        """Check if we're using tmux for status display"""
        return self._use_tmux


# Global instance
_status_bar: Optional[SubagentStatusBar] = None


def get_status_bar() -> SubagentStatusBar:
    """Get the singleton status bar instance"""
    global _status_bar
    if _status_bar is None:
        _status_bar = SubagentStatusBar()
    return _status_bar


def update_subagent_status(agent_id: str, status: str, task: str = "", elapsed: float = 0):
    """Convenience function to update subagent status (non-blocking)"""
    import threading
    
    def do_update():
        try:
            get_status_bar().update_status(agent_id, status, task, elapsed)
        except Exception:
            pass  # Ignore status bar errors
    
    # Run in background thread to avoid blocking
    thread = threading.Thread(target=do_update, daemon=True)
    thread.start()


def notify_subagent_complete(agent_id: str, status: str):
    """Print notification when subagent completes"""
    get_status_bar().print_notification(agent_id, status)
