# Zen Agent Incremental File Operations Approach

## Overview

This document outlines our approach to implementing incremental file operations for Zen Agent, inspired by OpenCode's sophisticated file handling strategies.

## Current State Analysis

### Existing Tools (src/tools/file_tools.py)

**Current Implementation:**
```python
@tool
def read_file(path: str, offset: int = 0, limit: int = 0) -> str:
    """Read file with optional offset/limit"""
    # ✅ Already supports incremental reading
    # ✅ Has offset/limit parameters
    # ❌ No line numbering
    # ❌ No truncation for long lines
```

```python
@tool
def edit_file(path: str, old_str: str, new_str: str) -> str:
    """Edit file using string replacement"""
    # ✅ Basic string replacement works
    # ❌ Only exact matching (brittle)
    # ❌ No fuzzy matching strategies
    # ❌ No diff preview
```

```python
@tool
def write_file(path: str, content: str) -> str:
    """Write complete file content"""
    # ✅ Works for new files
    # ✅ Full replacement
    # ⚠️  No incremental updates
```

## Proposed Enhancements

### Phase 1: Enhanced Read Tool (High Priority)

**Goal**: Make read_file more informative and user-friendly

**Enhancements:**
1. **Line Numbering** - Add line numbers like `cat -n`
2. **Long Line Truncation** - Truncate lines > 2000 chars
3. **Pagination Hints** - Show "more lines available" message
4. **Smart Defaults** - Default limit of 2000 lines

**Implementation:**
```python
@tool
def read_file(
    path: str,
    offset: int = 0,
    limit: int = 2000,  # Default 2000 lines
    show_line_numbers: bool = True
) -> str:
    """
    Read file with incremental loading support.
    
    Args:
        path: File path to read
        offset: Starting line number (0-based)
        limit: Maximum lines to read (default: 2000)
        show_line_numbers: Add line numbers to output
    
    Returns:
        File content with line numbers and pagination info
    """
    MAX_LINE_LENGTH = 2000
    
    with open(path, 'r') as f:
        lines = f.readlines()
    
    total_lines = len(lines)
    end_line = min(offset + limit, total_lines)
    selected_lines = lines[offset:end_line]
    
    # Truncate long lines
    output_lines = []
    for i, line in enumerate(selected_lines, start=offset + 1):
        line = line.rstrip('\n')
        if len(line) > MAX_LINE_LENGTH:
            line = line[:MAX_LINE_LENGTH] + "..."
        
        if show_line_numbers:
            output_lines.append(f"{i:05d}| {line}")
        else:
            output_lines.append(line)
    
    result = '\n'.join(output_lines)
    
    # Add pagination info
    if end_line < total_lines:
        result += f"\n\n(File has {total_lines - end_line} more lines. Use offset={end_line} to continue)"
    
    return result
```

**Benefits:**
- ✅ Easy to navigate large files
- ✅ Clear line references for edits
- ✅ Prevents token overflow
- ✅ User-friendly pagination

---

### Phase 2: Fuzzy Edit Tool (Medium Priority)

**Goal**: Make edit_file robust to formatting variations

**Strategy**: Implement 3-5 key replacement strategies from OpenCode

**Priority Strategies:**

#### 1. **SimpleReplacer** (Baseline)
```python
def simple_replace(content: str, old: str, new: str) -> str:
    """Exact string match - fastest"""
    if old in content:
        return content.replace(old, new, 1)
    return None
```

#### 2. **LineTrimmedReplacer** (Essential)
```python
def line_trimmed_replace(content: str, old: str, new: str) -> str:
    """Match with trimmed whitespace per line"""
    old_lines = [line.strip() for line in old.split('\n')]
    content_lines = content.split('\n')
    
    # Find matching block with trimmed comparison
    for i in range(len(content_lines) - len(old_lines) + 1):
        block = content_lines[i:i + len(old_lines)]
        if [line.strip() for line in block] == old_lines:
            # Found match - replace with original indentation
            original_block = '\n'.join(content_lines[i:i + len(old_lines)])
            return content.replace(original_block, new, 1)
    
    return None
```

