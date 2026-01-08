"""Dynamic Sub-Agent Orchestrator - Simplified coordination logic"""

import json
import os
import time
from typing import Dict, List, Any, Optional, TYPE_CHECKING
from .agent_factory import DynamicAgentFactory

if TYPE_CHECKING:
    from src.session.zen_session_manager import ZenSessionManager


class DynamicSubAgentOrchestrator:
    """Orchestrates dynamic sub-agent creation with session persistence.

    Supports optional ZenSessionManager integration for:
    - Shared session across main agent and subagents
    - Unique subagent IDs with hash for concurrent execution
    - Subagent hierarchy tracking
    - S3 JSONL persistence for claudecodeui
    """

    # Verbosity levels control output behavior
    # "low" = minimal output, no auto-save files
    # "normal" = moderate output, save only large results
    # "high" = full output, save all results (default legacy behavior)
    verbosity_level: str = "normal"

    def __init__(
        self,
        base_model,
        workspace_dir: str = ".",
        main_session_id: str = None,
        tools: List = None,
        session_manager: Optional["ZenSessionManager"] = None,
    ):
        """Initialize the orchestrator.

        Args:
            base_model: The base model for agent creation
            workspace_dir: Working directory for subagent artifacts
            main_session_id: Session ID (used if no session_manager provided)
            tools: List of tools to share with subagents
            session_manager: Optional ZenSessionManager for session persistence
        """
        self.base_model = base_model
        self.workspace_dir = workspace_dir
        self.tools = tools or []
        self.session_manager = session_manager

        # Use session_manager's session_id if available, otherwise generate one
        if session_manager:
            self.main_session_id = session_manager.session_id
        else:
            self.main_session_id = main_session_id or str(int(time.time() * 1000))

        self.agent_factory = DynamicAgentFactory(
            base_model,
            workspace_dir,
            tools,
            session_manager=session_manager,
        )
        self.agent_status = {}
        self.created_agents = {}
        self.context_dir = os.path.join(workspace_dir, ".subagents", "context")
        os.makedirs(self.context_dir, exist_ok=True)
    
    @classmethod
    def set_verbosity(cls, level: str):
        """Set verbosity level: 'low', 'normal', or 'high'"""
        if level in ("low", "normal", "high"):
            cls.verbosity_level = level
    
    @classmethod
    def get_verbosity(cls) -> str:
        """Get current verbosity level"""
        return cls.verbosity_level
    
    async def create_subagent(
        self,
        agent_id: str,
        role_description: str,
        capabilities: List[str] = None,
    ) -> str:
        """Create a single sub-agent with specified role.

        If session_manager is configured, generates a unique subagent ID
        with hash suffix and registers it in the session hierarchy.

        Args:
            agent_id: Base name for the subagent (e.g., "researcher")
            role_description: Description of the agent's role
            capabilities: List of capabilities for the agent

        Returns:
            Status message indicating success or failure
        """
        capabilities = capabilities or []

        # Generate unique subagent ID if session_manager is available
        original_name = agent_id
        if self.session_manager:
            from src.session.zen_session_manager import generate_subagent_id
            agent_id = generate_subagent_id(original_name)

        try:
            # Create the agent with unique ID
            agent = await self.agent_factory.create_agent(
                agent_id=agent_id,
                role_description=role_description,
                capabilities=capabilities,
            )

            # Store agent
            self.created_agents[agent_id] = agent

            # Register in session hierarchy if session_manager available
            if self.session_manager:
                self.session_manager.register_subagent(
                    subagent_id=agent_id,
                    subagent_name=original_name,
                    parent_agent_id="main",
                    created_by_task=role_description,
                )

            # Track status
            self.agent_status[agent_id] = {
                "status": "CREATED",
                "role": role_description,
                "capabilities": capabilities,
                "original_name": original_name,
                "created_at": time.time(),
            }

            # Save context
            self._save_context()

            return (
                f"✅ Created sub-agent '{agent_id}' as {role_description}\n"
                f"   Original name: {original_name}\n"
                f"   Capabilities: {', '.join(capabilities) if capabilities else 'general'}\n"
                f"   Role files: .subagents/{agent_id}/"
            )

        except Exception as e:
            return f"❌ Failed to create sub-agent '{agent_id}': {str(e)}"
    
    async def run_subagent(self, agent_id: str, task: str) -> str:
        """Run a previously created sub-agent on a task (synchronous version)"""
        
        # If agent not in memory, try to load it
        if agent_id not in self.created_agents:
            loaded = await self._load_existing_agent(agent_id)
            if not loaded:
                return f"❌ Sub-agent '{agent_id}' not found. Create it first."
        
        agent = self.created_agents[agent_id]
        
        try:
            self.agent_status[agent_id]["status"] = "RUNNING"
            self.agent_status[agent_id]["current_task"] = task
            self._save_context()
            
            # Wrap task with artifact-saving reminder
            enhanced_task = self._enhance_task_with_artifact_instructions(task)
            
            # Run the agent
            result = await agent.invoke_async(enhanced_task)
            result_str = str(result)
            
            # Update status
            self.agent_status[agent_id]["status"] = "COMPLETED"
            self._save_context()
            
            # Verbosity-controlled result handling
            # low: never save to file, return truncated inline
            # normal: save only if >2000 chars
            # high: save if >200 chars (legacy behavior)
            save_threshold = {"low": float('inf'), "normal": 2000, "high": 200}
            threshold = save_threshold.get(self.verbosity_level, 200)
            
            if len(result_str) > threshold and threshold != float('inf'):
                result_file = os.path.join(
                    self.workspace_dir, 
                    f"{agent_id}_result_{int(time.time())}.md"
                )
                with open(result_file, "w") as f:
                    f.write(f"# Task\n{task}\n\n# Result\n{result_str}")
                
                self.agent_status[agent_id]["last_result_file"] = result_file
                self._save_context()
                
                return f"{result_str[:200]}...\n\n[Full result saved to: {result_file}]"
            
            # For low verbosity, truncate long results without saving
            if self.verbosity_level == "low" and len(result_str) > 500:
                return f"{result_str[:500]}...\n\n[Result truncated - use /nag normal to save full results]"
            
            return result_str
            
        except Exception as e:
            self.agent_status[agent_id]["status"] = "FAILED"
            self.agent_status[agent_id]["error"] = str(e)
            self._save_context()
            return f"❌ Sub-agent '{agent_id}' failed: {str(e)}"
    
    async def run_subagent_async(self, agent_id: str, task: str) -> str:
        """
        Fire a background task to run subagent, return immediately.
        The actual result will be injected later via AsyncSubagentHook.
        """
        from src.hooks.async_subagent_hook import get_deferred_manager
        
        # If agent not in memory, try to load it
        if agent_id not in self.created_agents:
            loaded = await self._load_existing_agent(agent_id)
            if not loaded:
                return f"❌ Sub-agent '{agent_id}' not found. Create it first."
        
        agent = self.created_agents[agent_id]
        
        # Update status
        self.agent_status[agent_id]["status"] = "RUNNING_ASYNC"
        self.agent_status[agent_id]["current_task"] = task
        self._save_context()
        
        # Wrap task with artifact-saving reminder
        enhanced_task = self._enhance_task_with_artifact_instructions(task)
        
        # Create the coroutine for the actual work
        async def do_work():
            try:
                result = await agent.invoke_async(enhanced_task)
                result_str = str(result)
                
                self.agent_status[agent_id]["status"] = "COMPLETED"
                self._save_context()
                
                # Verbosity-controlled result handling
                save_threshold = {"low": float('inf'), "normal": 2000, "high": 200}
                threshold = save_threshold.get(self.verbosity_level, 200)
                
                if len(result_str) > threshold and threshold != float('inf'):
                    result_file = os.path.join(
                        self.workspace_dir, 
                        f"{agent_id}_result_{int(time.time())}.md"
                    )
                    with open(result_file, "w") as f:
                        f.write(f"# Task\n{task}\n\n# Result\n{result_str}")
                    
                    self.agent_status[agent_id]["last_result_file"] = result_file
                    self._save_context()
                    
                    return f"{result_str[:200]}...\n\n[Full result saved to: {result_file}]"
                
                if self.verbosity_level == "low" and len(result_str) > 500:
                    return f"{result_str[:500]}...\n\n[Result truncated]"
                
                return result_str
                
            except Exception as e:
                self.agent_status[agent_id]["status"] = "FAILED"
                self.agent_status[agent_id]["error"] = str(e)
                self._save_context()
                return f"❌ Sub-agent '{agent_id}' failed: {str(e)}"
        
        # Register the task with deferred manager
        deferred_manager = get_deferred_manager()
        task_id = deferred_manager.register_task(agent_id, task, do_work())
        
        return f"🚀 Sub-agent '{agent_id}' started in background (task: {task_id}).\n" \
               f"   The result will be delivered when ready.\n" \
               f"   You can continue with other work."
    
    def list_subagents(self) -> str:
        """List all created sub-agents from .subagents folder and session.

        Parses metadata.json for role information and handles both old
        and new DPML format gracefully. For new format, also displays
        DPML version if available. If session_manager is available,
        also shows session hierarchy info.

        Returns:
            Formatted string listing all subagents with their roles and status
        """
        subagents_dir = os.path.join(self.workspace_dir, ".subagents")

        # Collect subagents from session hierarchy if available
        session_subagents = {}
        if self.session_manager:
            session_subagents = self.session_manager.get_subagent_hierarchy()

        if not os.path.exists(subagents_dir) and not session_subagents:
            return "No sub-agents created yet."

        lines = ["Sub-agents:"]

        # List from filesystem
        if os.path.exists(subagents_dir):
            for item in os.listdir(subagents_dir):
                item_path = os.path.join(subagents_dir, item)
                if os.path.isdir(item_path) and item != "context":
                    metadata_file = os.path.join(item_path, "metadata.json")
                    role = "Unknown"
                    dpml_version = None

                    if os.path.exists(metadata_file):
                        try:
                            with open(metadata_file, encoding="utf-8") as f:
                                meta = json.load(f)
                                role = meta.get("role", "Unknown")
                                dpml_version = meta.get("dpml_version")
                        except (json.JSONDecodeError, IOError):
                            pass

                    status = self.agent_status.get(item, {}).get("status", "AVAILABLE")

                    # Check if this is in session hierarchy
                    session_info = session_subagents.get(item, {})
                    original_name = session_info.get("name", "")

                    if dpml_version:
                        line = f"  - {item}: {role} [{status}] (DPML v{dpml_version})"
                    else:
                        line = f"  - {item}: {role} [{status}]"

                    if original_name:
                        line += f" (name: {original_name})"

                    lines.append(line)

        # List session-only subagents (not on filesystem)
        for agent_id, info in session_subagents.items():
            if not os.path.exists(os.path.join(subagents_dir, agent_id)):
                name = info.get("name", "unknown")
                parent = info.get("parent", "main")
                lines.append(f"  - {agent_id}: {name} [SESSION] (parent: {parent})")

        if len(lines) == 1:
            return "No sub-agents created yet."

        return "\n".join(lines)
    
    def get_agent_status(self, agent_id: Optional[str] = None) -> Dict[str, Any]:
        """Get status of sub-agents"""
        if agent_id:
            return self.agent_status.get(agent_id, {})
        return self.agent_status
    
    def _enhance_task_with_artifact_instructions(self, task: str) -> str:
        """Enhance task with artifact-saving instructions based on verbosity.
        
        Args:
            task: The original task description
            
        Returns:
            Enhanced task (or original if low verbosity)
        """
        # Skip artifact instructions in low verbosity mode
        if self.verbosity_level == "low":
            return task
        
        artifact_keywords = [
            "write", "create", "generate", "produce", "draft", "compose",
            "article", "document", "report", "guide", "tutorial", "book",
            "code", "script", "file", "content"
        ]
        
        task_lower = task.lower()
        likely_produces_artifact = any(kw in task_lower for kw in artifact_keywords)
        
        if likely_produces_artifact and self.verbosity_level == "high":
            return f"""{task}

IMPORTANT: After generating the content, you MUST save it to a file:
1. Use workspace_write_file to save the generated content
2. Choose a descriptive filename (e.g., for an article about "X", use "x_article.md")
3. Confirm the saved file path in your response
Do NOT just return the content as text - save it to a file first."""
        
        return task

    def _save_context(self):
        """Save sub-agent context to file"""
        
        context_data = {
            "timestamp": time.time(),
            "main_session_id": self.main_session_id,
            "agents": self.agent_status
        }
        
        context_file = os.path.join(self.context_dir, "subagent_context.json")
        with open(context_file, "w") as f:
            json.dump(context_data, f, indent=2)
    
    async def _load_existing_agent(self, agent_id: str) -> bool:
        """Load an existing agent from .subagents folder using role_creator.
        
        Configures ResourceManager for the subagent directory and uses
        RoleLoader with semantic rendering to load the role content.
        
        Reference Resolution Priority:
            When resolving references (e.g., @!thought://agent-id), the system
            checks locations in this order:
            1. current_role_path (set by RoleLoader to the role's directory)
            2. project_path (the subagent directory)
            3. user_path (if configured)
            4. package_path (if configured)
            
            This ensures subagent-specific resources are found first (Req 4.3).
        
        Args:
            agent_id: The identifier of the agent to load
            
        Returns:
            True if the agent was loaded successfully, False otherwise
        """
        from pathlib import Path
        from strands import Agent
        from src.role_creator import (
            RoleLoader,
            DPMLParser,
            SemanticRenderer,
            ResourceManager,
            ResourceNotFoundError,
        )
        
        agent_dir = Path(self.workspace_dir) / ".subagents" / agent_id
        metadata_file = agent_dir / "metadata.json"
        
        if not agent_dir.exists():
            return False
        
        try:
            # Configure ResourceManager with subagent directory as project_path
            # This ensures references resolve to subagent files first (Requirement 4.3)
            # The subagent directory structure is:
            # .subagents/{agent_id}/role/{agent_id}/{agent_id}.role.md
            # ResourceManager expects: {project_path}/role/{role_id}/{role_id}.role.md
            resource_manager = ResourceManager(project_path=agent_dir)
            parser = DPMLParser()
            renderer = SemanticRenderer(render_mode="semantic")
            
            loader = RoleLoader(resource_manager, parser, renderer)
            
            try:
                loaded_role = loader.load_role(agent_id)
                role_content = loaded_role.content
            except ResourceNotFoundError:
                # Fall back to reading raw file if DPML loading fails
                # Try multiple possible locations
                possible_paths = [
                    agent_dir / "role" / f"{agent_id}.role.md",  # New flat structure
                    agent_dir / "role" / agent_id / f"{agent_id}.role.md",  # Nested structure
                    agent_dir / f"{agent_id}.role.md",  # Legacy root location
                ]
                
                role_content = None
                for role_file in possible_paths:
                    if role_file.exists():
                        try:
                            role_content = role_file.read_text(encoding="utf-8")
                            break
                        except Exception:
                            continue
                
                if not role_content:
                    return False
            
            # Read metadata for status tracking
            role_description = "Unknown"
            capabilities = []
            if metadata_file.exists():
                with open(metadata_file, "r", encoding="utf-8") as f:
                    meta = json.load(f)
                    role_description = meta.get("role", "Unknown")
                    capabilities = meta.get("capabilities", [])
            
            # Create agent with silent callback and shared tools
            # Pass session_manager if available for session persistence
            agent_kwargs = {
                "model": self.base_model,
                "system_prompt": role_content,
                "tools": self.tools,
                "callback_handler": None,  # Disable streaming output
            }

            if self.session_manager:
                agent_kwargs["session_manager"] = self.session_manager
                agent_kwargs["agent_id"] = agent_id

            agent = Agent(**agent_kwargs)

            # Store in memory
            self.created_agents[agent_id] = agent
            self.agent_status[agent_id] = {
                "status": "LOADED",
                "role": role_description,
                "capabilities": capabilities,
                "loaded_at": time.time(),
            }

            return True

        except Exception as e:
            print(f"Error loading agent {agent_id}: {e}")
            return False
