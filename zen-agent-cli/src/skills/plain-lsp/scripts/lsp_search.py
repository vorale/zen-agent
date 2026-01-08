#!/usr/bin/env python3
"""
LSP Search Script - Search and analyze code structure from LSP symbols data
"""

import json
import sys
import re
from pathlib import Path
from typing import Dict, List, Any, Optional


class LSPSearcher:
    def __init__(self, symbols_file: str):
        self.symbols_file = Path(symbols_file)
        self.symbols_data = self._load_symbols()
    
    def _load_symbols(self) -> Dict[str, Any]:
        """Load symbols data from JSON file"""
        try:
            with open(self.symbols_file, 'r') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading symbols file: {e}")
            return {}
    
    def find_classes(self, pattern: Optional[str] = None) -> List[Dict]:
        """Find all classes, optionally filtered by pattern"""
        results = []
        
        for file_path, data in self.symbols_data.items():
            for cls in data.get('classes', []):
                if pattern is None or re.search(pattern, cls['name'], re.IGNORECASE):
                    results.append({
                        'type': 'class',
                        'name': cls['name'],
                        'file': file_path,
                        'line': cls['line'],
                        'methods': cls.get('methods', [])
                    })
        
        return sorted(results, key=lambda x: (x['file'], x['line']))
    
    def find_functions(self, pattern: Optional[str] = None) -> List[Dict]:
        """Find all functions, optionally filtered by pattern"""
        results = []
        
        for file_path, data in self.symbols_data.items():
            for func in data.get('functions', []):
                if pattern is None or re.search(pattern, func['name'], re.IGNORECASE):
                    results.append({
                        'type': 'function',
                        'name': func['name'],
                        'file': file_path,
                        'line': func['line'],
                        'args': func.get('args', [])
                    })
        
        return sorted(results, key=lambda x: (x['file'], x['line']))
    
    def find_imports(self, pattern: Optional[str] = None) -> List[Dict]:
        """Find all imports, optionally filtered by pattern"""
        results = []
        
        for file_path, data in self.symbols_data.items():
            for imp in data.get('imports', []):
                if pattern is None or re.search(pattern, imp, re.IGNORECASE):
                    results.append({
                        'type': 'import',
                        'name': imp,
                        'file': file_path
                    })
        
        return sorted(results, key=lambda x: (x['file'], x['name']))
    
    def find_symbol(self, symbol_name: str) -> List[Dict]:
        """Find a specific symbol (class or function) by exact name"""
        results = []
        
        # Search classes
        for file_path, data in self.symbols_data.items():
            for cls in data.get('classes', []):
                if cls['name'] == symbol_name:
                    results.append({
                        'type': 'class',
                        'name': cls['name'],
                        'file': file_path,
                        'line': cls['line'],
                        'methods': cls.get('methods', [])
                    })
            
            # Search functions
            for func in data.get('functions', []):
                if func['name'] == symbol_name:
                    results.append({
                        'type': 'function',
                        'name': func['name'],
                        'file': file_path,
                        'line': func['line'],
                        'args': func.get('args', [])
                    })
        
        return sorted(results, key=lambda x: (x['file'], x['line']))
    
    def get_file_structure(self, file_pattern: str) -> List[Dict]:
        """Get complete structure of files matching pattern"""
        results = []
        
        for file_path, data in self.symbols_data.items():
            if re.search(file_pattern, file_path, re.IGNORECASE):
                file_info = {
                    'file': file_path,
                    'classes': data.get('classes', []),
                    'functions': data.get('functions', []),
                    'imports': data.get('imports', []),
                    'variables': data.get('variables', [])
                }
                results.append(file_info)
        
        return results
    
    def search_all(self, pattern: str) -> Dict[str, List]:
        """Search for pattern across all symbol types"""
        return {
            'classes': self.find_classes(pattern),
            'functions': self.find_functions(pattern),
            'imports': self.find_imports(pattern)
        }
    
    def get_stats(self) -> Dict[str, int]:
        """Get statistics about the codebase"""
        stats = {
            'files': len(self.symbols_data),
            'classes': 0,
            'functions': 0,
            'imports': 0
        }
        
        for data in self.symbols_data.values():
            stats['classes'] += len(data.get('classes', []))
            stats['functions'] += len(data.get('functions', []))
            stats['imports'] += len(data.get('imports', []))
        
        return stats


