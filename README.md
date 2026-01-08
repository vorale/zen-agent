# Zen Agent

A complete AI coding and research agent platform with both CLI and web UI interfaces.

## Overview

Zen Agent is a full-stack AI agent platform consisting of two main components:

| Component | Description | Tech Stack |
|-----------|-------------|------------|
| **zen-agent-cli** | AI coding and deep research agent with multi-agent architecture | Python, Strands Agents, FastAPI |
| **zen-agent-ui** | Desktop and mobile web UI for agent interaction | React, Vite, Express, WebSocket |

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        Zen Agent Platform                        │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌──────────────────────┐      ┌──────────────────────────────┐ │
│  │    zen-agent-ui      │      │       zen-agent-cli          │ │
│  │  (React + Express)   │◄────►│  (Python + Strands Agents)   │ │
│  │                      │ HTTP │                              │ │
│  │  • Desktop/Mobile UI │ SSE  │  • Multi-Agent System        │ │
│  │  • File Explorer     │      │  • Context Optimization      │ │
│  │  • Git Integration   │      │  • Dynamic Sub-Agents        │ │
│  │  • Session Mgmt      │      │  • Skills Integration        │ │
│  └──────────────────────┘      └──────────────────────────────┘ │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

## Key Features

### 🤖 Dynamic Sub-Agent System

Create specialized AI agents on-the-fly using Nuwa (PromptX methodology). Unlike static agent configurations, Zen Agent generates purpose-built agents with AI-crafted roles, personalities, and expertise.

```
You: Create a security auditor subagent to review my authentication code

Agent: [Creates subagent with specialized security expertise]
       [Runs async in background while you continue working]
       [Results automatically injected when complete]
```

**Three-layer architecture for each agent:**
- **Personality** - Thinking patterns and cognitive approach
- **Principle** - Workflows and behavioral guidelines  
- **Knowledge** - Domain-specific information

**Execution modes:**
- **Sync** - Wait for result inline
- **Async** - Fire and forget, results injected later

### 📊 Intelligent Context Management

Zen Agent uses dual optimization strategies to prevent context overflow while preserving conversation quality:

**Summarization Mode (Default):**
- Monitors token count before each LLM call
- Preserves all user messages (intent retention)
- Summarizes tool execution details between user messages
- Configurable threshold (default: 80,000 tokens)

**Smart Mode (Advanced):**
- Message classification (code, log, document, default)
- Selective trimming based on message type
- Zero additional LLM calls required

```
📊 Token estimate: 85234/80000
🔄 Triggering context optimization...
✓ Optimization complete: 85234 → 45123 tokens
```

### 🎯 Plan Mode with Auto-Proceed

Interactive clarification for vague requests with timed prompts. Unlike other tools that wait indefinitely, Zen Agent auto-proceeds on timeout.

```
🎯 Plan Mode Activated

Question 1/3
❓ What technology stack do you prefer?
  1. React + Node.js + PostgreSQL (default)
  2. Vue + Python + MongoDB
  3. Plain HTML/CSS/JS + SQLite

[25s] Enter choice (1-3) or custom: _
```

**Key differentiator:** First option auto-selects after 30s timeout - keeps momentum, no blocking.

### 🔧 Pre-configured Sub-Agents

Define reusable agents with custom system prompts, models, and tool access in YAML:

```yaml
# .pre-conf-subagents/researcher.yaml
enabled: true
description: "Research specialist for gathering information"

system_prompt: |
  You are a research specialist. Your job is to gather comprehensive 
  information on topics using web search and file analysis.

model:
  provider: "bedrock"
  model_id: "us.anthropic.claude-sonnet-4-5-20250929-v1:0"
  temperature: 0.7

timeout: 600
async_mode: true

tools:
  - semantic_search
  - read_file
  - list_directory
```

### 📚 Progressive Skills Disclosure

Three-level loading strategy that saves 95%+ tokens compared to loading all skills upfront:

```
Level 1: Metadata Only (~100-200 tokens)
├── Skill names and descriptions in system prompt
├── Agent knows what's available
└── No content loaded yet

Level 2: Full Content (~500-2000 tokens)
├── Agent calls get_skill("code-review")
├── Complete instructions loaded
└── Only when actually needed

Level 3: Resources (As Needed)
├── Scripts, templates, examples
├── Loaded via file tools
└── Referenced in skill content
```

### 🔍 Semantic Code Search (vgrep)

Grep-like CLI tool that searches semantically using vector embeddings:

```bash
# Natural language search
vgrep "parse json config"

# Find similar code
vgrep -c "def load_config" --similar

# Filter by file pattern with reranking
vgrep "authentication" -f "*.py" --rerank
```

