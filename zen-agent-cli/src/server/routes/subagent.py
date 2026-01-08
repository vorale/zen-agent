"""Subagent operation routes for zen-agent server.

This module provides endpoints for listing and running both dynamic
and pre-configured subagents.

Requirements:
- 6.1: List dynamic subagents via GET /subagent
- 6.2: Run dynamic subagent via POST /subagent/{name}/run
- 6.3: List pre-configured subagents via GET /subagent/preconf
- 6.4: Run pre-configured subagent via POST /subagent/preconf/{name}/run
- 6.5: Get async task status via GET /subagent/async/tasks
"""

import time
from fastapi import APIRouter, HTTPException, Request

from src.server.errors import SubagentNotFoundError
from src.server.models import (
    SubagentResponse,
    SubagentListResponse,
    SubagentRunRequest,
    SubagentRunResponse,
    AsyncTaskStatus,
    AsyncTaskSummary,
    AsyncTaskListResponse,
)

router = APIRouter()


def _get_dynamic_orchestrator(request: Request):
    """Get or create the dynamic subagent orchestrator."""
    if not hasattr(request.app.state, "dynamic_orchestrator"):
        return None
    return request.app.state.dynamic_orchestrator


def _get_preconf_registry(request: Request):
    """Get or create the pre-configured subagent registry."""
    if not hasattr(request.app.state, "preconf_registry"):
        return None
    return request.app.state.preconf_registry


@router.get("", response_model=SubagentListResponse)
async def list_dynamic_subagents(request: Request) -> SubagentListResponse:
    """List all dynamic subagents.
    
    Returns a list of dynamically created subagents with their roles and status.
    
    Args:
        request: The FastAPI request object.
    
    Returns:
        SubagentListResponse with list of dynamic subagents.
    """
    orchestrator = _get_dynamic_orchestrator(request)
    
    subagents = []
    
    if orchestrator:
        # Get status from orchestrator
        agent_status = orchestrator.get_agent_status()
        
        for agent_id, status_info in agent_status.items():
            status = status_info.get("status", "idle").lower()
            # Map internal status to API status
            if status in ("created", "loaded", "available"):
                api_status = "idle"
            elif status in ("running", "running_async"):
                api_status = "running"
            elif status in ("completed", "failed"):
                api_status = "completed"
            else:
                api_status = "idle"
            
            subagents.append(SubagentResponse(
                name=agent_id,
                role=status_info.get("role", "Unknown"),
                status=api_status,
                tools=status_info.get("capabilities", []),
            ))
    
    return SubagentListResponse(
        subagents=subagents,
        total=len(subagents),
    )


@router.post("/{name}/run", response_model=SubagentRunResponse)
async def run_dynamic_subagent(
    request: Request,
    name: str,
    run_request: SubagentRunRequest,
) -> SubagentRunResponse:
    """Run a dynamic subagent with the given prompt.
    
    Args:
        request: The FastAPI request object.
        name: Name of the subagent to run.
        run_request: Request containing the prompt.
    
    Returns:
        SubagentRunResponse with the execution result.
    
    Raises:
        HTTPException: 404 if subagent not found, 500 if execution fails.
    """
    orchestrator = _get_dynamic_orchestrator(request)
    
    if not orchestrator:
        raise HTTPException(
            status_code=503,
            detail="Dynamic subagent orchestrator not available"
        )
    
    # Check if subagent exists
    agent_status = orchestrator.get_agent_status(name)
    if not agent_status:
        raise SubagentNotFoundError(name)
    
    try:
        result = await orchestrator.run_subagent(name, run_request.prompt)
        
        # Check if result indicates failure
        if result.startswith("❌"):
            return SubagentRunResponse(
                name=name,
                result=None,
                success=False,
                error=result,
            )
        
        return SubagentRunResponse(
            name=name,
            result=result,
            success=True,
            error=None,
        )
    except Exception as e:
        return SubagentRunResponse(
            name=name,
            result=None,
            success=False,
            error=str(e),
        )


