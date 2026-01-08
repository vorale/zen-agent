# Create Subagent Testing Guide

This guide explains how to test the `create_subagent` tool independently from the CLI and agent logic.

## Overview

The `create_subagent` tool creates specialized sub-agents using the Nuwa/PromptX methodology. It involves:

1. `DynamicAgentFactory` - Creates agents with DPML role generation
2. `DynamicSubAgentOrchestrator` - Coordinates agent creation and execution
3. `role_creator` module - Parses and renders DPML content

## Quick Start

Run the test script:
```bash
uv run python test_create_subagent.py
```

## Component Architecture

```
create_subagent (tool)
    └── DynamicSubAgentOrchestrator
            └── DynamicAgentFactory
                    ├── _nuwa_generate_role() → Uses LLM to generate DPML
                    ├── _parse_dpml_response() → Uses DPMLParser
                    ├── _save_agent_artifacts() → Creates directory structure
                    └── _try_load_existing_role() → Uses RoleLoader
```

## Testing Without LLM Calls

The key to testing `create_subagent` without actual LLM calls is mocking the Nuwa agent:

```python
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from dynamic_agents.agent_factory import DynamicAgentFactory

# Mock DPML response
mock_response = """
<role>
<personality>
# test-agent - Test Agent
I am a test agent.
</personality>

<principle>
## Workflow
1. Step one
2. Step two
</principle>

<knowledge>
## Capabilities
- Testing
</knowledge>
</role>

<thought>
<exploration>
What should be tested?
</exploration>
</thought>

<execution>
<process>
1. Run tests
2. Report results
</process>
</execution>
"""

async def test_create_agent():
    mock_model = MagicMock()
    factory = DynamicAgentFactory(
        base_model=mock_model,
        workspace_dir="/tmp/test"
    )
    
    with patch.object(factory, '_get_nuwa_agent') as mock_get_nuwa:
        mock_nuwa = MagicMock()
        mock_nuwa.invoke_async = AsyncMock(return_value=mock_response)
        mock_get_nuwa.return_value = mock_nuwa
        
        agent = await factory.create_agent(
            agent_id="test-agent",
            role_description="Test Agent",
            capabilities=["testing"]
        )
        
        print(f"Agent created: {agent is not None}")

asyncio.run(test_create_agent())
```

## Testing Individual Components

### 1. Test DPML Parser Integration

```python
from role_creator import DPMLParser, DPMLPrinter

parser = DPMLParser()
printer = DPMLPrinter()

# Parse DPML content
sample = """
<role>
<personality>Test personality</personality>
<principle>Test principle</principle>
<knowledge>Test knowledge</knowledge>
</role>
"""

parsed = parser.parse_role_document(sample)
print(f"Personality: {parsed.personality is not None}")
print(f"Principle: {parsed.principle is not None}")
print(f"Knowledge: {parsed.knowledge is not None}")

# Extract specific tags
thought = parser.extract_tag_content(sample, "thought")
execution = parser.extract_tag_content(sample, "execution")
```

### 2. Test Directory Structure Creation

```python
import tempfile
import json
from pathlib import Path

with tempfile.TemporaryDirectory() as temp_dir:
    temp_path = Path(temp_dir)
    
    agent_id = "test-agent"
    agent_dir = temp_path / ".subagents" / agent_id
    role_dir = agent_dir / "role"
    thought_dir = agent_dir / "thought"
    execution_dir = agent_dir / "execution"
    
    # Create structure
    for d in [role_dir, thought_dir, execution_dir]:
        d.mkdir(parents=True, exist_ok=True)
    
    # Create files
    role_file = role_dir / f"{agent_id}.role.md"
    role_file.write_text("<role><personality>Test</personality></role>")
    
    metadata = {"agent_id": agent_id, "dpml_version": "1.0"}
    (agent_dir / "metadata.json").write_text(json.dumps(metadata))
    
    # Verify
    print(f"Structure created: {agent_dir.exists()}")
```

### 3. Test Role Loading from Subagent Directory

```python
from role_creator import ResourceManager, RoleLoader, DPMLParser, SemanticRenderer
from pathlib import Path
import tempfile

with tempfile.TemporaryDirectory() as temp_dir:
    temp_path = Path(temp_dir)
    
    # Create subagent structure
    agent_id = "test-loader"
    agent_dir = temp_path / agent_id
    role_dir = agent_dir / "role" / agent_id
    thought_dir = role_dir / "thought"
    
    role_dir.mkdir(parents=True)
    thought_dir.mkdir()
    
    # Create role with reference
    role_content = f"""
<role>
<personality>
Test role
@!thought://{agent_id}
</personality>
</role>
"""
    (role_dir / f"{agent_id}.role.md").write_text(role_content)
    
    # Create thought file
    thought_content = "<thought><exploration>Test thought</exploration></thought>"
    (thought_dir / f"{agent_id}.thought.md").write_text(thought_content)
    
    # Load using role_creator
    resource_manager = ResourceManager(project_path=agent_dir)
    parser = DPMLParser()
    renderer = SemanticRenderer()
    loader = RoleLoader(resource_manager, parser, renderer)
    
    loaded = loader.load_role(agent_id)
    print(f"References loaded: {loaded.references_loaded}")
    print(f"Content length: {len(loaded.content)}")
```