**Features:**
- Jina Code Embeddings (1.5B model, 32K context)
- Real-time file watching and indexing
- Multiple vector DB backends (Pinecone, Qdrant, pgvector)
- Optional reranking for precision

### 📁 Intelligent File Operations

Fuzzy editing that handles whitespace and formatting variations:

```python
# Works even with different indentation
edit_file(
    path="app.py",
    old_str="""def process():
    data = fetch()
    return data""",
    new_str="""def process():
    data = fetch()
    result = transform(data)
    return result"""
)
```

**Strategies:**
1. **Simple** - Exact string match (fastest)
2. **Line-trimmed** - Whitespace flexible (handles 80% of cases)
3. **Block anchor** - Uses first/last lines + Levenshtein similarity

### 🔄 Model Fallback System

Automatic failover for reliability:

```yaml
model:
  provider: "bedrock"
  model_id: "us.anthropic.claude-sonnet-4-5-20250929-v1:0"
  fallback:
    enabled: true
    model_id: "us.anthropic.claude-sonnet-4-20250514-v1:0"
```

- Retry logic with exponential backoff
- Runtime model switching (`/model sonnet4.5`)
- Supports: Sonnet 4, Sonnet 4.5, Haiku 4.5

### 🌐 Web UI Features

**Desktop & Mobile:**
- Responsive design works on all screen sizes
- PWA support - add to home screen
- Touch-friendly navigation

**Development Tools:**
- Interactive file explorer with syntax highlighting
- Git integration (stage, commit, branch switching)
- Integrated shell terminal
- Session management across devices

**Multi-CLI Support:**
- Claude Code
- Cursor CLI
- OpenAI Codex

## Quick Start

### Prerequisites

- Python 3.10+ with [uv](https://docs.astral.sh/uv/)
- Node.js 20+
- AWS credentials configured for Bedrock

### CLI Setup

```bash
cd zen-agent-cli
uv sync

# Run interactive CLI
uv run zen-cli

# Or start HTTP server
uv run zen-cli serve --port 8080
```

### UI Setup

```bash
cd zen-agent-ui
npm install
npm run dev
```

Access the UI at `http://localhost:3001`

### Python SDK

```python
from zen_agent_sdk import ZenAgentClient

async with ZenAgentClient("http://127.0.0.1:8080") as client:
    session = await client.session.create(title="My Session")
    async for chunk in client.session.prompt(session.id, "Hello!"):
        if chunk.content:
            print(chunk.content, end="")
```

## CLI Commands

| Command | Description |
|---------|-------------|
| `/help` | Show help message |
| `/clear` | Clear conversation history |
| `/stats` | Show session statistics |
| `/plan` | Enter plan mode for vague requests |
| `/subagents` | List all dynamic sub-agents |
| `/subagent-mode` | Toggle async/sync mode |
| `/preconf` | List pre-configured subagents |
| `/model` | Switch model (sonnet4, sonnet4.5, haiku4.5) |
| `/compact` | Manually compact conversation history |
| `/mcp` | Show registered MCP servers |

## Documentation

- [CLI README](zen-agent-cli/README.md) - Full CLI documentation
- [UI README](zen-agent-ui/README.md) - Full UI documentation
- [Architecture](zen-agent-cli/docs/ARCHITECTURE.md) - System design
- [Getting Started](zen-agent-cli/docs/GETTING_STARTED.md) - Detailed setup guide
- [Sub-Agent Usage](zen-agent-cli/docs/SUBAGENT_USAGE.md) - Dynamic agent guide
- [vgrep Installation](zen-agent-cli/docs/VGREP_INSTALLATION.md) - Semantic search setup

## Project Structure

```
zen-agent/
├── zen-agent-cli/           # Python CLI agent
│   ├── src/
│   │   ├── config/          # Configuration files
│   │   ├── dynamic_agents/  # Sub-agent system
│   │   ├── hooks/           # Context optimization
│   │   ├── tools/           # Agent tools
│   │   └── cli.py           # Interactive CLI
│   ├── packages/            # SDK packages
│   ├── docs/                # Documentation
│   └── pyproject.toml
│
└── zen-agent-ui/            # React web UI
    ├── src/                 # Frontend source
    ├── server/              # Express backend
    └── package.json
```

## License

- zen-agent-cli: MIT
- zen-agent-ui: GPL v3

## References

- [Strands Agents](https://strandsagents.com) - Agent framework
- [PromptX](https://github.com/nicepkg/PromptX) - Nuwa role creation methodology
- [Claude Skills](https://github.com/anthropics/skills) - Skills integration
