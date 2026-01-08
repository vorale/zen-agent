# Zen Agent Architecture

## Design Philosophy

Zen Agent is built on the Strands Agents framework with advanced features:
- **Strands Framework**: Production-ready agent orchestration, multi-agent patterns, observability
- **Context Optimization**: Automatic message summarization for efficient token usage
- **Progressive Disclosure**: Skills loaded on-demand to save tokens
- **Friendly CLI**: Interactive terminal interface with history and shortcuts

## Core Components

### 1. Agent Orchestration (Strands)

```
┌─────────────────────────────────────────┐
│         Strands Agent Loop              │
│  ┌───────────────────────────────────┐  │
│  │  Event Loop Cycle                 │  │
│  │  - Message processing             │  │
│  │  - Tool execution                 │  │
│  │  - Error handling & retries       │  │
│  │  - Metrics collection             │  │
│  └───────────────────────────────────┘  │
└─────────────────────────────────────────┘
```

**Benefits**:
- Production-tested orchestration
- Built-in error handling and retries
- Automatic tool execution
- Streaming support

### 2. Context Optimization

```
┌─────────────────────────────────────────┐
│    ContextOptimizerHook                 │
│  ┌───────────────────────────────────┐  │
│  │  BeforeModelCallEvent             │  │
│  │  1. Estimate tokens (tiktoken)    │  │
│  │  2. Check threshold (80k)         │  │
│  │  3. Preserve user messages        │  │
│  │  4. Summarize execution           │  │
│  │  5. Update message list           │  │
│  └───────────────────────────────────┘  │
└─────────────────────────────────────────┘
```

**Implementation**:
- Strands Hook system for clean integration
- Tiktoken for accurate token counting
- Preserves user intent, compresses execution
- Configurable threshold

### 3. Skills Integration (Progressive Disclosure)

```
Level 1: Metadata Only (System Prompt)
┌─────────────────────────────────────┐
│ Available Skills:                   │
│ - code-review: Review code quality  │
│ - pdf: Generate PDF documents       │
│ - ...                               │
└─────────────────────────────────────┘
         ↓ Agent calls get_skill()
         
Level 2: Full Content (On-Demand)
┌─────────────────────────────────────┐
│ # Skill: code-review                │
│                                     │
│ ## When to use                      │
│ ## How to use                       │
│ ## Best practices                   │
│ ...                                 │
└─────────────────────────────────────┘
         ↓ Agent uses file tools
         
Level 3: Resources (As Needed)
┌─────────────────────────────────────┐
│ Scripts, templates, examples        │
│ Referenced in skill content         │
└─────────────────────────────────────┘
```

**Benefits**:
- Token efficient (metadata ~100-200 tokens)
- Scalable (supports many skills)
- On-demand loading

### 4. Tool System (Strands)

```python
@tool
def read_file(path: str, workspace_dir: str) -> str:
    """Read file contents"""
    # Implementation

@tool  
def bash(command: str, workspace_dir: str) -> str:
    """Execute bash command"""
    # Implementation

@tool
def get_skill(skill_name: str) -> str:
    """Get skill content"""
    # Implementation
```

**Benefits**:
- Clean decorator-based definition
- Automatic schema generation
- Type safety
- Easy to extend

### 5. CLI Interface

```
┌──────────────────────────────────────────┐
│  Prompt Toolkit Session                  │
│  - History & auto-suggest                │
│  - Keyboard shortcuts                    │
│  - Multi-line support                    │
│  - Command handling                      │
└──────────────────────────────────────────┘
         ↓
┌──────────────────────────────────────────┐
│  Agent Streaming                         │
│  - Real-time response                    │
│  - Token-by-token output                 │
└──────────────────────────────────────────┘
```

**Features**:
- Friendly interactive interface
- Command system (/help, /clear, /stats)
- History browsing
- Keyboard shortcuts

## Data Flow

### Normal Execution

```
User Input
    ↓
CLI (prompt_toolkit)
    ↓
Agent.stream(input)
    ↓
ContextOptimizerHook (check tokens)
    ↓
Event Loop Cycle
    ↓
Model Call (Bedrock)
    ↓
Tool Execution (if needed)
    ↓
Stream Response
    ↓
Display to User
```

### Context Optimization Flow