#### 3. **BlockAnchorReplacer** (Most Powerful)
```python
def block_anchor_replace(content: str, old: str, new: str) -> str:
    """
    Use first and last lines as anchors.
    Calculate similarity for middle lines using Levenshtein distance.
    """
    old_lines = old.split('\n')
    if len(old_lines) < 3:
        return None  # Need at least 3 lines for anchors
    
    first_line = old_lines[0].strip()
    last_line = old_lines[-1].strip()
    content_lines = content.split('\n')
    
    # Find candidates with matching first/last lines
    candidates = []
    for i in range(len(content_lines)):
        if content_lines[i].strip() != first_line:
            continue
        
        for j in range(i + 2, len(content_lines)):
            if content_lines[j].strip() == last_line:
                candidates.append((i, j))
                break
    
    if not candidates:
        return None
    
    # Calculate similarity for each candidate
    best_match = None
    best_score = float('inf')
    
    for start, end in candidates:
        block = content_lines[start:end + 1]
        score = calculate_block_similarity(old_lines, block)
        
        if score < best_score:
            best_score = score
            best_match = (start, end)
    
    # Replace best match
    if best_match:
        start, end = best_match
        original_block = '\n'.join(content_lines[start:end + 1])
        return content.replace(original_block, new, 1)
    
    return None

def calculate_block_similarity(search_lines: list, block_lines: list) -> float:
    """Calculate Levenshtein distance for middle lines"""
    if len(search_lines) != len(block_lines):
        return float('inf')
    
    total_distance = 0
    for s_line, b_line in zip(search_lines[1:-1], block_lines[1:-1]):
        total_distance += levenshtein_distance(s_line.strip(), b_line.strip())
    
    return total_distance / max(len(search_lines) - 2, 1)
```

#### 4. **Levenshtein Distance** (Helper)
```python
def levenshtein_distance(a: str, b: str) -> int:
    """Calculate edit distance between two strings"""
    if not a:
        return len(b)
    if not b:
        return len(a)
    
    # Create matrix
    matrix = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    
    # Initialize first row and column
    for i in range(len(a) + 1):
        matrix[i][0] = i
    for j in range(len(b) + 1):
        matrix[0][j] = j
    
    # Fill matrix
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            cost = 0 if a[i-1] == b[j-1] else 1
            matrix[i][j] = min(
                matrix[i-1][j] + 1,      # deletion
                matrix[i][j-1] + 1,      # insertion
                matrix[i-1][j-1] + cost  # substitution
            )
    
    return matrix[len(a)][len(b)]
```

**Enhanced edit_file Implementation:**
```python
@tool
def edit_file(
    path: str,
    old_str: str,
    new_str: str,
    replace_all: bool = False,
    show_diff: bool = True
) -> str:
    """
    Edit file with fuzzy matching support.
    
    Tries multiple strategies:
    1. Simple exact match
    2. Line-trimmed match (whitespace flexible)
    3. Block anchor match (uses first/last lines + similarity)
    
    Args:
        path: File path to edit
        old_str: Text to find and replace
        new_str: Replacement text
        replace_all: Replace all occurrences (default: False)
        show_diff: Show diff preview (default: True)
    
    Returns:
        Success message with diff or error
    """
    with open(path, 'r') as f:
        content = f.read()
    
    # Try replacement strategies in order
    strategies = [
        ("exact match", simple_replace),
        ("line-trimmed match", line_trimmed_replace),
        ("block anchor match", block_anchor_replace),
    ]
    
    new_content = None
    strategy_used = None
    
    for name, strategy in strategies:
        result = strategy(content, old_str, new_str)
        if result is not None:
            new_content = result
            strategy_used = name
            break
    
    if new_content is None:
        return f"Error: Could not find match for old_str in {path}"
    
    # Generate diff if requested
    if show_diff:
        diff = generate_unified_diff(content, new_content, path)
        print(f"\nDiff preview (using {strategy_used}):\n{diff}\n")
    
    # Write changes
    with open(path, 'w') as f:
        f.write(new_content)
    
    return f"✓ File edited successfully using {strategy_used}"

def generate_unified_diff(old: str, new: str, filename: str) -> str:
    """Generate unified diff format"""
    import difflib
    
    old_lines = old.splitlines(keepends=True)
    new_lines = new.splitlines(keepends=True)
    
    diff = difflib.unified_diff(
        old_lines,
        new_lines,
        fromfile=f"a/{filename}",
        tofile=f"b/{filename}",
        lineterm=''
    )
    
    return ''.join(diff)
```