### 4. Test Orchestrator List Subagents

```python
from dynamic_agents.orchestrator import DynamicSubAgentOrchestrator
from unittest.mock import MagicMock
import tempfile
import json
from pathlib import Path

with tempfile.TemporaryDirectory() as temp_dir:
    temp_path = Path(temp_dir)
    
    # Create mock subagents
    for agent_id in ["agent-one", "agent-two"]:
        agent_dir = temp_path / ".subagents" / agent_id
        agent_dir.mkdir(parents=True)
        
        metadata = {"agent_id": agent_id, "role": f"Test {agent_id}", "dpml_version": "1.0"}
        (agent_dir / "metadata.json").write_text(json.dumps(metadata))
    
    # Test listing
    orchestrator = DynamicSubAgentOrchestrator(
        base_model=MagicMock(),
        workspace_dir=str(temp_path)
    )
    
    result = orchestrator.list_subagents()
    print(result)
```

### 5. Test Full Create Subagent Flow (with Mock)

```python
import asyncio
from dynamic_agents.orchestrator import DynamicSubAgentOrchestrator
from unittest.mock import AsyncMock, MagicMock, patch
import tempfile
from pathlib import Path

async def test_create():
    with tempfile.TemporaryDirectory() as temp_dir:
        orchestrator = DynamicSubAgentOrchestrator(
            base_model=MagicMock(),
            workspace_dir=temp_dir
        )
        
        mock_response = """
<role>
<personality># researcher - Research Agent</personality>
<principle>## Workflow\n1. Research</principle>
<knowledge>## Capabilities\n- Research</knowledge>
</role>
<thought><exploration>Questions</exploration></thought>
<execution><process>Steps</process></execution>
"""
        
        with patch.object(orchestrator.agent_factory, '_get_nuwa_agent') as mock:
            mock_nuwa = MagicMock()
            mock_nuwa.invoke_async = AsyncMock(return_value=mock_response)
            mock.return_value = mock_nuwa
            
            result = await orchestrator.create_subagent(
                agent_id="researcher",
                role_description="Research Agent",
                capabilities=["research"]
            )
            
            print(result)
            print(f"Status: {orchestrator.get_agent_status('researcher')}")

asyncio.run(test_create())
```

## Expected Directory Structure

After `create_subagent("researcher", "Research Agent", ["research"])`:

```
.subagents/
└── researcher/
    ├── role/
    │   └── researcher.role.md      # Main DPML role file
    ├── thought/
    │   └── researcher.thought.md   # Thinking patterns
    ├── execution/
    │   └── researcher.execution.md # Workflow steps
    ├── knowledge/                  # Only if knowledge content exists
    │   └── researcher.knowledge.md
    └── metadata.json               # Agent metadata
```

## Expected File Contents

### role/researcher.role.md
```xml
<role>
<personality>
# researcher - Research Agent

I am a research agent specializing in information gathering.

@!thought://researcher
</personality>

<principle>
## Workflow
1. Gather information
2. Analyze data
3. Report findings

@!execution://researcher
</principle>

<knowledge>
## Capabilities
- research
</knowledge>
</role>
```

### metadata.json
```json
{
  "agent_id": "researcher",
  "role": "Research Agent",
  "capabilities": ["research"],
  "created_at": 1703123456,
  "type": "dynamic_subagent",
  "created_by": "nuwa",
  "dpml_version": "1.0"
}
```

## Testing with Real LLM (Integration Test)

For integration testing with actual LLM calls:

```python
import asyncio
import os
from strands.models import BedrockModel
from dynamic_agents.orchestrator import DynamicSubAgentOrchestrator

async def integration_test():
    # Requires AWS credentials
    model = BedrockModel(
        model_id="us.anthropic.claude-sonnet-4-20250514-v1:0",
        region_name="us-west-2"
    )
    
    orchestrator = DynamicSubAgentOrchestrator(
        base_model=model,
        workspace_dir="./test_workspace"
    )
    
    result = await orchestrator.create_subagent(
        agent_id="code-reviewer",
        role_description="Code Review Specialist",
        capabilities=["code_review", "best_practices", "security_analysis"]
    )
    
    print(result)
    
    # Verify files
    from pathlib import Path
    agent_dir = Path("./test_workspace/.subagents/code-reviewer")
    print(f"Files created: {list(agent_dir.rglob('*'))}")

# Only run if AWS credentials are available
if os.environ.get("AWS_ACCESS_KEY_ID"):
    asyncio.run(integration_test())
```

## Troubleshooting

### "Sub-agent system not initialized"
The orchestrator wasn't initialized. In tests, create it directly:
```python
orchestrator = DynamicSubAgentOrchestrator(base_model=mock_model, workspace_dir=".")
```

### "Resource not found" errors
Check the directory structure matches the expected pattern:
- `{agent_dir}/role/{agent_id}/{agent_id}.role.md`
- `{agent_dir}/thought/{agent_id}.thought.md`

### DPML parsing failures
Ensure the mock response includes proper XML tags:
- `<role>`, `<personality>`, `<principle>`, `<knowledge>`
- `<thought>`, `<execution>` for optional sections

### Reference resolution failures
When loading existing roles, ensure:
1. ResourceManager has correct `project_path`
2. Referenced files exist in the expected locations
3. File naming follows `{id}.{protocol}.md` pattern
