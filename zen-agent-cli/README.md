# Zen Agent CLI

**AI Coding and Deep Research Agent** built on Strands Agents framework with advanced context optimization.

## Features

- **Multi-Agent Architecture**: Built-in specialty agents following AWS AI-DLC design principles
- **Pre-configured Sub-Agents**: Ready-to-use agents with custom system prompts, models, and tools
- **Dynamic Sub-Agents**: Create specialized AI agents on-the-fly using Nuwa (PromptX methodology)
- **Adaptive Skills System**: Claude Skills integration with progressive disclosure for optimal token efficiency
- **Context Management**: State-of-the-art techniques preventing context overflow while minimizing costs
- **Complex Task Execution**: Highly cohesive approach for generating sophisticated systems from specifications
- **Interactive CLI**: User-friendly terminal interface with command history and keyboard shortcuts

## Technical Capabilities

- **Production Framework**: Built on Strands for enterprise-grade agent orchestration
- **Pre-configured Sub-Agents**: Define reusable agents with custom configs in `.pre-conf-subagents/`
- **Dynamic Sub-Agents**: Create, run, and manage specialized sub-agents with async execution support
- **On-Demand Loading**: Progressive skill disclosure loads capabilities only when needed, reducing token consumption
- **High-Performance Search**: Ripgrep integration delivers blazing-fast exact pattern matching
- **Semantic Code Search**: Optional vgrep integration for AI-powered semantic code understanding (see [VGREP Installation](docs/VGREP_INSTALLATION.md))
- **Non-Intrusive Memory**: watcher on project, session & context provides seamless memory layer for real-time retrieval experience
- **Intelligent File Operations**: Chunked reading and fuzzy editing handle large files efficiently
- **Auto-Optimization**: Context optimization hooks automatically summarize message history with balance between quality and cost
- **Safe Command Execution**: Bash command runner with timeout protection and error handling

## Quick Start

### Prerequisites

