# Extension System Plan for Zen-Agent-CLI

> **Status**: Planning (Future Implementation)  
> **Reference**: Based on [conductor](https://github.com/gemini-cli-extensions/conductor) extension system for Gemini CLI

## Overview

Add a command-triggered extension system similar to Gemini CLI's conductor, enabling `/extension:command` workflows for structured development processes.

## Key Design Insights from Conductor

1. **Command-based architecture**: Extensions triggered via `/extension:command` syntax
2. **TOML-based command definitions**: Each command is a `.toml` file with `description` and `prompt` fields
3. **Prompt-as-protocol**: Commands are detailed system prompts guiding agent through workflows
4. **Context file**: `GEMINI.md` provides persistent context about the extension
5. **Templates**: Reusable templates for common artifacts (workflows, styleguides)
6. **State management**: JSON files track progress and enable resume

## Proposed Architecture

```
zen-agent-cli/
├── src/
│   ├── extensions/                    # Extension system core
│   │   ├── __init__.py
│   │   ├── loader.py                  # Extension discovery & loading
│   │   ├── registry.py                # Command registry
│   │   ├── executor.py                # Command execution engine
│   │   └── models.py                  # Extension data models
│   └── ...
├── extensions/                        # Built-in extensions
│   └── conductor/                     # Example: port conductor
│       ├── extension.yaml             # Extension manifest
│       ├── CONTEXT.md                 # Extension context (injected when active)
│       ├── commands/
│       │   ├── setup.yaml
│       │   ├── newTrack.yaml
│       │   └── implement.yaml
│       └── templates/
│           └── workflow.md
└── ~/.zen-cli/extensions/             # User-installed extensions
```

## Implementation Phases

### Phase 1: Core Extension Infrastructure

**Extension Manifest** (`extension.yaml`):
```yaml
name: conductor
version: 0.1.0
description: Context-driven development workflow
context_file: CONTEXT.md
commands:
  - setup
  - newTrack
  - implement
  - status
  - revert
```

**Command Definition** (`commands/setup.yaml`):
```yaml
name: setup
description: Scaffolds the project and sets up the Conductor environment
prompt: |
  ## 1.0 SYSTEM DIRECTIVE
  You are an AI agent...
  [rest of the prompt]
```

**Extension Loader** - discovers extensions from:
- Built-in: `{zen-cli}/extensions/`
- User: `~/.zen-cli/extensions/`
- Project: `./.zen-extensions/`

**Command Registry** - maps `/ext:cmd` to prompt injection

### Phase 2: CLI Integration

**New CLI commands**:
- `/extensions` - List installed extensions
- `/extension install <url>` - Install from git
- `/extension remove <name>` - Uninstall
- `/<ext>:<cmd>` - Execute extension command

**Command parsing** in `cli.py`:
```python
# Detect extension commands like /conductor:setup
if user_input.startswith('/') and ':' in user_input:
    ext_name, cmd_name = parse_extension_command(user_input)
    prompt = extension_registry.get_command_prompt(ext_name, cmd_name)
    # Inject prompt and execute
```

### Phase 3: Context Integration

- **Context injection**: When extension command runs, inject:
  - Extension's `CONTEXT.md` into system prompt
  - Command-specific prompt as user message prefix

- **State persistence**: Extensions store state in:
  - `{workspace}/.{ext_name}/state.json`

### Phase 4: Template System

- **Template copying**: Extensions can include templates
- **Template variables**: Support `{{variable}}` substitution

## Comparison: Conductor vs Zen-Agent-CLI

| Aspect | Conductor (Gemini) | Zen-Agent-CLI |
|--------|-------------------|---------------|
| Format | TOML | YAML (Python-native) |
| Installation | `gemini extensions install` | `/extension install` or manual |
| Storage | `~/.gemini/extensions/` | `~/.zen-cli/extensions/` |
| Context | `GEMINI.md` | `CONTEXT.md` |
| Integration | Gemini CLI native | Strands agent + hooks |

## Advantages for Zen-Agent-CLI

1. **Leverages existing sub-agent system**: Extensions can spawn sub-agents
2. **Hook integration**: Extensions can register custom hooks
3. **MCP compatibility**: Extensions can bundle MCP servers
4. **Skills synergy**: Extensions can reference skills

## Example: Porting Conductor

```yaml
# extensions/conductor/extension.yaml
name: conductor
version: 0.1.0
description: Context-driven development - Measure twice, code once
context_file: CONTEXT.md
author: zen-agent-cli
commands:
  - name: setup
    file: commands/setup.yaml
  - name: newTrack
    file: commands/newTrack.yaml
  - name: implement
    file: commands/implement.yaml
  - name: status
    file: commands/status.yaml
  - name: revert
    file: commands/revert.yaml
templates:
  - workflow.md
  - code_styleguides/
```

## Next Steps

1. Create `src/extensions/` module with core classes
2. Add extension command parsing to `cli.py`
3. Port conductor as the first built-in extension
4. Add `/extension` CLI commands
5. Document extension authoring guide

## References

- [Conductor Extension](https://github.com/gemini-cli-extensions/conductor)
- [Gemini CLI Extensions Docs](https://geminicli.com/docs/extensions/)
