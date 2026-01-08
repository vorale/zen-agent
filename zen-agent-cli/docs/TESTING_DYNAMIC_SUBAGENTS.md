# Testing Dynamic Sub-Agents - Hands-On Guide

## Quick Start

### 1. Launch the CLI
```bash
cd /Users/fredzh/Downloads/gitlab/zen-agent-cli
uv run python src/cli.py
```

You should see:
```
✅ Loaded dynamic sub-agent system
```

### 2. Test Simple Task (No Sub-Agents Needed)
```
You: What is the capital of France?
```

Expected: Direct answer without sub-agents.

### 3. Test Complex Task (Triggers Sub-Agents)
Try tasks that naturally need multiple specialists:

```
You: Research AI agent frameworks, analyze their architectures, and create implementation recommendations. This needs multiple specialists working in parallel.
```

Or:

```
You: Compare Python and Go for building microservices. I need research on both languages, performance analysis, and architectural recommendations.
```

Or:

```
You: Design a system for real-time data processing. Include research on technologies, architecture design, and implementation strategy.
```

### 4. Monitor Sub-Agent Status
While agents are working, check their progress:

```
You: /subagents
```

Expected output:
```
Sub-Agent Status:
- researcher: RUNNING (45%)
- analyst: COMPLETED (100%)
- strategist: RUNNING (30%)
```

### 5. Check Session Statistics
```
You: /stats
```

This shows token usage, message count, and context optimization info.

### 6. Clear History and Start Fresh
```
You: /clear
```

## What to Look For

### Signs Sub-Agents Are Working:
1. **Agent creation**: Look for messages about creating specialized agents
2. **Parallel execution**: Main agent continues responding while sub-agents work
3. **Status updates**: Sub-agent progress appears in responses
4. **Result synthesis**: Final answer incorporates sub-agent findings

### Check Generated Artifacts:
```bash
# View created sub-agents
ls -la .agents/

# View sub-agent roles
cat .agents/{agent_id}/role/{agent_id}.role.md

# View sub-agent context
cat .agents/context/subagent_context.json
```

### Monitor Token Usage:
```bash
# Check session logs
ls -la .sessions/

# View latest session
cat .sessions/session_*/session.json
```

## Test Scenarios

### Scenario 1: Research Task
```
You: Research the latest developments in quantum computing, analyze their implications for cryptography, and suggest practical applications for businesses.
```

Expected: 
- Researcher agent gathers information
- Analyst agent evaluates implications
- Strategist agent suggests applications

### Scenario 2: Code Analysis
```
You: Analyze this project structure, identify architectural patterns, suggest improvements, and create a refactoring plan.
```

Expected:
- Architect agent analyzes structure
- Code reviewer identifies issues
- Strategist creates improvement plan

### Scenario 3: Multi-Domain Problem
```
You: Design a machine learning pipeline for fraud detection. Include data engineering considerations, model selection strategy, and deployment architecture.
```

Expected:
- Data engineer handles data pipeline
- ML specialist handles model selection
- DevOps specialist handles deployment

## Troubleshooting

### Sub-Agents Not Creating
- Check if task description is complex enough
- Try using keywords like "research", "analyze", "design", "compare"
- Check logs: `cat .sessions/session_*/session.json`

### Sub-Agents Stuck
- Press Ctrl+C to interrupt
- Check `.agents/context/subagent_context.json` for status
- Restart CLI and try simpler task

### No Results from Sub-Agents
- Wait longer (first run may take time)
- Check token limits in `src/config/config.yaml`
- Verify model is responding: try simple question first

## CLI Commands Reference

| Command | Purpose |
|---------|---------|
| `/help` | Show all available commands |
| `/subagents` | Check sub-agent status |
| `/stats` | Show session statistics |
| `/clear` | Clear conversation history |
| `/exit` | Exit the CLI |

## Configuration

Edit `src/config/config.yaml` to adjust:

```yaml
tools:
  enable_subagents: true  # Enable/disable sub-agents

context:
  max_tokens: 80000      # Trigger optimization threshold
```

## Next Steps After Testing

1. **Performance Optimization**: Monitor token usage and execution time
2. **Error Handling**: Test edge cases and error recovery
3. **UI Improvements**: Enhance status display
4. **Advanced Features**: Agent reuse, capability enhancement

## Tips for Best Results

1. **Be specific**: Detailed task descriptions help create better sub-agents
2. **Use keywords**: "research", "analyze", "design", "compare", "evaluate"
3. **Wait for completion**: Don't interrupt mid-execution
4. **Check artifacts**: Review generated agent roles in `.agents/` directory
5. **Monitor context**: Watch token usage to understand optimization

## Example Session

```
$ uv run python src/cli.py

✅ Loaded dynamic sub-agent system

You: Research machine learning frameworks, compare their strengths, and recommend the best for building production systems.

Agent: I'll help you with this comprehensive analysis. Let me create specialized sub-agents to handle different aspects...

[Sub-agents created and working in parallel]

You: /subagents

Sub-Agent Status:
- ml_researcher: RUNNING (60%)
- comparative_analyst: RUNNING (40%)
- production_strategist: COMPLETED (100%)

[Wait for completion...]

You: /subagents

Sub-Agent Status:
- ml_researcher: COMPLETED (100%)
- comparative_analyst: COMPLETED (100%)
- production_strategist: COMPLETED (100%)

Agent: Based on the comprehensive analysis from our specialist team...
[Final synthesized response with all sub-agent findings]
```

## Questions?

Check the implementation details in:
- `src/dynamic_agents/orchestrator.py` - Main coordination logic
- `src/dynamic_agents/agent_factory.py` - Agent creation
- `src/tools/subagent_tool.py` - Tool integration
- `DYNAMIC_SUBAGENT_IMPLEMENTATION.md` - Architecture overview
