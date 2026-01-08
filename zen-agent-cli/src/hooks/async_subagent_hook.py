"""Async Sub-Agent Hook - Run subagents asynchronously without blocking main agent"""

import asyncio
import time
import uuid
from typing import Dict, Any, Optional, Callable
from strands.hooks import HookProvider, BeforeModelCallEvent

# Import status bar for notifications
from src.ui.status_bar import update_subagent_status, notify_subagent_complete


class DeferredToolResultManager:
    """
    Manages deferred tool results for async subagent execution.
    
    Flow:
    1. run_subagent fires background task, returns "task started" immediately
    2. Background task completes, calls add_completed_result()
    3. Before next model call, inject_pending_results() adds the pair to messages
    """
    
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        
        self.pending_tasks: Dict[str, asyncio.Task] = {}
        self.task_metadata: Dict[str, dict] = {}  # task_id -> metadata
        self.completed_results: Dict[str, dict] = {}  # task_id -> {toolUse, toolResult}
        self._status_callbacks: Dict[str, Callable[[dict], None]] = {}  # callback_id -> callback
    
    def add_status_callback(self, callback_id: str, callback: Callable[[dict], None]):
        """Register a callback for status updates.
        
        Args:
            callback_id: Unique identifier for this callback (e.g., session_id)
            callback: Function that receives status event dict
        """
        self._status_callbacks[callback_id] = callback
    
    def remove_status_callback(self, callback_id: str):
        """Remove a status callback.
        
        Args:
            callback_id: The callback identifier to remove
        """
        self._status_callbacks.pop(callback_id, None)
    
    def _notify_status_change(self, task_id: str, status: str, error: Optional[str] = None):
        """Notify all registered callbacks of a status change.
        
        Args:
            task_id: The task that changed status
            status: New status (running, completed, error)
            error: Error message if status is error
        """
        meta = self.task_metadata.get(task_id, {})
        current_time = time.time()
        
        event = {
            "task_id": task_id,
            "agent_id": meta.get("agent_id", "unknown"),
            "task": meta.get("task", ""),
            "status": status,
            "started_at": meta.get("start_time", current_time),
            "elapsed_seconds": round(current_time - meta.get("start_time", current_time), 1),
            "error": error,
        }
        
        # Notify all callbacks (copy list to avoid modification during iteration)
        for callback in list(self._status_callbacks.values()):
            try:
                callback(event)
            except Exception:
                pass  # Don't let callback errors affect the manager
    
    def register_task(self, agent_id: str, task: str, task_coro) -> str:
        """
        Register a background task and start it.
        Returns task_id for tracking.
        """
        import logging
        from pathlib import Path
        
        # Setup file logger
        log_file = Path(".") / "subagent_debug.log"
        file_handler = logging.FileHandler(log_file, mode='a')
        file_handler.setFormatter(logging.Formatter('%(asctime)s - %(message)s'))
        logger = logging.getLogger("subagent_debug")
        logger.setLevel(logging.DEBUG)
        if not logger.handlers:
            logger.addHandler(file_handler)
        
        logger.debug(f"register_task called for agent_id={agent_id}")
        
        task_id = f"subagent_{agent_id}_{int(time.time() * 1000)}"
        
        self.task_metadata[task_id] = {
            "agent_id": agent_id,
            "task": task,
            "start_time": time.time(),
            "status": "running"
        }
        
        logger.debug(f"Task ID: {task_id}")
        
        # Update status bar
        update_subagent_status(agent_id, "running", task, 0)
        
        # Notify SSE callbacks
        self._notify_status_change(task_id, "running")
        
        # Create the async task wrapper
        async def wrapped_task():
            logger.debug(f"wrapped_task starting for {task_id}")
            try:
                result = await task_coro
                logger.debug(f"wrapped_task completed for {task_id}")
                self._on_task_complete(task_id, agent_id, task, result)
            except Exception as e:
                logger.debug(f"wrapped_task error for {task_id}: {e}")
                self._on_task_complete(task_id, agent_id, task, f"Error: {str(e)}", error=True)
        
        # Schedule the task in the current event loop
        try:
            logger.debug(f"Getting running loop...")
            loop = asyncio.get_running_loop()
            logger.debug(f"Got loop, creating task...")
            self.pending_tasks[task_id] = loop.create_task(wrapped_task())
            logger.debug(f"Task created successfully")
        except RuntimeError as e:
            logger.debug(f"No running loop: {e}")
            # No running loop - this shouldn't happen when called from async tool
            try:
                loop = asyncio.get_event_loop()
                self.pending_tasks[task_id] = loop.create_task(wrapped_task())
                logger.debug(f"Task created via get_event_loop")
            except RuntimeError as e2:
                logger.debug(f"Failed to create task: {e2}")
                self.task_metadata[task_id]["status"] = "failed"
                self.task_metadata[task_id]["error"] = "No event loop available"
                update_subagent_status(agent_id, "error", task, 0)
        
        logger.debug(f"Returning task_id: {task_id}")
        return task_id
    
    def _on_task_complete(self, task_id: str, agent_id: str, task: str, result: str, error: bool = False):
        """Called when background task completes"""
        
        elapsed = 0
        error_msg = None
        if task_id in self.task_metadata:
            self.task_metadata[task_id]["status"] = "error" if error else "completed"
            self.task_metadata[task_id]["end_time"] = time.time()
            elapsed = self.task_metadata[task_id]["end_time"] - self.task_metadata[task_id]["start_time"]
            if error:
                error_msg = result
                self.task_metadata[task_id]["error"] = error_msg
        
        # Update status bar and notify
        status = "error" if error else "completed"
        update_subagent_status(agent_id, status, task, elapsed)
        notify_subagent_complete(agent_id, status)
        
        # Notify SSE callbacks
        self._notify_status_change(task_id, status, error_msg)
        
        # Schedule cleanup of completed task metadata after 10 seconds
        # This gives frontend time to receive the final status via SSE/polling
        async def cleanup_task_metadata():
            await asyncio.sleep(10)
            self.task_metadata.pop(task_id, None)
        
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(cleanup_task_metadata())
        except RuntimeError:
            # No running loop, try get_event_loop
            try:
                loop = asyncio.get_event_loop()
                loop.create_task(cleanup_task_metadata())
            except RuntimeError:
                pass  # Can't schedule cleanup, metadata will persist
        
        # Generate a toolUse ID for the pair
        tool_use_id = f"deferred_{task_id}"
        
        # Store the completed result as a toolUse/toolResult pair
        self.completed_results[task_id] = {
            "tool_use": {
                "toolUse": {
                    "toolUseId": tool_use_id,
                    "name": "subagent_result",
                    "input": {
                        "agent_id": agent_id,
                        "task": task[:100] + "..." if len(task) > 100 else task
                    }
                }
            },
            "tool_result": {
                "toolResult": {
                    "toolUseId": tool_use_id,
                    "status": "error" if error else "success",
                    "content": [{"text": result}]
                }
            }
        }
        
        # Clean up pending task
        if task_id in self.pending_tasks:
            del self.pending_tasks[task_id]
    
    def get_and_clear_completed(self) -> list:
        """Get all completed results and clear them"""
        results = list(self.completed_results.values())
        self.completed_results.clear()
        return results
    
    def has_completed_results(self) -> bool:
        """Check if there are completed results waiting to be injected"""
        return len(self.completed_results) > 0
    
    def get_pending_count(self) -> int:
        """Get number of pending tasks"""
        return len(self.pending_tasks)
    
    def get_status(self) -> dict:
        """Get status of all tasks"""
        return {
            "pending": len(self.pending_tasks),
            "completed_waiting": len(self.completed_results),
            "tasks": {
                tid: {
                    "agent_id": meta.get("agent_id"),
                    "status": meta.get("status"),
                    "elapsed": time.time() - meta.get("start_time", time.time())
                }
                for tid, meta in self.task_metadata.items()
            }
        }