```
BeforeModelCallEvent
    ↓
Estimate Tokens (tiktoken)
    ↓
Exceeds Threshold?
    ↓ Yes
Find User Messages
    ↓
Build New Message List:
  - System prompt
  - User message 1
  - Summary 1 (execution)
  - User message 2
  - Summary 2 (execution)
  - ...
    ↓
Update Event Messages
    ↓
Continue to Model Call
```

### Skills Loading Flow

```
Startup
    ↓
SkillLoader.discover_skills()
    ↓
Load SKILL.md files
    ↓
Parse YAML frontmatter
    ↓
Process relative paths
    ↓
Store in memory
    ↓
Generate metadata prompt
    ↓
Inject into system prompt
    ↓
Agent Ready

Runtime (when needed)
    ↓
Agent calls get_skill(name)
    ↓
Retrieve from memory
    ↓
Return full content
    ↓
Agent follows instructions
```

## Key Design Decisions

### 1. Hooks over Custom Loop

**Decision**: Use Strands hooks instead of custom agent loop

**Rationale**:
- Strands loop is production-tested
- Hooks provide clean extension points
- Reduces maintenance burden
- Enables future Strands features

**Trade-off**: Less control over loop internals, but better stability

### 2. Progressive Disclosure for Skills

**Decision**: Load skill metadata only, fetch content on-demand

**Rationale**:
- Token efficiency (95%+ savings)
- Scalable to many skills
- Maintains awareness of available skills

**Trade-off**: Extra tool call to load skill, but minimal overhead

### 3. Tiktoken for Token Counting

**Decision**: Use tiktoken for accurate token estimation

**Rationale**:
- Accurate counting (same as model)
- Prevents premature/late summarization
- Industry standard

**Trade-off**: Dependency on tiktoken, but widely used

### 4. File-based Session Storage

**Decision**: Start with file-based storage, support other backends

**Rationale**:
- Simple for development
- No external dependencies
- Easy to inspect/debug
- Can upgrade to Redis/AgentCore later

**Trade-off**: Not suitable for distributed systems, but fine for single-user

## Extension Points

### Adding New Tools

```python
from strands import tool

@tool
def my_tool(arg: str) -> str:
    """Tool description"""
    return result
```

### Adding New Hooks

```python
from strands.hooks import Hook, AfterToolCallEvent

class MyHook(Hook):
    async def on_after_tool_call(self, event: AfterToolCallEvent):
        # Custom logic
        pass

agent.add_hook(MyHook())
```

### Adding New Skills

1. Create `skills/my-skill/SKILL.md`
2. Add YAML frontmatter (name, description)
3. Write skill content
4. Skills auto-discovered on startup

### Multi-Agent Patterns

```python
from strands.multiagent import Graph, Swarm

# Graph pattern
graph = Graph(
    nodes={"analyzer": analyzer_agent, "coder": coder_agent},
    edges=[("analyzer", "coder")]
)

# Swarm pattern
swarm = Swarm(agents=[researcher, architect, coder, reviewer])
```

## Performance Characteristics

### Token Usage

- **Without optimization**: Linear growth with conversation length
- **With optimization**: Bounded by threshold (80k tokens)
- **Skills**: 100-200 tokens (metadata) vs 5000+ (all content)

### Response Time

- **First call**: ~2-3s (model latency)
- **With tools**: +0.5-1s per tool call
- **Streaming**: Immediate first token, ~50 tokens/s

### Memory Usage

- **Base**: ~50MB (Python + dependencies)
- **Per message**: ~1-2KB
- **Skills**: ~10-50KB per skill (in memory)

## Future Enhancements

### Planned

1. **Web Search Tool**: Integration with search APIs
2. **Code Analysis Tool**: AST parsing, dependency analysis
3. **More Skills**: PDF, PPTX, data analysis, etc.
4. **Redis Session Storage**: For distributed deployments
5. **Multi-Agent Workflows**: Graph/Swarm patterns for complex tasks

### Possible

1. **AgentCore Memory**: Persistent memory across sessions
2. **Observability Dashboard**: Real-time metrics and traces
3. **Custom Model Providers**: Support for more LLM providers
4. **Plugin System**: Dynamic tool/skill loading
5. **Web UI**: Browser-based interface

## Conclusion

Zen Agent architecture is:
- **Modular**: Easy to extend with new tools/skills/hooks
- **Efficient**: Token optimization, progressive disclosure
- **Scalable**: Supports complex multi-agent workflows
- **Maintainable**: Less custom code, leverages Strands framework
- **Production-Ready**: Built on battle-tested Strands orchestration
