"""Ripgrep tool for fast text search"""

from typing import Optional, List
from pathlib import Path
from strands import tool

try:
    from ripgrepy import Ripgrepy
    RIPGREP_AVAILABLE = True
except ImportError:
    RIPGREP_AVAILABLE = False


@tool
def ripgrep_search(
    pattern: str,
    path: Optional[str] = None,
    file_type: Optional[str] = None,
    case_sensitive: bool = False,
    max_results: int = 50
) -> str:
    """
    Fast text search using ripgrep (rg). Use for exact pattern matching in files.
    
    Ripgrep is extremely fast for finding exact text patterns, file names, or regex matches.
    Use this when you need to find specific text, not semantic meaning (use semantic_search for that).
    
    Args:
        pattern: Text pattern or regex to search for
        path: Directory or file to search in (default: current workspace)
        file_type: Filter by file type (e.g., "py", "js", "md")
        case_sensitive: Whether search is case-sensitive (default: False)
        max_results: Maximum number of results to return (default: 50)
    
    Returns:
        Search results with file paths, line numbers, and matched lines
    
    Examples:
        - ripgrep_search("TODO")  # Find all TODO comments
        - ripgrep_search("import.*pandas", file_type="py")  # Find pandas imports
        - ripgrep_search("API_KEY", case_sensitive=True)  # Case-sensitive search
        - ripgrep_search("error", path="src/")  # Search in specific directory
    
    Use Cases:
        - Find exact text: "TODO", "FIXME", "XXX"
        - Find imports: "import.*requests"
        - Find function calls: "\.execute\("
        - Find configuration: "API_KEY", "DATABASE_URL"
        - Find file patterns: Use with specific paths
    """
    if not RIPGREP_AVAILABLE:
        return "Error: ripgrepy not installed. Run: pip install ripgrepy"
    
    try:
        # Initialize ripgrep
        rg = Ripgrepy(pattern, path or ".")
        
        # Configure search
        if not case_sensitive:
            rg = rg.ignore_case()
        
        if file_type:
            rg = rg.type(file_type)
        
        # Limit results
        rg = rg.max_count(max_results)
        
        # Add line numbers and context
        rg = rg.line_number()
        
        # Execute search
        results = rg.run().as_string
        
        if not results.strip():
            return f"No matches found for pattern: {pattern}"
        
        # Format results
        lines = results.strip().split('\n')
        if len(lines) > max_results:
            lines = lines[:max_results]
            results = '\n'.join(lines) + f"\n\n... (showing first {max_results} results)"
        
        return f"Found matches for '{pattern}':\n\n{results}"
        
    except Exception as e:
        return f"Error during ripgrep search: {str(e)}"


@tool
def ripgrep_files(
    pattern: str,
    path: Optional[str] = None,
    file_type: Optional[str] = None
) -> str:
    """
    Find files by name pattern using ripgrep.
    
    Fast file name search. Use when you need to locate files by name or pattern.
    
    Args:
        pattern: File name pattern (supports wildcards)
        path: Directory to search in (default: current workspace)
        file_type: Filter by file extension (e.g., "py", "js")
    
    Returns:
        List of matching file paths
    
    Examples:
        - ripgrep_files("config")  # Find files with "config" in name
        - ripgrep_files("test_.*", file_type="py")  # Find Python test files
        - ripgrep_files("README", path="docs/")  # Find README in docs
    """
    if not RIPGREP_AVAILABLE:
        return "Error: ripgrepy not installed. Run: pip install ripgrepy"
    
    try:
        # Initialize ripgrep for file search
        rg = Ripgrepy("", path or ".").files()
        
        if file_type:
            rg = rg.type(file_type)
        
        # Execute search
        results = rg.run().as_string
        
        if not results.strip():
            return f"No files found matching: {pattern}"
        
        # Filter by pattern
        matching_files = [
            line for line in results.strip().split('\n')
            if pattern.lower() in line.lower()
        ]
        
        if not matching_files:
            return f"No files found matching: {pattern}"
        
        return f"Found {len(matching_files)} files:\n\n" + "\n".join(matching_files)
        
    except Exception as e:
        return f"Error during file search: {str(e)}"