class AsyncSubagentHook(HookProvider):
    """
    Hook to inject completed subagent results into context before model calls.
    """
    
    def __init__(self):
        self.deferred_manager = DeferredToolResultManager()
    
    def register_hooks(self, registry):
        """Register hooks with the registry"""
        registry.add_callback(BeforeModelCallEvent, self.on_before_model_call)
    
    def on_before_model_call(self, event: BeforeModelCallEvent):
        """
        Before each model call, inject any completed subagent results.
        """
        if not self.deferred_manager.has_completed_results():
            return
        
        # Get completed results
        completed = self.deferred_manager.get_and_clear_completed()
        
        if not completed:
            return
        
        # Get agent's messages
        agent = event.agent
        messages = agent.messages if hasattr(agent, 'messages') else []
        
        if not messages:
            return
        
        # Inject each completed result as a toolUse/toolResult pair
        for result_pair in completed:
            # Add assistant message with toolUse (announcing result is ready)
            messages.append({
                "role": "assistant",
                "content": [result_pair["tool_use"]]
            })
            # Add user message with toolResult
            messages.append({
                "role": "user",
                "content": [result_pair["tool_result"]]
            })
        
        # Update agent messages
        if hasattr(agent, 'messages'):
            agent.messages = messages


# Global instance for easy access
def get_deferred_manager() -> DeferredToolResultManager:
    """Get the singleton DeferredToolResultManager instance"""
    return DeferredToolResultManager()
