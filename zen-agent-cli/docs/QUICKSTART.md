# Quick Start Guide

Get Research Agent running in 5 minutes!

## Prerequisites

- Python 3.10+
- AWS credentials configured (for Bedrock)
- uv installed (recommended) or pip

## Installation

### Option 1: Using uv (Recommended)

```bash
# Install uv if you haven't
curl -LsSf https://astral.sh/uv/install.sh | sh

# Clone and setup
cd Strands-Research-Agent
uv sync

# Run
uv run research-agent
```

### Option 2: Using pip

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install
pip install -e .

# Run
research-agent
```

## Configuration

The default configuration uses AWS Bedrock with Claude 3.5 Sonnet. Edit `research_agent/config/config.yaml` if needed:

```yaml
model:
  provider: "bedrock"
  model_id: "anthropic.claude-3-5-sonnet-20241022-v2:0"
  region: "us-east-1"  # Change to your region
```

## First Run

```bash
$ research-agent

╔══════════════════════════════════════════════════════════╗
║  🔬 Research Agent - AI Coding & Deep Research           ║
╚══════════════════════════════════════════════════════════╝

✅ Loaded file tools
✅ Loaded bash tool
✅ Discovered 1 skills
✅ Loaded skill tool
✅ Context optimization enabled

Type /help for commands, /exit to quit

You: 
```

## Example Usage

### 1. Simple Coding Task

```
You: Write a Python function to calculate fibonacci numbers with memoization

🤖 Agent:
Here's an efficient implementation using memoization:

```python
def fibonacci(n: int, memo: dict = None) -> int:
    """Calculate nth Fibonacci number with memoization"""
    if memo is None:
        memo = {}
    
    if n in memo:
        return memo[n]
    
    if n <= 1:
        return n
    
    memo[n] = fibonacci(n-1, memo) + fibonacci(n-2, memo)
    return memo[n]
```

This implementation...
```

### 2. Code Review

```
You: Review the code in my current project

🤖 Agent:
Let me analyze your project structure first...
[Agent uses list_directory and read_file tools]

## Code Review Summary

### Strengths
- Clear project structure
- Good use of type hints
...
```

### 3. Deep Research

```
You: Research the differences between Strands Agent framework and LangGraph

🤖 Agent:
I'll research both frameworks and provide a comprehensive comparison...
[Agent gathers information and synthesizes findings]

## Comparison: Strands vs LangGraph
...
```

### 4. Using Skills

```
You: Load the code-review skill and review my Python module

🤖 Agent:
[Agent calls get_skill("code-review")]
I've loaded the code-review skill. Let me analyze your module...
```

## CLI Commands

- `/help` - Show help
- `/clear` - Clear conversation history
- `/stats` - Show statistics
- `/exit` - Exit

## Keyboard Shortcuts

- `Ctrl+U` - Clear input
- `Ctrl+L` - Clear screen
- `Ctrl+J` - New line
- `↑/↓` - Browse history

## Tips

### Long Conversations

Context is automatically optimized when token count exceeds 80,000:

```
📊 Token estimate: 85234/80000
🔄 Triggering context optimization...
✓ Optimization complete: 85234 → 45123 tokens
```

### Using Skills

1. Skills are listed in the initial system prompt
2. Call `get_skill(name)` to load full content
3. Follow skill instructions

### File Operations

All file paths are relative to workspace directory:

```
You: Read the file config.yaml

🤖 Agent:
[Reads from ./workspace/config.yaml]
```

### Bash Commands

Execute commands safely with timeout:

```
You: Run pytest to test the code

🤖 Agent:
[Executes: bash("pytest tests/")]
```

## Troubleshooting

### AWS Credentials

```bash
# Configure AWS credentials
aws configure

# Or set environment variables
export AWS_ACCESS_KEY_ID=your_key
export AWS_SECRET_ACCESS_KEY=your_secret
export AWS_DEFAULT_REGION=us-east-1
```

### Model Not Found

If you get "model not found" error:

1. Check your AWS region has the model
2. Verify model ID in config.yaml
3. Ensure you have Bedrock access

### Import Errors

```bash
# Reinstall dependencies
uv sync --force

# Or with pip
pip install -e . --force-reinstall
```

## Next Steps

1. **Add Skills**: Create custom skills in `research_agent/skills/`
2. **Add Tools**: Define new tools in `research_agent/tools/`
3. **Customize Prompt**: Edit `research_agent/config/system_prompt.md`
4. **Configure Context**: Adjust token limits in `config.yaml`

## Learn More

- [README.md](README.md) - Full documentation
- [ARCHITECTURE.md](ARCHITECTURE.md) - Architecture details
- [Strands Documentation](https://strandsagents.com) - Strands framework docs

## Getting Help

If you encounter issues:

1. Check configuration in `config.yaml`
2. Review logs in workspace directory
3. Try `/clear` to reset conversation
4. Restart the agent

Happy researching! 🔬