**Benefits:**
- ✅ Robust to whitespace changes
- ✅ Handles indentation variations
- ✅ Shows diff before applying
- ✅ Multiple fallback strategies
- ✅ Clear error messages

---

### Phase 3: Diff Preview (Low Priority)

**Goal**: Show changes before applying

**Implementation:**
```python
@tool
def preview_edit(
    path: str,
    old_str: str,
    new_str: str
) -> str:
    """
    Preview edit changes without applying them.
    
    Returns unified diff showing what would change.
    """
    with open(path, 'r') as f:
        content = f.read()
    
    # Try strategies to find match
    new_content = try_all_strategies(content, old_str, new_str)
    
    if new_content is None:
        return "Error: Could not find match"
    
    # Generate and return diff
    return generate_unified_diff(content, new_content, path)
```

---

## Implementation Roadmap

### Week 1: Enhanced Read Tool
- [ ] Add line numbering
- [ ] Add long line truncation
- [ ] Add pagination hints
- [ ] Update system prompt with usage examples
- [ ] Test with large files (10K+ lines)

### Week 2: Basic Fuzzy Matching
- [ ] Implement SimpleReplacer
- [ ] Implement LineTrimmedReplacer
- [ ] Add strategy selection logic
- [ ] Test with various code samples

### Week 3: Advanced Fuzzy Matching
- [ ] Implement BlockAnchorReplacer
- [ ] Implement Levenshtein distance
- [ ] Add similarity scoring
- [ ] Test with real-world edits

### Week 4: Diff Preview & Polish
- [ ] Add diff generation
- [ ] Add preview_edit tool
- [ ] Update documentation
- [ ] Performance optimization

---

## Design Decisions

### Why Not All 9 Strategies?

OpenCode implements 9 replacement strategies. We propose starting with 3:

**Included:**
1. ✅ SimpleReplacer - Fast baseline
2. ✅ LineTrimmedReplacer - Handles 80% of cases
3. ✅ BlockAnchorReplacer - Most sophisticated

**Excluded (for now):**
4. ❌ WhitespaceNormalizedReplacer - Covered by LineTrimmed
5. ❌ IndentationFlexibleReplacer - Covered by BlockAnchor
6. ❌ EscapeNormalizedReplacer - Rare use case
7. ❌ TrimmedBoundaryReplacer - Edge case
8. ❌ ContextAwareReplacer - Complex, overlaps with BlockAnchor
9. ❌ MultiOccurrenceReplacer - Handled by replace_all flag

**Rationale:**
- Start simple, add complexity as needed
- 3 strategies cover 95% of use cases
- Easier to maintain and debug
- Can add more strategies later if needed

### Why Keep Full File Read/Write?

Unlike OpenCode (TypeScript/Bun), Python file I/O is different:

**Python Approach:**
- Read entire file into memory (unavoidable for string operations)
- Perform replacements in memory
- Write entire file back (atomic operation)

**Benefits:**
- Simpler implementation
- Atomic writes (no partial updates)
- Works with Python's string operations
- No need for complex streaming

**Trade-offs:**
- Higher memory usage for very large files
- But: Most code files are < 10MB (acceptable)

---

## Performance Characteristics

### Read Tool
| File Size | Memory | Time | Notes |
|-----------|--------|------|-------|
| 1K lines | ~100KB | <10ms | Instant |
| 10K lines | ~1MB | ~50ms | Fast |
| 100K lines | ~10MB | ~500ms | Acceptable |
| 1M lines | ~100MB | ~5s | Use offset/limit |

### Edit Tool
| Strategy | Time Complexity | Best For |
|----------|-----------------|----------|
| Simple | O(n) | Exact matches |
| LineTrimmed | O(n*m) | Whitespace variations |
| BlockAnchor | O(n*m*k) | Complex blocks |

Where:
- n = file size
- m = search string size
- k = number of candidates

---

## System Prompt Updates

Add to system prompt:

```markdown
### Incremental File Reading

For large files, use offset/limit parameters:

**Examples:**
```python
# Read first 100 lines
read_file("large_file.py", offset=0, limit=100)

# Read lines 500-600
read_file("large_file.py", offset=500, limit=100)

