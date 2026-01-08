# Getting Started with Zen Agent

## 🎯 What You Have

A complete **AI Coding and Deep Research Agent** built on Strands Agents framework:
- ✅ Production-ready agent orchestration
- ✅ Advanced context optimization
- ✅ Progressive disclosure for skills
- ✅ Clean, modular architecture
- ✅ Full documentation and examples

## 📁 Project Structure

```
zen-agent-cli/
├── src/                         # Main package
│   ├── config/                  # Configuration files
│   │   ├── config.yaml         # Settings
│   │   └── system_prompt.md    # Agent prompt
│   ├── hooks/                   # Strands hooks
│   │   └── context_optimizer.py # Context optimization
│   ├── tools/                   # Agent tools
│   │   ├── file_tools.py       # File operations
│   │   ├── bash_tool.py        # Bash execution
│   │   └── skill_tools.py      # Skills integration
│   └── cli.py                   # Interactive CLI
├── skills/                      # Claude Skills
│   └── code-review/            # Sample skill
├── pyproject.toml              # Project config
├── README.md                   # Full docs
├── ARCHITECTURE.md             # Architecture
└── GETTING_STARTED.md          # This file
```

## 🚀 Quick Start (3 Steps)

### 1. Install Dependencies

```bash
cd zen-agent-cli

# Using uv (recommended)
uv sync

# Or using pip
pip install -e .
```

### 2. Configure AWS

```bash
# Set AWS credentials for Bedrock
export AWS_ACCESS_KEY_ID=your_key
export AWS_SECRET_ACCESS_KEY=your_secret
export AWS_DEFAULT_REGION=us-east-1

# Or use aws configure
aws configure
```

### 3. Run

```bash
# Using uv
uv run research-agent

# Or directly
python -m research_agent.cli
```

## 💡 Key Features

### 1. Context Optimization
Automatically summarizes conversation when tokens exceed 80k:
```
📊 Token estimate: 85234/80000
🔄 Triggering context optimization...
✓ Optimization complete: 85234 → 45123 tokens
```

### 2. Skills Integration (Progressive Disclosure)
- Metadata in system prompt (~100-200 tokens)
- Full content loaded on-demand
- Example: `get_skill("code-review")`

### 3. Friendly CLI
- Interactive prompt with history
- Commands: /help, /clear, /stats, /exit
- Shortcuts: Ctrl+U, Ctrl+L, Ctrl+J
- Real-time streaming responses

### 4. Core Tools
- **File Operations**: read_file, write_file, list_directory
- **Bash**: Execute commands safely
- **Skills**: Load specialized guidance

## 📝 Example Usage

### Coding Task
```
You: Write a Python function to calculate fibonacci with memoization

🤖 Agent: [Generates optimized code with explanation]
```

### Code Review
```
You: Review the code in my project

🤖 Agent: [Uses file tools to analyze and provide structured feedback]
```

### Research
```
You: Research differences between Strands and LangGraph

🤖 Agent: [Synthesizes information and provides comparison]
```

### Using Skills
```
You: Load the code-review skill and analyze my codebase

🤖 Agent: [Loads skill, follows its guidance, provides review]
```

## ⚙️ Configuration

Edit `research_agent/config/config.yaml`:

```yaml
# Model settings
model:
  provider: "bedrock"
  model_id: "anthropic.claude-3-5-sonnet-20241022-v2:0"
  region: "us-east-1"

# Context optimization
context:
  max_tokens: 80000
  summarization_enabled: true

# Tools
tools:
  enable_file_tools: true
  enable_bash: true

# Skills
skills:
  enabled: true
  skills_dir: "./skills"
```

## 🔧 Extending the Agent

### Add a New Tool

Create `research_agent/tools/my_tool.py`:

```python
from strands import tool

@tool
def my_tool(arg: str) -> str:
    """Tool description"""
    # Implementation
    return result
```

Then add to `cli.py`:
```python
from research_agent.tools.my_tool import my_tool
tools.append(my_tool)
```

### Add a New Skill

1. Create directory: `research_agent/skills/my-skill/`
2. Create `SKILL.md`:

```markdown
---
name: my-skill
description: What this skill does
---

## When to use this skill
...

## How to use this skill
...
```

3. Skill auto-discovered on startup!

### Add a New Hook

Create `research_agent/hooks/my_hook.py`:

```python
from strands.hooks import Hook, BeforeModelCallEvent

class MyHook(Hook):
    async def on_before_model_call(self, event: BeforeModelCallEvent):
        # Custom logic
        pass
```

Then add to `cli.py`:
```python
from research_agent.hooks.my_hook import MyHook
agent.add_hook(MyHook())
```

## 📚 Documentation

- **README.md**: Full documentation
- **QUICKSTART.md**: 5-minute setup guide
- **ARCHITECTURE.md**: Design and architecture
- **PROJECT_SUMMARY.md**: What we built

## 🎓 Key Concepts

### Context Optimization
- Monitors token count before each LLM call
- Preserves user messages (intent)
- Summarizes execution details
- Configurable threshold (default: 80k)

### Progressive Disclosure
- **Level 1**: Skill metadata in prompt
- **Level 2**: Full content via get_skill()
- **Level 3**: Resources via file tools

### Hooks System
- Clean extension points
- No custom loop needed
- BeforeModelCallEvent, AfterToolCallEvent, etc.

## 🐛 Troubleshooting

### AWS Credentials Error
```bash
aws configure
# Or set environment variables
```

### Model Not Found
- Check region has the model
- Verify model ID in config.yaml
- Ensure Bedrock access

### Import Errors
```bash
uv sync --force
# Or: pip install -e . --force-reinstall
```

## 🎯 Next Steps

1. **Try It Out**: Run through example scenarios
2. **Add Tools**: Create custom tools for your needs
3. **Add Skills**: Create specialized skills
4. **Customize**: Adjust system prompt and config
5. **Deploy**: Consider EC2/EKS/Lambda deployment

## 📖 Learn More

- [Strands Documentation](https://strandsagents.com)
- [Claude Skills](https://github.com/anthropics/skills)

## 🤝 Contributing

This is your project! Feel free to:
- Add new tools and skills
- Improve documentation
- Enhance the CLI
- Add tests
- Share your improvements

## 📊 Project Stats

- **Components**: 5 core + 3 tools + skills
- **Documentation**: Comprehensive guides
- **Architecture**: Modular and extensible

## ✨ What Makes This Special

1. **Production Ready**: Built on Strands framework
2. **Token Efficient**: Context optimization + progressive disclosure
3. **User Friendly**: Beautiful CLI with history and shortcuts
4. **Extensible**: Easy to add new tools and capabilities
5. **Extensible**: Easy to add tools, skills, hooks
6. **Well Documented**: 4 comprehensive guides

---

**You're ready to go!** 🚀

Run `uv run research-agent` and start coding and researching with AI!
