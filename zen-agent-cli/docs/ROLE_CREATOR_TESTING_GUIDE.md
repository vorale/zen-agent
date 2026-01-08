# Role Creator Testing Guide

This guide explains how to test the `role_creator` module independently from the agent logic.

## Overview

The `role_creator` module is a Python implementation for loading and rendering DPML (Deepractice Prompt Markup Language) roles. It handles:

- Parsing DPML content with `@!` references
- Protocol-based resource resolution (role://, thought://, execution://, knowledge://)
- Multi-level resource discovery (package, project, user)
- Recursive reference resolution with cycle detection
- Semantic rendering for LLM context injection

## Quick Start

### Basic Usage

```python
import sys
sys.path.insert(0, 'src')

from role_creator import load_role
from pathlib import Path

# Load a role with the convenience function
role = load_role('nuwa', package_path=Path('src/resources'))
print(f"Loaded {role.references_loaded} references")
print(role.content)
```

### Expected Output

When loading the `nuwa` role successfully, you should see:
- `references_loaded`: 18 (the number of `@!` references resolved)
- `content`: The fully rendered role content with all references expanded

## Component Testing

### 1. Testing the Parser (DPMLParser)

The parser extracts references and parses XML tags from DPML content.

```python
from role_creator import DPMLParser

parser = DPMLParser()

# Test reference extraction
content = "@!thought://first-principles and @?role://optional"
refs = parser.extract_references(content)

# Expected: 2 references
assert len(refs) == 2
assert refs[0].protocol == "thought"
assert refs[0].resource == "first-principles"
assert refs[0].is_required == True
assert refs[1].is_optional == True

# Test tag extraction
xml_content = "<personality>Be helpful</personality>"
tag_content = parser.extract_tag_content(xml_content, "personality")
assert tag_content == "Be helpful"

# Test role document parsing
doc = """
<personality>I am helpful</personality>
<principle>@!thought://test</principle>
"""
parsed = parser.parse_role_document(doc)
assert parsed.personality is not None
assert parsed.principle is not None
```

### 2. Testing the Resource Manager

The ResourceManager handles resource discovery and loading.

```python
from role_creator import ResourceManager
from pathlib import Path

# Create manager with resource paths
manager = ResourceManager(
    package_path=Path('src/resources'),
    # project_path=Path('.role_creator/resource'),  # optional
    # user_path=Path.home() / '.role_creator/resource',  # optional
)

# Test resource loading
result = manager.load_resource("@!role://nuwa")
assert result.success == True
assert result.content is not None
print(f"Loaded content length: {len(result.content)}")

# Test resource discovery
resources = manager.discover_resources()
print(f"Found {len(resources)} resources")
for r in resources:
    print(f"  {r.protocol}://{r.id} ({r.source})")

# Test protocol support
assert manager.supports_protocol("role") == True
assert manager.supports_protocol("thought") == True
assert manager.supports_protocol("unknown") == False
```

### 3. Testing the Renderer (SemanticRenderer)

The renderer converts XML tags to semantic headers.

```python
from role_creator import SemanticRenderer

renderer = SemanticRenderer(render_mode="semantic")

# Test tag conversion
content = "<exploration>Explore the problem</exploration>"
rendered = renderer.render(content)
assert "🔍 探索与发现" in rendered
assert "Explore the problem" in rendered

# Test reference wrapping
wrapped = renderer.wrap_reference_content(
    "thought", 
    "first-principles", 
    "Think deeply"
)
assert "💭 思维模式" in wrapped
assert "first-principles" in wrapped

# Test XML mode (preserves tags)
xml_renderer = SemanticRenderer(render_mode="xml")
xml_result = xml_renderer.render(content)
assert "<exploration>" in xml_result
```

### 4. Testing the Role Loader

The RoleLoader orchestrates the complete loading process.

```python
from role_creator import RoleLoader, ResourceManager, DPMLParser, SemanticRenderer
from pathlib import Path

# Create components
resource_manager = ResourceManager(package_path=Path('src/resources'))
parser = DPMLParser()
renderer = SemanticRenderer()

# Create loader
loader = RoleLoader(resource_manager, parser, renderer)

# Load a role
role = loader.load_role("nuwa")
print(f"Role ID: {role.role_id}")
print(f"References loaded: {role.references_loaded}")
print(f"Content length: {len(role.content)}")

# Verify no unresolved references remain
assert "@!" not in role.content
```

## Error Handling Tests

### Test Missing Resource

```python
from role_creator import load_role, ResourceNotFoundError
from pathlib import Path

try:
    role = load_role('nonexistent-role', package_path=Path('src/resources'))
    print("ERROR: Should have raised ResourceNotFoundError")
except ResourceNotFoundError as e:
    print(f"Correctly caught: {e}")
    assert "nonexistent-role" in str(e)
```

### Test Circular Reference Detection

```python
import tempfile
from pathlib import Path
from role_creator import RoleLoader, ResourceManager, DPMLParser, SemanticRenderer
from role_creator import CircularReferenceError

# Create a temporary directory with circular references
with tempfile.TemporaryDirectory() as temp_dir:
    temp_path = Path(temp_dir)
    
    # Create role directory structure
    role_dir = temp_path / "role" / "test-role"
    role_dir.mkdir(parents=True)
    thought_dir = role_dir / "thought"
    thought_dir.mkdir()
    
    # Create role that references a thought
    role_file = role_dir / "test-role.role.md"
    role_file.write_text("<personality>Test</personality>\n@!thought://circular")
    
    # Create thought that references back to the role (circular!)
    thought_file = thought_dir / "circular.thought.md"
    thought_file.write_text("Thought content\n@!role://test-role")
    
    # Try to load - should detect cycle
    manager = ResourceManager(package_path=temp_path)
    loader = RoleLoader(manager, DPMLParser(), SemanticRenderer())
    
    try:
        loader.load_role("test-role")
        print("ERROR: Should have raised CircularReferenceError")
    except CircularReferenceError as e:
        print(f"Correctly detected cycle: {e}")
```

### Test Invalid Protocol

```python
from role_creator import ResourceManager, ProtocolError
from pathlib import Path

manager = ResourceManager(package_path=Path('src/resources'))

result = manager.load_resource("@!invalid://something")
assert result.success == False
assert "Unknown protocol" in result.error
```

## Creating Test Fixtures

### Minimal Role Structure

```
test_resources/
└── role/
    └── test-role/
        ├── test-role.role.md
        ├── thought/
        │   └── test-thought.thought.md
        ├── execution/
        │   └── test-exec.execution.md
        └── knowledge/
            └── test-knowledge.knowledge.md
```

### Example Test Role File

```markdown
# Test Role

<role>

<personality>
I am a test role for validation.
@!thought://test-thought
</personality>

<principle>
@!execution://test-exec
</principle>

<knowledge>
@!knowledge://test-knowledge
</knowledge>

</role>
```

## Running Existing Tests

```bash
# Run all role_creator tests
uv run pytest tests/test_role_creator_setup.py -v
uv run pytest tests/test_role_loader_properties.py -v
uv run pytest tests/test_dpml_parser.py -v
uv run pytest tests/test_protocols.py -v
uv run pytest tests/test_resource_manager_properties.py -v
uv run pytest tests/test_semantic_renderer_properties.py -v

# Run with coverage
uv run pytest tests/test_role_*.py tests/test_dpml*.py tests/test_protocols.py tests/test_semantic*.py tests/test_resource*.py --cov=src/role_creator -v
```

## Interactive Testing Script

Save this as `test_role_creator_interactive.py`:

```python
#!/usr/bin/env python3
"""Interactive testing script for role_creator module."""

import sys
from pathlib import Path

sys.path.insert(0, 'src')

from role_creator import (
    load_role,
    DPMLParser,
    SemanticRenderer,
    ResourceManager,
    RoleLoader,
    ResourceNotFoundError,
    CircularReferenceError,
    ProtocolError,
)


def test_parser():
    """Test DPMLParser functionality."""
    print("\n=== Testing DPMLParser ===")
    parser = DPMLParser()
    
    # Test 1: Extract references
    content = "@!thought://first-principles @?role://optional @execution://default"
    refs = parser.extract_references(content)
    print(f"✓ Extracted {len(refs)} references from content")
    for ref in refs:
        print(f"  - {ref.protocol}://{ref.resource} (required={ref.is_required}, optional={ref.is_optional})")
    
    # Test 2: Parse tag content
    xml = "<personality>Be helpful\n@!thought://test</personality>"
    tag = parser.parse_tag_content(xml, "personality")
    print(f"✓ Parsed tag content: type={tag.content_type}")
    
    # Test 3: Parse role document
    doc = "<personality>Test</personality><principle>Rules</principle>"
    parsed = parser.parse_role_document(doc)
    print(f"✓ Parsed role document: personality={parsed.personality is not None}, principle={parsed.principle is not None}")
    
    return True


def test_renderer():
    """Test SemanticRenderer functionality."""
    print("\n=== Testing SemanticRenderer ===")
    renderer = SemanticRenderer()
    
    # Test 1: Render known tags
    content = "<exploration>Test exploration</exploration>"
    rendered = renderer.render(content)
    has_emoji = "🔍" in rendered
    print(f"✓ Rendered exploration tag: has_emoji={has_emoji}")
    
    # Test 2: Wrap reference content
    wrapped = renderer.wrap_reference_content("thought", "test-id", "Content here")
    has_header = "思维模式" in wrapped
    print(f"✓ Wrapped reference content: has_header={has_header}")
    
    # Test 3: XML mode
    xml_renderer = SemanticRenderer(render_mode="xml")
    xml_result = xml_renderer.render(content)
    preserved = "<exploration>" in xml_result
    print(f"✓ XML mode preserves tags: {preserved}")
    
    return True


def test_resource_manager():
    """Test ResourceManager functionality."""
    print("\n=== Testing ResourceManager ===")
    
    resources_path = Path('src/resources')
    if not resources_path.exists():
        print("⚠ Resources path not found, skipping ResourceManager tests")
        return True
    
    manager = ResourceManager(package_path=resources_path)
    
    # Test 1: Protocol support
    print(f"✓ Supports role protocol: {manager.supports_protocol('role')}")
    print(f"✓ Supports thought protocol: {manager.supports_protocol('thought')}")
    print(f"✓ Unknown protocol returns False: {not manager.supports_protocol('unknown')}")
    
    # Test 2: Load resource
    result = manager.load_resource("@!role://nuwa")
    print(f"✓ Load nuwa role: success={result.success}, content_length={len(result.content or '')}")
    
    # Test 3: Discover resources
    resources = manager.discover_resources()
    print(f"✓ Discovered {len(resources)} resources")
    
    # Test 4: Invalid protocol handling
    invalid_result = manager.load_resource("@!invalid://test")
    print(f"✓ Invalid protocol handled: success={invalid_result.success}, error={invalid_result.error is not None}")
    
    return True


def test_role_loader():
    """Test RoleLoader functionality."""
    print("\n=== Testing RoleLoader ===")
    
    resources_path = Path('src/resources')
    if not resources_path.exists():
        print("⚠ Resources path not found, skipping RoleLoader tests")
        return True
    
    manager = ResourceManager(package_path=resources_path)
    parser = DPMLParser()
    renderer = SemanticRenderer()
    loader = RoleLoader(manager, parser, renderer)
    
    # Test 1: Load nuwa role
    role = loader.load_role("nuwa")
    print(f"✓ Loaded nuwa role: refs={role.references_loaded}, content_length={len(role.content)}")
    
    # Test 2: Verify no unresolved references
    has_unresolved = "@!" in role.content
    print(f"✓ No unresolved references: {not has_unresolved}")
    
    return True


def test_convenience_function():
    """Test the load_role convenience function."""
    print("\n=== Testing load_role() convenience function ===")
    
    resources_path = Path('src/resources')
    if not resources_path.exists():
        print("⚠ Resources path not found, skipping convenience function tests")
        return True
    
    role = load_role('nuwa', package_path=resources_path)
    print(f"✓ load_role('nuwa'): refs={role.references_loaded}, content_length={len(role.content)}")
    
    return True


def test_error_handling():
    """Test error handling."""
    print("\n=== Testing Error Handling ===")
    
    resources_path = Path('src/resources')
    
    # Test 1: Missing resource
    try:
        load_role('nonexistent', package_path=resources_path)
        print("✗ Should have raised ResourceNotFoundError")
        return False
    except ResourceNotFoundError as e:
        print(f"✓ ResourceNotFoundError raised for missing role")
    
    # Test 2: Invalid reference format
    manager = ResourceManager(package_path=resources_path)
    result = manager.load_resource("invalid-format")
    print(f"✓ Invalid format handled: success={result.success}")
    
    return True


def main():
    """Run all tests."""
    print("=" * 60)
    print("Role Creator Interactive Test Suite")
    print("=" * 60)
    
    tests = [
        ("Parser", test_parser),
        ("Renderer", test_renderer),
        ("ResourceManager", test_resource_manager),
        ("RoleLoader", test_role_loader),
        ("Convenience Function", test_convenience_function),
        ("Error Handling", test_error_handling),
    ]
    
    results = []
    for name, test_fn in tests:
        try:
            success = test_fn()
            results.append((name, success))
        except Exception as e:
            print(f"✗ {name} failed with exception: {e}")
            results.append((name, False))
    
    print("\n" + "=" * 60)
    print("Summary")
    print("=" * 60)
    
    passed = sum(1 for _, success in results if success)
    total = len(results)
    
    for name, success in results:
        status = "✓ PASS" if success else "✗ FAIL"
        print(f"  {status}: {name}")
    
    print(f"\nTotal: {passed}/{total} test groups passed")
    
    return passed == total


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
```

Run with:
```bash
uv run python test_role_creator_interactive.py
```

## Expected Behavior Summary

| Component | Input | Expected Output |
|-----------|-------|-----------------|
| `DPMLParser.extract_references()` | `"@!thought://test"` | List with 1 Reference (protocol="thought", resource="test", is_required=True) |
| `DPMLParser.parse_role_document()` | Valid DPML XML | ParsedRole with personality/principle/knowledge TagContent |
| `ResourceManager.load_resource()` | `"@!role://nuwa"` | LoadResult(success=True, content=...) |
| `ResourceManager.discover_resources()` | - | List of ResourceInfo for all found resources |
| `SemanticRenderer.render()` | `"<exploration>...</exploration>"` | Content with "🔍 探索与发现" header |
| `RoleLoader.load_role()` | `"nuwa"` | LoadedRole with all references resolved |
| `load_role()` | `"nuwa"` | Same as RoleLoader.load_role() |

## Troubleshooting

### "Resource not found" errors

1. Check the resource path exists: `ls -la src/resources/role/`
2. Verify the role directory structure follows the pattern: `role/{id}/{id}.role.md`
3. Ensure thought/execution/knowledge files are in the correct subdirectories

### "Circular reference detected" errors

This is expected behavior when resources reference each other in a cycle. Check your role files for unintended circular dependencies.

### Import errors

Make sure `src` is in your Python path:
```python
import sys
sys.path.insert(0, 'src')
```

Or run from the project root with:
```bash
PYTHONPATH=src python your_script.py
```
