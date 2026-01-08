"""LSP Hook for maintaining code structure awareness"""

import json
import subprocess
from pathlib import Path
from typing import Dict, List, Optional
from strands.hooks import HookProvider, BeforeToolCallEvent, AfterToolCallEvent


class LSPHook(HookProvider):
    """Hook that maintains LSP-aware code structure for the workspace"""
    
    def __init__(self, workspace_dir: Path, language: str = "python"):
        self.workspace_dir = Path(workspace_dir)
        self.language = language
        self.lsp_dir = self.workspace_dir / ".lsp"
        self.lsp_dir.mkdir(exist_ok=True)
        
        # Cache files
        self.symbols_file = self.lsp_dir / "symbols.json"
        self.diagnostics_file = self.lsp_dir / "diagnostics.json"
        
        # Load existing data
        self.symbols_cache = self._load_symbols()
        self.diagnostics_cache = self._load_diagnostics()
        
    def register_hooks(self, registry):
        """Register LSP hooks"""
        registry.add_callback(BeforeToolCallEvent, self.on_before_tool_call)
        registry.add_callback(AfterToolCallEvent, self.on_after_tool_call)
    
    def on_before_tool_call(self, event):
        """Analyze code structure before file operations"""
        tool_name = event.tool_use.get('name', '')
        
        # Only analyze before read_file (to understand what we're reading)
        # Skip write_file and edit_file (we'll analyze after changes)
        if tool_name == 'read_file':
            file_path = self._extract_file_path(event.tool_use)
            if file_path and self._is_code_file(file_path):
                # Analyze and cache structure
                structure = self._get_file_structure(file_path)
                if structure:
                    print(f"🔍 LSP: Analyzing {file_path}")
                    print(f"   Classes: {len(structure.get('classes', []))}")
                    print(f"   Functions: {len(structure.get('functions', []))}")
                    print(f"   Imports: {len(structure.get('imports', []))}")
                    
                    # Persist to .lsp folder
                    self._save_symbols()
    
    def on_after_tool_call(self, event):
        """Update LSP cache after file modifications"""
        tool_name = event.tool_use.get('name', '')
        
        if tool_name in ['write_file', 'edit_file']:
            file_path = self._extract_file_path(event.tool_use)
            if file_path and self._is_code_file(file_path):
                print(f"🔄 LSP: Refreshing structure for {file_path}")
                
                # Refresh structure cache
                self._refresh_file_structure(file_path)
                # Run diagnostics
                self._run_diagnostics(file_path)
                
                # Persist updates
                self._save_symbols()
                self._save_diagnostics()
                
                if file_path in self.diagnostics_cache:
                    errors = self.diagnostics_cache[file_path].get('errors', [])
                    if errors:
                        print(f"❌ LSP: Syntax errors found in {file_path}")
                    else:
                        print(f"✅ LSP: No syntax errors in {file_path}")
    
    def _load_symbols(self) -> Dict:
        """Load symbols cache from file"""
        if self.symbols_file.exists():
            try:
                with open(self.symbols_file, 'r') as f:
                    return json.load(f)
            except Exception:
                pass
        return {}
    
    def _save_symbols(self):
        """Save symbols cache to file"""
        try:
            with open(self.symbols_file, 'w') as f:
                json.dump(self.symbols_cache, f, indent=2)
        except Exception as e:
            print(f"Warning: Could not save LSP symbols: {e}")
    
    def _load_diagnostics(self) -> Dict:
        """Load diagnostics cache from file"""
        if self.diagnostics_file.exists():
            try:
                with open(self.diagnostics_file, 'r') as f:
                    return json.load(f)
            except Exception:
                pass
        return {}
    
    def _save_diagnostics(self):
        """Save diagnostics cache to file"""
        try:
            with open(self.diagnostics_file, 'w') as f:
                json.dump(self.diagnostics_cache, f, indent=2)
        except Exception as e:
            print(f"Warning: Could not save LSP diagnostics: {e}")
    
    def _extract_file_path(self, tool_use: dict) -> Optional[str]:
        """Extract file path from tool use parameters"""
        if 'input' in tool_use:
            input_data = tool_use['input']
            return input_data.get('path') or input_data.get('file_path')
        return None
    
    def _is_code_file(self, file_path: str) -> bool:
        """Check if file is a code file"""
        code_extensions = {'.py', '.js', '.ts', '.tsx', '.jsx', '.java', '.cpp', '.c', '.go', '.rs'}
        return Path(file_path).suffix.lower() in code_extensions
    
    def _get_file_structure(self, file_path: str) -> Optional[Dict]:
        """Get cached or generate file structure using LSP-like analysis"""
        abs_path = str(self.workspace_dir / file_path)
        
        if abs_path in self.symbols_cache:
            return self.symbols_cache[abs_path]
        
        structure = self._analyze_file_structure(abs_path)
        self.symbols_cache[abs_path] = structure
        return structure
    
    def _analyze_file_structure(self, file_path: str) -> Dict:
        """Analyze file structure (simplified LSP-like analysis)"""
        try:
            with open(file_path, 'r') as f:
                content = f.read()
            
            if file_path.endswith('.py'):
                return self._analyze_python_structure(content)
            elif file_path.endswith(('.js', '.jsx', '.ts', '.tsx')):
                return self._analyze_javascript_structure(content)
            # Add other language analyzers as needed
            
        except Exception:
            return {}
        
        return {}
    
    def _analyze_python_structure(self, content: str) -> Dict:
        """Simple Python structure analysis"""
        import ast
        
        try:
            tree = ast.parse(content)
            structure = {
                'classes': [],
                'functions': [],
                'imports': [],
                'variables': []
            }
            
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    structure['classes'].append({
                        'name': node.name,
                        'line': node.lineno,
                        'methods': [n.name for n in node.body if isinstance(n, ast.FunctionDef)]
                    })
                elif isinstance(node, ast.FunctionDef):
                    structure['functions'].append({
                        'name': node.name,
                        'line': node.lineno,
                        'args': [arg.arg for arg in node.args.args]
                    })
                elif isinstance(node, (ast.Import, ast.ImportFrom)):
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            structure['imports'].append(alias.name)
                    else:
                        structure['imports'].append(f"{node.module}.{node.names[0].name}")
            
            return structure
            
        except Exception:
            return {}
    
    def _analyze_javascript_structure(self, content: str) -> Dict:
        """Simple JavaScript/TypeScript structure analysis using regex"""
        import re
        
        structure = {
            'classes': [],
            'functions': [],
            'imports': [],
            'exports': []
        }
        
        lines = content.split('\n')
        
        # Match class declarations
        class_pattern = re.compile(r'^\s*(?:export\s+)?class\s+(\w+)')
        # Match function declarations (function keyword, arrow functions, methods)
        func_pattern = re.compile(r'^\s*(?:export\s+)?(?:async\s+)?(?:function\s+(\w+)|(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s*)?\(|(\w+)\s*\()')
        # Match imports
        import_pattern = re.compile(r'^\s*import\s+(?:{[^}]+}|[\w*]+)\s+from\s+[\'"]([^\'"]+)[\'"]')
        # Match exports
        export_pattern = re.compile(r'^\s*export\s+(?:default\s+)?(?:class|function|const|let|var)\s+(\w+)')
        
        for line_num, line in enumerate(lines, 1):
            # Check for class
            class_match = class_pattern.match(line)
            if class_match:
                structure['classes'].append({
                    'name': class_match.group(1),
                    'line': line_num,
                    'methods': []  # Could parse methods if needed
                })
            
            # Check for function
            func_match = func_pattern.match(line)
            if func_match:
                func_name = func_match.group(1) or func_match.group(2) or func_match.group(3)
                if func_name:
                    structure['functions'].append({
                        'name': func_name,
                        'line': line_num,
                        'args': []  # Could parse args if needed
                    })
            
            # Check for import
            import_match = import_pattern.match(line)
            if import_match:
                structure['imports'].append(import_match.group(1))
            
            # Check for export
            export_match = export_pattern.match(line)
            if export_match:
                structure['exports'].append(export_match.group(1))
        
        return structure
    
    def _format_structure_context(self, file_path: str, structure: Dict) -> str:
        """Format structure information for display"""
        lines = [f"## Code Structure: {file_path}"]
        
        if structure.get('classes'):
            lines.append("### Classes:")
            for cls in structure['classes']:
                methods = ', '.join(cls['methods']) if cls['methods'] else 'None'
                lines.append(f"- {cls['name']} (line {cls['line']}) - methods: {methods}")
        
        if structure.get('functions'):
            lines.append("### Functions:")
            for func in structure['functions']:
                args = ', '.join(func['args']) if func['args'] else 'None'
                lines.append(f"- {func['name']}({args}) (line {func['line']})")
        
        if structure.get('imports'):
            lines.append("### Imports:")
            for imp in structure['imports'][:10]:  # Limit to first 10
                lines.append(f"- {imp}")
        
        return '\n'.join(lines)
    
    def _refresh_file_structure(self, file_path: str):
        """Refresh structure cache for a file"""
        abs_path = str(self.workspace_dir / file_path)
        if abs_path in self.symbols_cache:
            del self.symbols_cache[abs_path]
        self._get_file_structure(file_path)
    
    def _run_diagnostics(self, file_path: str):
        """Run basic diagnostics on the file"""
        abs_path = str(self.workspace_dir / file_path)
        
        if file_path.endswith('.py'):
            try:
                # Simple syntax check
                result = subprocess.run(
                    ['python', '-m', 'py_compile', abs_path],
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                
                if result.returncode != 0:
                    self.diagnostics_cache[abs_path] = {
                        'errors': [result.stderr],
                        'warnings': []
                    }
                else:
                    self.diagnostics_cache[abs_path] = {
                        'errors': [],
                        'warnings': []
                    }
                    
            except Exception:
                pass
        
        elif file_path.endswith(('.js', '.jsx', '.ts', '.tsx')):
            try:
                # Try Node.js syntax check
                result = subprocess.run(
                    ['node', '--check', abs_path],
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                
                if result.returncode != 0:
                    self.diagnostics_cache[abs_path] = {
                        'errors': [result.stderr],
                        'warnings': []
                    }
                else:
                    self.diagnostics_cache[abs_path] = {
                        'errors': [],
                        'warnings': []
                    }
                    
            except FileNotFoundError:
                # Node.js not installed, skip diagnostics
                pass
            except Exception:
                pass
    
    def get_workspace_overview(self) -> str:
        """Get overview of entire workspace structure"""
        overview = ["# Workspace Structure Overview"]
        
        for file_path, structure in self.symbols_cache.items():
            rel_path = Path(file_path).relative_to(self.workspace_dir)
            
            if structure:
                overview.append(f"\n## {rel_path}")
                if structure.get('classes'):
                    overview.append(f"Classes: {', '.join([c['name'] for c in structure['classes']])}")
                if structure.get('functions'):
                    overview.append(f"Functions: {', '.join([f['name'] for f in structure['functions']])}")
        
        return '\n'.join(overview)