def format_results(results: List[Dict], result_type: str = "symbol") -> str:
    """Format search results for display"""
    if not results:
        return f"No {result_type}s found."
    
    output = []
    output.append(f"Found {len(results)} {result_type}(s):\n")
    
    for result in results:
        if result['type'] == 'class':
            methods_str = f" (methods: {', '.join(result['methods'])})" if result['methods'] else ""
            output.append(f"📁 Class: {result['name']} - {result['file']}:{result['line']}{methods_str}")
        
        elif result['type'] == 'function':
            args_str = f"({', '.join(result['args'])})" if result['args'] else "()"
            output.append(f"🔧 Function: {result['name']}{args_str} - {result['file']}:{result['line']}")
        
        elif result['type'] == 'import':
            output.append(f"📦 Import: {result['name']} - {result['file']}")
    
    return '\n'.join(output)


def format_file_structure(file_data: Dict) -> str:
    """Format file structure for display"""
    output = []
    output.append(f"📄 File: {file_data['file']}")
    
    if file_data['classes']:
        output.append("  Classes:")
        for cls in file_data['classes']:
            methods_str = f" (methods: {', '.join(cls['methods'])})" if cls['methods'] else ""
            output.append(f"    📁 {cls['name']} (line {cls['line']}){methods_str}")
    
    if file_data['functions']:
        output.append("  Functions:")
        for func in file_data['functions']:
            args_str = f"({', '.join(func['args'])})" if func['args'] else "()"
            output.append(f"    🔧 {func['name']}{args_str} (line {func['line']})")
    
    if file_data['imports']:
        output.append("  Imports:")
        for imp in file_data['imports'][:10]:  # Limit to first 10
            output.append(f"    📦 {imp}")
        if len(file_data['imports']) > 10:
            output.append(f"    ... and {len(file_data['imports']) - 10} more")
    
    return '\n'.join(output)


def main():
    if len(sys.argv) < 2:
        print("Usage: python lsp_search.py <command> [pattern]")
        print("Commands:")
        print("  classes [pattern]     - Find classes")
        print("  functions [pattern]   - Find functions") 
        print("  imports [pattern]     - Find imports")
        print("  symbol <name>         - Find specific symbol")
        print("  file <pattern>        - Show file structure")
        print("  search <pattern>      - Search all types")
        print("  stats                 - Show codebase statistics")
        return
    
    # Use .lsp folder in current working directory
    symbols_file = Path.cwd() / ".lsp" / "symbols.json"
    
    if not symbols_file.exists():
        print(f"Error: LSP symbols file not found at {symbols_file}")
        print("Make sure you're in the workspace directory and LSP data has been generated.")
        return
    
    searcher = LSPSearcher(str(symbols_file))
    command = sys.argv[1].lower()
    pattern = sys.argv[2] if len(sys.argv) > 2 else None
    
    if command == "classes":
        results = searcher.find_classes(pattern)
        print(format_results(results, "class"))
    
    elif command == "functions":
        results = searcher.find_functions(pattern)
        print(format_results(results, "function"))
    
    elif command == "imports":
        results = searcher.find_imports(pattern)
        print(format_results(results, "import"))
    
    elif command == "symbol" and pattern:
        results = searcher.find_symbol(pattern)
        print(format_results(results, "symbol"))
    
    elif command == "file" and pattern:
        results = searcher.get_file_structure(pattern)
        for file_data in results:
            print(format_file_structure(file_data))
            print()
    
    elif command == "search" and pattern:
        results = searcher.search_all(pattern)
        for symbol_type, items in results.items():
            if items:
                print(f"\n{symbol_type.title()}:")
                print(format_results(items, symbol_type.rstrip('s')))
    
    elif command == "stats":
        stats = searcher.get_stats()
        print("📊 Codebase Statistics:")
        print(f"  Files: {stats['files']}")
        print(f"  Classes: {stats['classes']}")
        print(f"  Functions: {stats['functions']}")
        print(f"  Imports: {stats['imports']}")
    
    else:
        print(f"Unknown command: {command}")


if __name__ == "__main__":
    main()
