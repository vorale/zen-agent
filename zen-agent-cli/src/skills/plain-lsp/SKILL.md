# Plain LSP Skill

## Description
A skill for searching and analyzing code structure using LSP (Language Server Protocol) data. This skill allows you to find classes, functions, imports, and other code symbols across the entire workspace.

## Purpose
- Find specific classes, functions, or symbols in the codebase
- Search for imports and dependencies
- Analyze code structure and relationships
- Get detailed information about code elements including line numbers and arguments

## Data Source
The skill reads from the LSP symbols cache located at:
`.lsp/symbols.json` (relative to current workspace directory)

This file contains structured information about all Python files in the workspace, including:
- **Classes**: Name, line number, methods
- **Functions**: Name, line number, arguments
- **Imports**: Module and symbol imports
- **Variables**: Variable definitions (when available)

## Usage Examples

### Find all classes
```
Find all classes in the codebase
```

### Find specific function
```
Find the function named "create_order"
```

### Search by pattern
```
Find all functions that contain "payment" in their name
```

### Find imports
```
Show all files that import "fastapi"
```

### Get file structure
```
Show the structure of app/models/order.py
```

## Capabilities
- **Symbol Search**: Find classes, functions, variables by name or pattern
- **Import Analysis**: Track dependencies and imports across files
- **Structure Overview**: Get complete structure of specific files
- **Cross-Reference**: Find where symbols are defined and used
- **Pattern Matching**: Search using partial names or patterns

## Output Format
The skill provides structured information including:
- File paths (relative to workspace)
- Symbol names and types
- Line numbers for easy navigation
- Function arguments and class methods
- Import relationships

## Technical Details
- Reads JSON data from LSP cache
- Supports pattern matching and filtering
- Provides both summary and detailed views
- Works with Python codebases analyzed by the LSP hook
