"""Vgrep semantic search tool with ripgrep fallback"""

import subprocess
from strands import tool


@tool
def semantic_search(
    query: str,
    workspace_dir: str = ".",
    file_pattern: str = None,
    max_results: int = 10
) -> str:
    """
    Semantic search using vgrep with automatic ripgrep fallback.
    
    Vgrep provides fuzzy semantic search with relevance scoring (file:line-range format with percentage scores).
    Falls back to ripgrep for exact pattern matching if vgrep is unavailable.
    
    Args:
        query: Search query (file name, function name, code pattern, or text)
        workspace_dir: Directory to search in (default: current directory)
        file_pattern: Regex pattern to filter files (e.g., "*.py", "*.ts", "test_*.py")
        max_results: Maximum number of results (default: 10)
    
    Returns:
        Search results with file paths, line ranges, and relevance scores
    
    Examples:
        semantic_search("ReminderSettings.js")
        semantic_search("error handling function")
        semantic_search("database connection", workspace_dir="src/")
        semantic_search("authentication", file_pattern="*.py")
        semantic_search("config loader", file_pattern="*.ts")
    """
    # Try vgrep first
    try:
        cmd = ["vgrep", "search", query]
        if file_pattern:
            cmd.extend(["-p", file_pattern])
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30,
            cwd=workspace_dir
        )
        
        if result.returncode == 0 and result.stdout.strip():
            lines = result.stdout.strip().split('\n')
            
            # Limit results
            if len(lines) > max_results * 5:
                lines = lines[:max_results * 5]
                output = '\n'.join(lines) + f"\n\n(Showing first {max_results} results)"
            else:
                output = '\n'.join(lines)
            
            return f"Vgrep semantic search for '{query}':\n\n{output}"
        
    except FileNotFoundError:
        pass  # Fall back to ripgrep
    except subprocess.TimeoutExpired:
        return "Error: Vgrep search timed out after 30 seconds"
    except Exception:
        pass  # Fall back to ripgrep
    
    # Fallback to ripgrep
    try:
        from .ripgrep_tool import ripgrep_search
        return f"(Ripgrep fallback - vgrep unavailable)\n\n{ripgrep_search(query, workspace_dir, max_results=max_results)}"
    except Exception as e:
        return f"Error: Both vgrep and ripgrep failed. {str(e)}"

