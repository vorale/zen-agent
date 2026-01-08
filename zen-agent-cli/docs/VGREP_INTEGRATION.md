# Vgrep Semantic Search Integration

Zen Agent integrates vgrep for semantic code search with automatic ripgrep fallback.

## Overview

**Vgrep** provides fuzzy semantic search with relevance scoring, making it easy to find code by meaning rather than exact text matching.

**Key Features:**
- Fuzzy semantic matching
- Relevance scoring (percentage-based)
- File:line-range format output
- Automatic ripgrep fallback if vgrep unavailable
- No background processes or state management

## Tool: semantic_search()

```python
semantic_search(
    query: str,
    workspace_dir: str = ".",
    max_results: int = 10
) -> str
```

### Parameters
- `query`: Search query (file name, function name, code pattern, or text)
- `workspace_dir`: Directory to search in (default: current directory)
- `max_results`: Maximum number of results (default: 10)

### Returns
Search results with file paths, line ranges, and relevance scores in format:
```
filename.ext:line-range
  text (score%)
  <snippet preview>
```

## Usage Examples

### Finding Files by Name
```python
semantic_search("ReminderSettings.js")
```

### Finding Code by Concept
```python
semantic_search("error handling function")
semantic_search("database connection")
```

### Scoped Search
```python
semantic_search("authentication", workspace_dir="src/")
```

## Example Output

```
ReminderSettings.js:181-200
  text (48.8%)
                </p>
              </div>
            )}

ReminderSettings.css:321-340
  text (47.8%)
  
    .custom-reminder-inputs {
      flex-direction: column;

TodoItem.js:381-392
  text (46.7%)
              }
              setShowReminderSettings(false);
            }}
```

## Automatic Fallback

If vgrep is not installed, the tool automatically falls back to ripgrep:

```
(Ripgrep fallback - vgrep unavailable)

[ripgrep search results...]
```

## Installation

Vgrep is optional. If not installed, ripgrep fallback is used automatically.

To install vgrep:
```bash
# Installation instructions depend on vgrep distribution
# Check vgrep documentation for your platform
```

## Comparison: Ripgrep vs Vgrep

| Feature | Ripgrep | Vgrep |
|---------|---------|-------|
| Search Type | Exact text/regex | Fuzzy semantic |
| Speed | Very fast | Fast |
| Matching | Literal patterns | Meaning-based |
| Scoring | No scoring | Relevance % |
| Use Case | Known text | Concept search |

## When to Use

**Use semantic_search (vgrep):**
- Finding files by name with fuzzy matching
- Finding code by concept or meaning
- Exploring unfamiliar codebases
- When exact text is unknown

**Use ripgrep_search:**
- Exact text patterns (TODO, FIXME, etc.)
- Regex patterns
- Import/dependency searches
- Configuration values
- Error messages

## Architecture

### Simple Design
- Single tool function: `semantic_search()`
- No background processes
- No state management
- No cleanup required
- Automatic fallback handling

### Integration Points
1. **Tool Definition**: `src/tools/vgrep_tool.py`
2. **CLI Import**: `src/cli.py` imports `semantic_search`
3. **System Prompt**: `src/config/system_prompt.md` documents usage
4. **Strands Registration**: Automatic via `@tool` decorator

## Migration from Mgrep

Vgrep replaces mgrep with a simpler architecture:

**Removed:**
- `mgrep_tools.py` (multiple tools)
- `mgrep_manager.py` (background process manager)
- `enable_mgrep` config option
- Background watch processes
- State persistence (`.mgrep/watches.json`)
- Cleanup handlers

**Added:**
- `vgrep_tool.py` (single tool)
- Automatic ripgrep fallback
- Simpler integration

**Benefits:**
- No background processes
- No state management
- Simpler codebase
- Automatic fallback
- Same semantic search capability
