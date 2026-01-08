"""Advanced file operation tools"""

from pathlib import Path
from typing import Optional
import tiktoken
from strands import tool


def truncate_text_by_tokens(text: str, max_tokens: int = 32000) -> str:
    """Truncate text by token count, keeping head and tail"""
    encoding = tiktoken.get_encoding("cl100k_base")
    token_count = len(encoding.encode(text))

    if token_count <= max_tokens:
        return text

    # Calculate token/character ratio
    char_count = len(text)
    ratio = token_count / char_count
    chars_per_half = int((max_tokens / 2) / ratio * 0.95)

    # Keep head and tail
    head_part = text[:chars_per_half]
    last_newline_head = head_part.rfind("\n")
    if last_newline_head > 0:
        head_part = head_part[:last_newline_head]

    tail_part = text[-chars_per_half:]
    first_newline_tail = tail_part.find("\n")
    if first_newline_tail > 0:
        tail_part = tail_part[first_newline_tail + 1:]

    truncation_note = f"\n\n... [Content truncated: {token_count} tokens -> ~{max_tokens} tokens] ...\n\n"
    return head_part + truncation_note + tail_part


@tool
def read_file(
    path: str,
    workspace_dir: str = "./workspace",
    offset: int = 0,
    limit: int = 2000,
    show_line_numbers: bool = True
) -> str:
    """
    Read file with line numbers and incremental loading support.
    
    Args:
        path: File path (absolute or relative to workspace)
        workspace_dir: Workspace directory for relative paths
        offset: Starting line number (0-based, default: 0)
        limit: Maximum lines to read (default: 2000, use 0 for all)
        show_line_numbers: Add line numbers to output (default: True)
    
    Returns:
        File contents with line numbers and pagination info
    
    Examples:
        read_file("app.py")  # Read first 2000 lines
        read_file("app.py", offset=2000, limit=100)  # Read lines 2000-2100
        read_file("app.py", limit=0)  # Read entire file
    """
    MAX_LINE_LENGTH = 2000
    
    file_path = Path(path)
    if not file_path.is_absolute():
        file_path = Path(workspace_dir) / path
    
    if not file_path.exists():
        return f"Error: File not found: {file_path}"
    
    try:
        with open(file_path, encoding="utf-8") as f:
            lines = f.readlines()
        
        total_lines = len(lines)
        
        # Handle limit=0 (read all)
        if limit == 0:
            end_line = total_lines
        else:
            end_line = min(offset + limit, total_lines)
        
        selected_lines = lines[offset:end_line]
        
        # Format with line numbers and truncate long lines
        output_lines = []
        for i, line in enumerate(selected_lines, start=offset + 1):
            line = line.rstrip('\n')
            
            # Truncate long lines
            if len(line) > MAX_LINE_LENGTH:
                line = line[:MAX_LINE_LENGTH] + "..."
            
            if show_line_numbers:
                output_lines.append(f"{i:05d}| {line}")
            else:
                output_lines.append(line)
        
        result = '\n'.join(output_lines)
        
        # Add pagination info
        if end_line < total_lines:
            remaining = total_lines - end_line
            result += f"\n\n(File has {remaining} more lines. Use offset={end_line} to continue reading)"
        
        return result
        
    except Exception as e:
        return f"Error reading file: {e}"


@tool
def write_file(path: str, content: str, workspace_dir: str = "./workspace") -> str:
    """Write complete content to file (overwrites existing)
    
    Args:
        path: File path (absolute or relative to workspace)
        content: Complete content to write
        workspace_dir: Workspace directory for relative paths
    
    Returns:
        Success message or error
    """
    file_path = Path(path)
    if not file_path.is_absolute():
        file_path = Path(workspace_dir) / path
    
    try:
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")
        return f"✓ File written: {file_path}"
    except Exception as e:
        return f"Error writing file: {e}"


@tool
def edit_file(
    path: str,
    old_str: str,
    new_str: str,
    workspace_dir: str = "./workspace",
    replace_all: bool = False,
    show_diff: bool = True
) -> str:
    """
    Edit file with fuzzy matching support.
    
    Uses multiple strategies to find and replace text:
    1. Exact match - fastest
    2. Line-trimmed match - handles whitespace variations
    3. Block anchor match - uses first/last lines + similarity scoring
    
    Args:
        path: File path (absolute or relative to workspace)
        old_str: Text to find and replace
        new_str: Replacement text
        workspace_dir: Workspace directory for relative paths
        replace_all: Replace all occurrences (default: False)
        show_diff: Show diff preview (default: True)
    
    Returns:
        Success message with strategy used, or error
    
    Examples:
        # Works even with different indentation
        edit_file("app.py", 
                  old_str="def foo():\\n    pass",
                  new_str="def foo():\\n    return 42")
    """
    from .fuzzy_match import try_all_strategies
    import difflib
    
    file_path = Path(path)
    if not file_path.is_absolute():
        file_path = Path(workspace_dir) / path
    
    if not file_path.exists():
        return f"Error: File not found: {file_path}"
    
    try:
        content = file_path.read_text(encoding="utf-8")
        
        # Try all replacement strategies
        new_content, strategy_used = try_all_strategies(content, old_str, new_str, replace_all)
        
        if new_content is None:
            return f"Error: Could not find match for old_str in {file_path}\\n\\nSearched for:\\n{old_str[:200]}..."
        
        # Generate diff if requested
        if show_diff:
            old_lines = content.splitlines(keepends=True)
            new_lines = new_content.splitlines(keepends=True)
            
            diff = difflib.unified_diff(
                old_lines,
                new_lines,
                fromfile=f"a/{path}",
                tofile=f"b/{path}",
                lineterm=''
            )
            diff_text = ''.join(diff)
            
            if diff_text:
                print(f"\\n📝 Diff preview (using {strategy_used}):\\n{diff_text}\\n")
        
        # Write changes
        file_path.write_text(new_content, encoding="utf-8")
        
        return f"✓ File edited successfully using {strategy_used}: {file_path}"
        
    except Exception as e:
        return f"Error editing file: {e}"


@tool
def list_directory(path: str = ".", workspace_dir: str = "./workspace") -> str:
    """List directory contents
    
    Args:
        path: Directory path (absolute or relative to workspace)
        workspace_dir: Workspace directory for relative paths
    
    Returns:
        Directory listing
    """
    dir_path = Path(path)
    if not dir_path.is_absolute():
        dir_path = Path(workspace_dir) / path
    
    if not dir_path.exists():
        return f"Error: Directory not found: {dir_path}"
    
    if not dir_path.is_dir():
        return f"Error: Not a directory: {dir_path}"
    
    try:
        items = []
        for item in sorted(dir_path.iterdir()):
            prefix = "📁" if item.is_dir() else "📄"
            items.append(f"{prefix} {item.name}")
        
        return f"Contents of {dir_path}:\n" + "\n".join(items)
    except Exception as e:
        return f"Error listing directory: {e}"
