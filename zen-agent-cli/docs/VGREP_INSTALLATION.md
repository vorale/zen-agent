# Vgrep Installation Guide

Vgrep is a semantic code search system with LanceDB backend, supporting multiple embedding providers (Jina AI, Amazon Bedrock) and reranking. The zen-agent-cli uses vgrep for the `semantic_search` tool.

## Overview

- **Repository**: `https://gitlab.aws.dev/fredzh/vgrep` (internal)
- **Architecture**: Python CLI + FastAPI Backend + LanceDB
- **Fallback**: If vgrep is not installed, zen-agent-cli falls back to ripgrep

## Prerequisites

- Python 3.10+
- pip or uv (recommended)
- API keys for embedding provider (Jina AI or AWS Bedrock)

## Installation

### Step 1: Clone the Repository

```bash
git clone https://gitlab.aws.dev/fredzh/vgrep.git ~/Downloads/gitlab/vgrep
cd ~/Downloads/gitlab/vgrep
```

### Step 2: Install Backend

```bash
cd backend
cp config.yaml.example config.yaml
# Edit config.yaml with your API keys (see Configuration below)
pip install -e .
```

### Step 3: Install CLI

```bash
# Using uv (recommended)
uv tool install -e cli/

# Or with pip
pip install -e cli/
```

### Step 4: Verify Installation

```bash
# Check CLI is available
vgrep --help

# Check version
which vgrep
```

## Configuration

Edit `backend/config.yaml` with your embedding provider settings:

### Option A: Jina AI (Recommended for Code)

```yaml
embedding_provider: "jina"
jina_api_key: "jina_xxxx..."
jina_embedding_model: "jina-code-embeddings-0.5b"  # or 1.5b
jina_embedding_dim: 896  # 896 for 0.5b, 1536 for 1.5b
jina_batch_size: 1

# Optional: Enable reranking for better results
rerank_enabled: true
rerank_model: "jina-reranker-v3"
rerank_api_key: "jina_xxxx..."
rerank_top_n: 10
```

### Option B: AWS Bedrock

```yaml
embedding_provider: "bedrock"
embedding_model: "amazon.titan-embed-text-v2:0"
embedding_dim: 1024
aws_region: "us-east-1"
```

## Running Vgrep

### Start the Backend Server

```bash
# Start server (runs on http://localhost:8765)
vgrep-server

# With logging
mkdir -p logs && vgrep-server 2>&1 | tee "logs/vgrep-$(date +%Y%m%d_%H%M%S).log"
```

### Index Your Codebase

```bash
# Navigate to your project
cd /path/to/your/project

# Index and watch for changes
vgrep watch

# Dry run to see what would be indexed
vgrep watch --dry-run

# Exclude patterns
vgrep watch -e "*.md" -e "*.json" -e "node_modules/*"
```

### Search

```bash
# Basic search
vgrep search "authentication logic"

# Limit results
vgrep search "database query" -m 20

# Filter by language
vgrep search "error handling" -l python

# Filter by path pattern
vgrep search "config loader" -p "*.py"
vgrep search "api routes" -p "src/*.js"
```

## Environment Variables

```bash
# Add to ~/.zshrc or ~/.bashrc
export VGREP_BACKEND=http://localhost:8765  # Backend URL
export VGREP_STORE=my-project               # Store name (optional)
```

## Usage in zen-agent-cli

The `semantic_search` tool automatically uses vgrep when available:

```python
# In agent conversation, the tool is called as:
semantic_search("error handling function")
semantic_search("database connection", workspace_dir="src/")
semantic_search("authentication", file_pattern="*.py")
```

### How It Works

1. **Primary**: Calls `vgrep search <query>` with optional file pattern
2. **Fallback**: If vgrep unavailable, uses ripgrep for exact pattern matching
3. **Results**: Returns file paths, line ranges, and relevance scores

## Store Management

```bash
# Create a new store
vgrep init

# List all stores
vgrep stores

# Delete current store (useful when changing embedding model)
vgrep purge
```

## Troubleshooting

### "vgrep: command not found"

1. Ensure CLI is installed: `uv tool install -e cli/`
2. Check PATH includes uv tools: `echo $PATH`
3. Try reinstalling: `uv tool install -e cli/ --force`

### "Connection refused" or Backend Errors

1. Ensure backend is running: `vgrep-server`
2. Check backend URL: `echo $VGREP_BACKEND`
3. Check server logs for errors

### "Dimension mismatch error"

This happens when changing embedding models. Fix:
```bash
vgrep purge  # Delete existing store
vgrep watch  # Re-index with new model
```

### Hidden Folders Being Indexed

Update CLI:
```bash
uv tool install -e cli/ --force
```

### Fallback to Ripgrep

If vgrep is not available, zen-agent-cli automatically falls back to ripgrep:
```
(Ripgrep fallback - vgrep unavailable)
```

To install ripgrep:
```bash
# macOS
brew install ripgrep

# Ubuntu/Debian
sudo apt install ripgrep
```

## Quick Reference

| Command | Description |
|---------|-------------|
| `vgrep-server` | Start backend server |
| `vgrep watch` | Index current directory |
| `vgrep search "query"` | Semantic search |
| `vgrep search "q" -l python` | Filter by language |
| `vgrep search "q" -p "*.py"` | Filter by path pattern |
| `vgrep stores` | List all stores |
| `vgrep purge` | Delete current store |
| `vgrep init` | Create new store |