- Python 3.10+ with [uv](https://docs.astral.sh/uv/) package manager
- AWS credentials configured for Bedrock access
- (Optional) For semantic code search: [vgrep setup](docs/VGREP_INSTALLATION.md)

### Installation

```bash
# Clone repository
git clone <repo-url>
cd zen-agent-cli

# Install dependencies
uv sync

# Install globally (replace with your actual path)
sudo tee /usr/local/bin/zen-cli > /dev/null << 'EOF'
#!/bin/bash
ZEN_CLI_DIR="/path/to/zen-agent-cli"
cd "$ZEN_CLI_DIR" && uv run python src/cli.py "$@"
EOF

sudo chmod +x /usr/local/bin/zen-cli
```

### Launch

```bash
# From any directory (after global install)
zen-cli

# Or from the zen-agent-cli project directory
uv run zen-cli

# Or directly from the zen-agent-cli project directory
uv run python src/cli.py
```

### HTTP Server Mode

Start the HTTP API server for programmatic access:

```bash
# Start server with defaults (127.0.0.1:8080)
zen-cli serve

# Custom host and port
zen-cli serve --host 0.0.0.0 --port 9000

# Specify workspace directory
zen-cli serve --workspace /path/to/project
```

The server exposes a REST API with SSE streaming for:
- Session management (create, list, get, delete)
- Prompt processing with streaming responses
- File operations (read, list)
- Subagent execution (dynamic and pre-configured)
- Configuration management
- Global event subscription

API documentation available at `http://localhost:8080/docs` when server is running.

### Python SDK

Use the `zen-agent-sdk` package for programmatic access:

```bash
pip install -e packages/zen-agent-sdk
```

```python
import asyncio
from zen_agent_sdk import ZenAgentClient, spawn_server

async def main():
    # Option 1: Connect to existing server
    async with ZenAgentClient("http://127.0.0.1:8080") as client:
        session = await client.session.create(title="My Session")
        async for chunk in client.session.prompt(session.id, "Hello!"):
            if chunk.content:
                print(chunk.content, end="")
    
    # Option 2: Spawn server automatically
    server = await spawn_server(workspace="./my-project")
    try:
        async with ZenAgentClient(server.url) as client:
            # ... use client ...
            pass
    finally:
        server.close()

asyncio.run(main())
```

See [SDK README](packages/zen-agent-sdk/README.md) for full API documentation.

**Note**: Files will be created in the directory where you run `zen-cli`, not in the zen-agent-cli project directory.

### Configuration

Edit `src/config/config.yaml`:

```yaml
model:
  provider: "bedrock"
  model_id: "us.anthropic.claude-sonnet-4-5-20250929-v1:0"
  region: "us-east-1"

context:
  max_tokens: 10000  # Trigger optimization
  summarization_enabled: true

tools:
  enable_subagents: true  # Enable dynamic sub-agent system
  subagent_async_default: true  # Run subagents async by default
  enable_mcp: true  # Enable MCP server integration
```

## Dynamic Sub-Agents

Create specialized AI agents on-the-fly using Nuwa (PromptX methodology).

### Creating Sub-Agents

```
You: Create a project manager subagent

Agent: [Creates subagent with role files in .subagents/project_manager/]
```

Sub-agents are created following the **three-layer architecture**:
- **Personality**: Thinking patterns and cognitive approach
- **Principle**: Workflows and behavioral guidelines
- **Knowledge**: Only private/domain-specific information

### Running Sub-Agents

**Sync mode** (wait for result):
```
You: Run the researcher subagent to analyze market trends
```

**Async mode** (background execution):
```
You: Run the researcher subagent async to write a report
```

### Sub-Agent Commands

- `/subagents` - List all available sub-agents
- `/subagent-mode` - Show current mode (async/sync)
- `/subagent-mode async` - Switch to async mode
- `/subagent-mode sync` - Switch to sync mode

### Directory Structure

```
{workspace}/
├── .subagents/
│   └── {agent_id}/
│       ├── role/
│       │   └── {agent_id}.role.md    # Main DPML role file
│       ├── thought/
│       │   └── {agent_id}.thought.md # Thinking patterns
│       ├── execution/
│       │   └── {agent_id}.execution.md # Workflow
│       └── metadata.json
└── {agent_id}_result_{timestamp}.md  # Sub-agent output files
```

### Async Execution

When running in async mode:
1. Sub-agent task fires in background
2. Main agent returns immediately with confirmation
3. Result is automatically injected when ready
4. Full output saved to workspace file (context-efficient)

## Pre-configured Sub-Agents

Ready-to-use agents with custom system prompts, models, and tool access. Unlike dynamic sub-agents that are created on-the-fly, pre-configured agents are defined in YAML files and loaded at startup.

### Configuration

Create YAML files in `.pre-conf-subagents/` directory:

```yaml
# .pre-conf-subagents/researcher.yaml
enabled: true
description: "Research specialist for gathering information"

system_prompt: |
  You are a research specialist. Your job is to gather comprehensive 
  information on topics using web search and file analysis.
  
  ## Guidelines
  - Always cite sources with URLs when available
  - Summarize findings concisely
  - Flag conflicting information

model:
  provider: "bedrock"
  model_id: "us.anthropic.claude-sonnet-4-5-20250929-v1:0"
  max_tokens: 32000
  temperature: 0.7
  inherit: false  # Set true to use main agent's model

timeout: 600  # seconds
async_mode: true

tools:
  - semantic_search
  - read_file
  - list_directory
```

### Available Tools

- `list_preconfigured_subagents()` - List all pre-configured agents
- `run_preconfigured_subagent(agent_name, task)` - Run synchronously
- `run_preconfigured_subagent_async(agent_name, task)` - Run in background
- `get_preconfigured_subagent_config(agent_name)` - View agent config
- `reload_preconfigured_subagents()` - Hot reload configs

### CLI Commands

- `/preconf` - List all pre-configured subagents
- `/preconf {name}` - Show specific agent's config
- `/preconf reload` - Reload configs from disk

### Usage Examples

**Sync execution** (wait for result):
```
You: Use the researcher agent to write an article about AI trends

Agent: [Calls run_preconfigured_subagent("researcher", "Write an article...")]
       [Waits for completion, returns result]
```

**Async execution** (fire and forget):
```
You: Run the researcher agent async to analyze market data

Agent: [Calls run_preconfigured_subagent_async("researcher", "Analyze...")]
       🚀 Pre-configured subagent 'researcher' started in background
       [Returns immediately, result injected later]
```

### Pre-configured vs Dynamic Sub-Agents

| Feature | Pre-configured | Dynamic |
|---------|---------------|---------|
| Definition | YAML files in `.pre-conf-subagents/` | Created on-the-fly via Nuwa |
| System Prompt | Custom, user-defined | AI-generated DPML roles |
| Model | Configurable per agent | Inherits from main agent |
| Tools | Configurable subset | All tools available |
| Use Case | Consistent, reusable tasks | One-off specialized tasks |
| Startup | Loaded at CLI start | Created when needed |

### Directory Structure

```
{workspace}/
├── .pre-conf-subagents/
│   ├── researcher.yaml
│   ├── coder.yaml
│   └── reviewer.yaml
└── {agent_name}_result_{timestamp}.md  # Output files
```

## CLI Commands

| Command | Description |
|---------|-------------|
| `/help` | Show help message |
| `/clear` | Clear conversation history |
| `/stats` | Show session statistics |
| `/plan` | Enter plan mode for vague requests |
| `/plan-config` | Configure plan mode settings |
| `/subagents` | List all dynamic sub-agents |
| `/subagent-mode` | Toggle async/sync mode |
| `/preconf` | List pre-configured subagents |
| `/preconf {name}` | Show specific agent config |
| `/load` | Load a previous session |
| `/sessions` | List all sessions |
| `/model` | Switch model (sonnet4, sonnet4.5, haiku4.5) |
| `/compact` | Manually compact conversation history |
| `/context-snapshot` | Save current context to file |
| `/optimizer` | Show/switch context optimizer |
| `/mcp` | Show registered MCP servers |
| `/exit` | Exit program |

## Plan Mode

Interactive clarification for vague requests with timed prompts and auto-proceed on timeout.

### How It Works

When you have a vague idea (e.g., "build me a todo app"), Plan Mode helps clarify requirements through interactive questions:

1. **Question Generation**: AI generates 3 clarifying questions with 3 options each
2. **Timed Prompts**: Each question has a 30-second countdown timer
3. **Auto-Select**: If no response within timeout, first option is auto-selected
4. **Custom Input**: You can type your own answer instead of choosing an option
5. **Enriched Prompt**: Clarifications are combined into a detailed prompt for the agent

### Usage

```bash
# Explicit plan mode
You: /plan build me a todo app

# With just /plan (uses default prompt)
You: /plan
```

### Example Session

```
🎯 Plan Mode Activated
I'll ask a few questions to understand your needs better.
Each question has a 30s timeout - first option auto-selects if no response.

Question 1/3

❓ What technology stack do you prefer?

  1. React + Node.js + PostgreSQL (default)
  2. Vue + Python + MongoDB
  3. Plain HTML/CSS/JS + SQLite

  Or type your own answer...

[25s] Enter choice (1-3) or custom: 1
  ✓ Selected: React + Node.js + PostgreSQL

Question 2/3
...

✅ Clarification Complete
Gathered 3 answers (1 auto-selected, 0 custom)

Proceeding with clarified requirements...
```

### Configuration

```bash
# Show current config
You: /plan-config

# Set timeout (5-120 seconds)
You: /plan-config timeout 45

# Enable/disable auto-detection for vague inputs
You: /plan-config auto on
You: /plan-config auto off
```

### Key Differentiator

Unlike other AI coding tools that wait indefinitely for user input, Zen Agent's Plan Mode:
- **Auto-proceeds on timeout** - No blocking, keeps momentum
- **Sensible defaults** - First option is always a reasonable choice
- **Flexible input** - Choose from options or type custom answers

## Keyboard Shortcuts

- `Ctrl+C` - Interrupt current response
- `Ctrl+U` - Clear current input
- `Ctrl+L` - Clear screen
- `Ctrl+J` - Insert newline
- `↑/↓` - Browse history

## Architecture

Built on Strands Agents framework:

1. **Agent Loop**: Production-tested event loop cycle
2. **Hooks System**: Context optimization via BeforeModelCallEvent
3. **Tool System**: Strands @tool decorator for clean tool definitions
4. **Streaming**: Built-in async streaming support
5. **Context Optimization**: Automatic message summarization when token limit exceeded
6. **Skills Integration**: Progressive disclosure pattern for Claude Skills
7. **Sub-Agent System**: Dynamic agent creation with Nuwa methodology

## Technical Advantages

### 1. Dynamic Sub-Agent System

Create specialized agents on-the-fly:
- **Nuwa-powered**: AI generates roles following PromptX methodology
- **Three-layer architecture**: Personality, Principle, Knowledge
- **Async execution**: Non-blocking background tasks
- **Context isolation**: Sub-agent output saved to files, not flooding main context
- **Persistent artifacts**: Generated roles saved for reuse

### 2. Dual Context Optimization Strategies

Uses **Strands Hooks** to proactively manage context at **per-message granularity**:

**Summarization Mode** (Default):
- Full conversation summarization using LLM
- Preserves all user messages (intent retention)
- Summarizes tool execution details between user messages
- Configurable token threshold (default: 80,000)

**Smart Mode** (Advanced):
- Message classification (code, log, document, default)
- Selective trimming based on message type
- No additional LLM calls required

### 3. Model Fallback System

Automatic failover for reliability:
- Primary model with configurable fallback
- Retry logic with exponential backoff
- Runtime model switching capability
- Supports: Sonnet 4, Sonnet 4.5, Haiku 4.5

### 4. Session Management

Uses built-in Strands Agent Session Management:
- File-based storage by default
- Timestamp-based session IDs
- Conversation history preservation
- Optional session resumption

### 5. Progressive Skills Disclosure

Three-level loading strategy:
- **Level 1**: Metadata in system prompt (~100-200 tokens)
- **Level 2**: Full skill via `get_skill()` (~500-2000 tokens)
- **Level 3**: Skill resources via file tools

## Project Structure

```
zen-agent-cli/
├── src/
│   ├── config/
│   │   ├── config.yaml           # Main configuration
│   │   └── system_prompt.md      # Agent system prompt
│   ├── dynamic_agents/
│   │   ├── orchestrator.py       # Sub-agent coordination
│   │   ├── agent_factory.py      # Nuwa-powered agent creation
│   │   └── models.py             # Data models
│   ├── preconfigured_subagents/
│   │   ├── config_loader.py      # YAML config loading
│   │   ├── registry.py           # Agent registry
│   │   └── factory.py            # Agent instance creation
│   ├── hooks/
│   │   ├── context_optimizer.py  # Context optimization
│   │   └── async_subagent_hook.py # Async result injection
│   ├── tools/
│   │   ├── file_tools.py         # File operations
│   │   ├── bash_tool.py          # Bash execution
│   │   ├── subagent_tool.py      # Dynamic sub-agent tools
│   │   ├── preconfigured_subagent_tool.py # Pre-configured agent tools
│   │   └── skill_tools.py        # Skills integration
│   └── cli.py                    # Interactive CLI
├── .pre-conf-subagents/          # Pre-configured agent configs
│   ├── researcher.yaml
│   ├── coder.yaml
│   └── reviewer.yaml
└── skills/                       # Claude Skills directory
```

## Configuration Options

### Model Configuration

```yaml
model:
  provider: "bedrock"
  model_id: "us.anthropic.claude-sonnet-4-5-20250929-v1:0"
  max_tokens: 64000
  temperature: 0.7
  fallback:
    enabled: true
    model_id: "us.anthropic.claude-sonnet-4-20250514-v1:0"
```

### Context Optimization

```yaml
context:
  max_tokens: 10000
  optimizer_type: "summarization"  # or "smart"
  token_estimation: "tiktoken"
```

### Tools & Sub-Agents

```yaml
tools:
  enable_file_tools: true
  enable_bash: true
  enable_subagents: true
  subagent_async_default: true  # async by default
  enable_mcp: true
```

### Skills

```yaml
skills:
  enabled: true
  skills_dir: "./src/skills"
  progressive_disclosure: true
```

## Development

### Adding New Tools

```python
from strands import tool

@tool
def my_tool(arg: str) -> str:
    """Tool description"""
    return f"Result: {arg}"
```

### Adding New Hooks

```python
from strands.hooks import HookProvider, BeforeModelCallEvent

class MyHook(HookProvider):
    def register_hooks(self, registry):
        registry.add_callback(BeforeModelCallEvent, self.on_before_model_call)
    
    def on_before_model_call(self, event: BeforeModelCallEvent):
        # Custom logic
        pass
```

## License

MIT

## References

- [Strands Agents Documentation](https://strandsagents.com)
- [Claude Skills](https://github.com/anthropics/skills)
- [PromptX](https://github.com/nicepkg/PromptX) - Nuwa role creation methodology
