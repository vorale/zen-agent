# Dynamic Sub-Agent Usage Guide

## Overview

The Zen Agent CLI now includes a dynamic sub-agent system that can create specialized AI agents on-the-fly to handle complex, multi-faceted tasks. This system is inspired by PromptX's Nuwa and Luban concepts but implemented as a standalone Python system using the Strands framework.

## Key Features

- **AI-Powered Agent Creation**: Automatically generates specialized agent roles and capabilities
- **Parallel Execution**: Sub-agents run asynchronously while the main agent continues working
- **Real-time Monitoring**: Track sub-agent progress and status
- **Automatic Integration**: Results are automatically synthesized into the final response
- **Persistent Artifacts**: Generated agents are saved in `.agents/` directory for inspection

## When to Use Sub-Agents

Use the sub-agent system for tasks that:

1. **Require Multiple Specializations**: Research + Analysis + Implementation
2. **Can Be Parallelized**: Independent workstreams that can run simultaneously  
3. **Benefit from Deep Expertise**: Tasks needing focused specialists
4. **Are Complex and Multi-faceted**: Large projects with distinct components

## How to Use

### Method 1: Direct Tool Usage

```
You: I need to research AI agent frameworks, analyze their architectures, and create implementation recommendations. This requires deep research, technical analysis, and strategic planning.

Agent: I'll use the sub-agent system for this complex task.

[Agent calls: create_subagents("Research AI agent frameworks, analyze architectures, and create implementation recommendations")]
```

### Method 2: Natural Language Request

```
You: This is a complex project that needs multiple experts working on different aspects simultaneously. Can you create specialized sub-agents to help?

Agent: I'll create specialized sub-agents for this multi-faceted task.
```

## Example Scenarios

### 1. Technical Research Project

**Task**: "Research the latest developments in vector databases, analyze their performance characteristics, and recommend the best options for different use cases."

**Expected Sub-Agents**:
- `researcher`: Database Research Specialist
- `analyst`: Performance Analysis Expert  
- `strategist`: Technology Recommendation Specialist

### 2. Code Architecture Review

**Task**: "Analyze this large codebase, identify architectural issues, and propose refactoring strategies with implementation plans."

**Expected Sub-Agents**:
- `code_analyst`: Code Structure Analyst
- `architect`: Software Architecture Expert
- `implementer`: Refactoring Implementation Specialist

### 3. Market Analysis

**Task**: "Research competitor products, analyze market trends, and develop strategic recommendations for product positioning."

**Expected Sub-Agents**:
- `market_researcher`: Market Research Specialist
- `competitor_analyst`: Competitive Analysis Expert
- `strategist`: Business Strategy Consultant

## Monitoring Sub-Agents

Check the status of running sub-agents:

```
You: How are the sub-agents doing?

Agent: [Calls get_subagent_status()]

Sub-agent Status:
- researcher: RUNNING (45%)
- analyst: COMPLETED (100%) 
- strategist: RUNNING (30%)
```

## Generated Artifacts

Sub-agents create persistent artifacts in the `.agents/` directory:

```
.agents/
├── researcher/
│   ├── role/
│   │   └── researcher.role.md
│   └── metadata.json
├── analyst/
│   ├── role/
│   │   └── analyst.role.md
│   └── metadata.json
└── context/
    └── subagent_context.json
```

## Configuration

Enable/disable sub-agents in `config/config.yaml`:

```yaml
tools:
  enable_subagents: true  # Default: true
```

## Architecture

The system follows this workflow:

1. **Analysis**: Main agent analyzes if sub-agents are needed
2. **Specification**: Determines what types of specialists are required
3. **Creation**: AI generates specialized roles and creates agents
4. **Launch**: Sub-agents start working asynchronously
5. **Monitoring**: Main agent continues working while monitoring progress
6. **Integration**: Results are synthesized when sub-agents complete

## Benefits

- **Parallel Processing**: Multiple agents work simultaneously
- **Specialized Expertise**: Each agent focuses on their domain
- **Scalable**: Can handle complex multi-domain tasks
- **Transparent**: Full visibility into sub-agent activities
- **Persistent**: Generated agents can be reused and inspected

## Limitations

- **Resource Usage**: Multiple agents consume more tokens/compute
- **Complexity**: Best for genuinely complex tasks requiring specialization
- **Coordination Overhead**: Some overhead in managing multiple agents
- **Model Dependent**: Quality depends on the underlying language model

## Tips for Best Results

1. **Be Specific**: Provide detailed task descriptions for better sub-agent creation
2. **Complex Tasks Only**: Use for tasks that genuinely benefit from multiple specialists
3. **Monitor Progress**: Check sub-agent status for long-running tasks
4. **Review Artifacts**: Examine generated roles in `.agents/` directory
5. **Iterate**: Refine task descriptions based on sub-agent performance