@router.get("/preconf", response_model=SubagentListResponse)
async def list_preconfigured_subagents(request: Request) -> SubagentListResponse:
    """List all pre-configured subagents.
    
    Returns a list of pre-configured subagents loaded from the workspace.
    
    Args:
        request: The FastAPI request object.
    
    Returns:
        SubagentListResponse with list of pre-configured subagents.
    """
    registry = _get_preconf_registry(request)
    
    subagents = []
    
    if registry:
        configs = registry.list_all()
        status_info = registry.get_status()
        
        for name, config in configs.items():
            agent_status = status_info.get(name, {})
            status = agent_status.get("status", "AVAILABLE").lower()
            
            # Map internal status to API status
            if status in ("available",):
                api_status = "idle"
            elif status in ("running",):
                api_status = "running"
            elif status in ("completed", "failed"):
                api_status = "completed"
            else:
                api_status = "idle"
            
            subagents.append(SubagentResponse(
                name=name,
                role=config.description or config.system_prompt[:100],
                status=api_status,
                tools=config.tools or [],
            ))
    
    return SubagentListResponse(
        subagents=subagents,
        total=len(subagents),
    )


@router.post("/preconf/{name}/run", response_model=SubagentRunResponse)
async def run_preconfigured_subagent(
    request: Request,
    name: str,
    run_request: SubagentRunRequest,
) -> SubagentRunResponse:
    """Run a pre-configured subagent with the given prompt.
    
    Args:
        request: The FastAPI request object.
        name: Name of the pre-configured subagent to run.
        run_request: Request containing the prompt.
    
    Returns:
        SubagentRunResponse with the execution result.
    
    Raises:
        HTTPException: 404 if subagent not found, 500 if execution fails.
    """
    registry = _get_preconf_registry(request)
    
    if not registry:
        raise HTTPException(
            status_code=503,
            detail="Pre-configured subagent registry not available"
        )
    
    # Check if subagent exists
    config = registry.get(name)
    if not config:
        raise SubagentNotFoundError(name)
    
    try:
        # Import here to avoid circular imports
        from strands import Agent
        
        # Get the model from app state
        model = getattr(request.app.state, "model", None)
        if not model:
            raise HTTPException(
                status_code=503,
                detail="Model not configured for subagent execution"
            )
        
        # Update status
        registry.update_status(name, "RUNNING")
        
        # Create agent with config
        agent = Agent(
            model=model,
            system_prompt=config.system_prompt,
            tools=config.tools or [],
        )
        
        # Run the agent
        result = await agent.invoke_async(run_request.prompt)
        result_str = str(result)
        
        # Update status
        registry.update_status(name, "COMPLETED")
        
        return SubagentRunResponse(
            name=name,
            result=result_str,
            success=True,
            error=None,
        )
    except Exception as e:
        if registry:
            registry.update_status(name, "FAILED", error=str(e))
        
        return SubagentRunResponse(
            name=name,
            result=None,
            success=False,
            error=str(e),
        )


@router.get("/async/tasks", response_model=AsyncTaskListResponse)
async def get_async_tasks(request: Request) -> AsyncTaskListResponse:
    """Get status of all async subagent tasks.
    
    Returns status information for all background subagent tasks including
    running, completed, and failed tasks.
    
    Args:
        request: The FastAPI request object.
    
    Returns:
        AsyncTaskListResponse with list of tasks and summary counts.
    """
    try:
        from src.hooks.async_subagent_hook import get_deferred_manager
        manager = get_deferred_manager()
    except ImportError:
        return AsyncTaskListResponse(
            tasks=[],
            summary=AsyncTaskSummary(running=0, completed=0, failed=0)
        )
    
    tasks = []
    running_count = 0
    completed_count = 0
    failed_count = 0
    
    current_time = time.time()
    
    for task_id, meta in manager.task_metadata.items():
        status = meta.get("status", "running")
        started_at = meta.get("start_time", current_time)
        elapsed = current_time - started_at
        
        if status == "running":
            running_count += 1
        elif status == "completed":
            completed_count += 1
        elif status in ("error", "failed"):
            status = "error"
            failed_count += 1
        
        tasks.append(AsyncTaskStatus(
            task_id=task_id,
            agent_id=meta.get("agent_id", "unknown"),
            task=meta.get("task", ""),
            status=status,
            started_at=started_at,
            elapsed_seconds=round(elapsed, 1),
            error=meta.get("error"),
        ))
    
    # Sort by started_at descending (newest first)
    tasks.sort(key=lambda t: t.started_at, reverse=True)
    
    return AsyncTaskListResponse(
        tasks=tasks,
        summary=AsyncTaskSummary(
            running=running_count,
            completed=completed_count,
            failed=failed_count,
        )
    )