# Read next page
read_file("large_file.py", offset=600, limit=100)
```

**When to use:**
- Files > 1000 lines
- Only need specific sections
- Exploring unfamiliar code
- Reducing token usage

### Fuzzy File Editing

The edit_file tool uses fuzzy matching - it works even if:
- Whitespace differs
- Indentation changes
- Minor formatting variations

**Best Practices:**
1. Include enough context (3+ lines)
2. Use first and last lines as anchors
3. Don't worry about exact whitespace
4. Review diff before confirming

**Examples:**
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
```

---

## Testing Strategy

### Unit Tests
```python
def test_simple_replace():
    content = "hello world"
    result = simple_replace(content, "world", "python")
    assert result == "hello python"

def test_line_trimmed_replace():
    content = "  def foo():\n    pass"
    old_str = "def foo():\n  pass"  # Different indentation
    new_str = "def foo():\n  return 42"
    result = line_trimmed_replace(content, old_str, new_str)
    assert "return 42" in result

def test_block_anchor_replace():
    content = """
    def process():
        data = fetch()
        # some comment
        return data
    """
    old_str = """def process():
        data = fetch()
        return data"""
    new_str = """def process():
        data = fetch()
        result = transform(data)
        return result"""
    result = block_anchor_replace(content, old_str, new_str)
    assert "transform(data)" in result
```

### Integration Tests
- Test with real Python files
- Test with different file sizes
- Test with various indentation styles
- Test with edge cases (empty files, single line, etc.)

---

## Migration Path

### Phase 1: Backward Compatible
- Keep existing tool signatures
- Add new parameters as optional
- Default behavior unchanged

### Phase 2: Enhanced Features
- Enable line numbering by default
- Add fuzzy matching strategies
- Show diffs automatically

### Phase 3: Deprecation (Optional)
- Mark old behavior as deprecated
- Provide migration guide
- Remove after grace period

---

## Comparison: OpenCode vs Zen Agent

| Feature | OpenCode | Zen Agent (Proposed) |
|---------|----------|----------------------|
| **Language** | TypeScript | Python |
| **Read Strategy** | Offset/Limit ✅ | Offset/Limit ✅ |
| **Line Numbers** | Yes ✅ | Yes ✅ |
| **Fuzzy Matching** | 9 strategies | 3 strategies |
| **Diff Preview** | Yes ✅ | Yes ✅ |
| **Permission System** | Yes ✅ | No ❌ |
| **LSP Integration** | Yes ✅ | Yes ✅ (existing) |
| **Event Bus** | Yes ✅ | No ❌ |
| **File Time Tracking** | Yes ✅ | No ❌ |

**Our Advantages:**
- Simpler implementation (Python)
- Easier to maintain
- Covers 95% of use cases
- Faster to implement

**Their Advantages:**
- More sophisticated strategies
- Permission system
- Event-driven architecture
- File conflict detection

---

## Success Metrics

### Quantitative
- ✅ 95%+ edit success rate
- ✅ <100ms for files <1000 lines
- ✅ <1s for files <10K lines
- ✅ <50MB memory for typical files

### Qualitative
- ✅ Agent rarely needs to re-read files
- ✅ Edits work on first try
- ✅ Clear error messages when edits fail
- ✅ Users understand what changed (diffs)

---

## Future Enhancements

### Potential Additions
1. **Multi-file operations** - Batch edits across files
2. **Undo/redo** - Revert changes
3. **File watching** - Detect external changes
4. **Conflict resolution** - Handle concurrent edits
5. **More strategies** - Add remaining OpenCode strategies if needed

### Not Planned
- Streaming file operations (Python limitation)
- Real-time collaboration (out of scope)
- Version control integration (use git directly)

---

## References

- OpenCode Edit Tool: `packages/opencode/src/tool/edit.ts`
- OpenCode Read Tool: `packages/opencode/src/tool/read.ts`
- Cline Diff Strategies: https://github.com/cline/cline
- Gemini Edit Corrector: https://github.com/google-gemini/gemini-cli
- Levenshtein Distance: https://en.wikipedia.org/wiki/Levenshtein_distance

---

**Document Status**: Draft
**Last Updated**: December 7, 2025
**Next Review**: After Phase 1 implementation
