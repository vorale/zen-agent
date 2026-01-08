# Code Retrieval Solution with Jina Code Embeddings

A comprehensive guide for building a code retrieval system using the deployed Jina Code Embeddings endpoint, file watching for real-time indexing, and vector database storage.

## Architecture Overview

```
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│  Code Workspace │────▶│   File Watcher   │────▶│  Chunking Layer │
└─────────────────┘     └──────────────────┘     └────────┬────────┘
                                                          │
                                                          ▼
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│   vgrep CLI     │────▶│  Vector Database │◀────│ Embedding API   │
│ (grep-like tool)│     └────────┬─────────┘     │ (SageMaker)     │
└─────────────────┘              │               └─────────────────┘
                                 ▼
                        ┌──────────────────┐
                        │   Rerank Model   │ (optional)
                        │  (Jina/Cohere)   │
                        └──────────────────┘
```

## Components

### 1. Embedding Service (Already Deployed)

The Jina Code Embeddings model is deployed on SageMaker with:
- Model: `jinaai/jina-code-embeddings-1.5b`
- Max context: 32,768 tokens
- Embedding dimension: 1536 (can truncate to 128-1024)
- API Gateway with IAM authentication

### 2. Supported Programming Languages

The model supports 15+ languages including:
- Python, JavaScript/TypeScript, Java, C/C++, Go, Rust
- Ruby, PHP, Swift, Kotlin, Scala, R, SQL, Shell, HTML/CSS

### 3. Task-Specific Instruction Prefixes

Use appropriate prefixes for different retrieval scenarios:

| Task | Query Prefix | Passage Prefix |
|------|--------------|----------------|
| NL to Code | `Find the most relevant code snippet given the following query:\n` | `Candidate code snippet:\n` |
| Code to Code | `Find an equivalent code snippet given the following code snippet:\n` | `Candidate code snippet:\n` |
| Code to NL | `Find the most relevant comment given the following code snippet:\n` | `Candidate comment:\n` |
| Code Completion | `Find the most relevant completion given the following start of code snippet:\n` | `Candidate completion:\n` |
| Technical QA | `Find the most relevant answer given the following question:\n` | `Candidate answer:\n` |

## Chunking Strategy

### Recommended Approach: Semantic Code Chunking

```python
import ast
import re
from dataclasses import dataclass
from typing import List, Optional

@dataclass
class CodeChunk:
    content: str
    file_path: str
    chunk_type: str  # "function", "class", "module", "block"
    start_line: int
    end_line: int
    name: Optional[str] = None
    parent: Optional[str] = None

class CodeChunker:
    """Semantic code chunker that respects code structure."""
    
    MAX_CHUNK_TOKENS = 8192  # Conservative limit for embedding
    
    def chunk_file(self, file_path: str, content: str) -> List[CodeChunk]:
        """Chunk a file based on its language and structure."""
        ext = file_path.split('.')[-1].lower()
        
        if ext == 'py':
            return self._chunk_python(file_path, content)
        elif ext in ('js', 'ts', 'jsx', 'tsx'):
            return self._chunk_javascript(file_path, content)
        else:
            return self._chunk_generic(file_path, content)
    
    def _chunk_python(self, file_path: str, content: str) -> List[CodeChunk]:
        """Parse Python AST and extract functions/classes."""
        chunks = []
        try:
            tree = ast.parse(content)
            lines = content.split('\n')
            
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    chunk_content = '\n'.join(lines[node.lineno-1:node.end_lineno])
                    chunks.append(CodeChunk(
                        content=chunk_content,
                        file_path=file_path,
                        chunk_type="function",
                        start_line=node.lineno,
                        end_line=node.end_lineno,
                        name=node.name
                    ))
                elif isinstance(node, ast.ClassDef):
                    chunk_content = '\n'.join(lines[node.lineno-1:node.end_lineno])
                    chunks.append(CodeChunk(
                        content=chunk_content,
                        file_path=file_path,
                        chunk_type="class",
                        start_line=node.lineno,
                        end_line=node.end_lineno,
                        name=node.name
                    ))
        except SyntaxError:
            # Fall back to generic chunking
            return self._chunk_generic(file_path, content)
        
        # If no chunks found or file is small, return whole file
        if not chunks or len(content) < 1000:
            return [CodeChunk(
                content=content,
                file_path=file_path,
                chunk_type="module",
                start_line=1,
                end_line=len(content.split('\n'))
            )]
        
        return chunks
    
    def _chunk_generic(self, file_path: str, content: str) -> List[CodeChunk]:
        """Generic chunking for unsupported languages."""
        # Split by common code boundaries
        patterns = [
            r'\n(?=def |function |class |public |private |func )',
            r'\n\n+',  # Double newlines
        ]
        
        chunks = []
        current_chunk = []
        current_line = 1
        
        for line in content.split('\n'):
            current_chunk.append(line)
            
            # Check if we should split
            chunk_text = '\n'.join(current_chunk)
            if len(chunk_text) > 4000:  # Approximate token limit
                chunks.append(CodeChunk(
                    content=chunk_text,
                    file_path=file_path,
                    chunk_type="block",
                    start_line=current_line,
                    end_line=current_line + len(current_chunk) - 1
                ))
                current_line += len(current_chunk)
                current_chunk = []
        
        # Add remaining content
        if current_chunk:
            chunks.append(CodeChunk(
                content='\n'.join(current_chunk),
                file_path=file_path,
                chunk_type="block",
                start_line=current_line,
                end_line=current_line + len(current_chunk) - 1
            ))
        
        return chunks
```

## File Watcher Implementation

```python
import hashlib
import time
from pathlib import Path
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler, FileModifiedEvent, FileCreatedEvent, FileDeletedEvent

class CodeIndexer(FileSystemEventHandler):
    """Watches code files and maintains vector index."""
    
    SUPPORTED_EXTENSIONS = {
        '.py', '.js', '.ts', '.jsx', '.tsx', '.java', '.go', '.rs',
        '.c', '.cpp', '.h', '.hpp', '.rb', '.php', '.swift', '.kt',
        '.scala', '.r', '.sql', '.sh', '.bash', '.html', '.css'
    }
    
    IGNORE_PATTERNS = {
        'node_modules', '__pycache__', '.git', '.venv', 'venv',
        'dist', 'build', '.next', 'target', '.idea', '.vscode'
    }
    
    def __init__(self, workspace_path: str, embedding_client, vector_db):
        self.workspace_path = Path(workspace_path)
        self.embedding_client = embedding_client
        self.vector_db = vector_db
        self.chunker = CodeChunker()
        self.file_hashes = {}  # Track file hashes to detect actual changes
    
    def should_process(self, path: str) -> bool:
        """Check if file should be indexed."""
        path = Path(path)
        
        # Check extension
        if path.suffix.lower() not in self.SUPPORTED_EXTENSIONS:
            return False
        
        # Check ignore patterns
        for part in path.parts:
            if part in self.IGNORE_PATTERNS:
                return False
        
        return True
    
    def get_file_hash(self, content: str) -> str:
        """Generate hash of file content."""
        return hashlib.sha256(content.encode()).hexdigest()
    
    def on_created(self, event):
        if not event.is_directory and self.should_process(event.src_path):
            self.index_file(event.src_path)
    
    def on_modified(self, event):
        if not event.is_directory and self.should_process(event.src_path):
            self.reindex_file(event.src_path)
    
    def on_deleted(self, event):
        if not event.is_directory and self.should_process(event.src_path):
            self.delete_file_chunks(event.src_path)
    
    def on_moved(self, event):
        if not event.is_directory:
            if self.should_process(event.src_path):
                self.delete_file_chunks(event.src_path)
            if self.should_process(event.dest_path):
                self.index_file(event.dest_path)
    
    def index_file(self, file_path: str):
        """Index a new file."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except (UnicodeDecodeError, IOError):
            return
        
        file_hash = self.get_file_hash(content)
        self.file_hashes[file_path] = file_hash
        
        # Chunk the file
        chunks = self.chunker.chunk_file(file_path, content)
        
        # Get embeddings
        relative_path = str(Path(file_path).relative_to(self.workspace_path))
        
        for i, chunk in enumerate(chunks):
            # Add instruction prefix for indexing
            prefixed_content = f"Candidate code snippet:\n{chunk.content}"
            
            embedding = self.embedding_client.get_embedding(prefixed_content)
            
            self.vector_db.upsert(
                id=f"{relative_path}::chunk_{i}",
                vector=embedding,
                metadata={
                    "file_path": relative_path,
                    "file_hash": file_hash,
                    "chunk_index": i,
                    "chunk_type": chunk.chunk_type,
                    "start_line": chunk.start_line,
                    "end_line": chunk.end_line,
                    "name": chunk.name,
                    "content": chunk.content[:1000],  # Store preview
                    "indexed_at": time.time()
                }
            )
        
        print(f"Indexed {len(chunks)} chunks from {relative_path}")
    
    def reindex_file(self, file_path: str):
        """Reindex a modified file."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except (UnicodeDecodeError, IOError):
            return
        
        # Check if content actually changed
        new_hash = self.get_file_hash(content)
        if self.file_hashes.get(file_path) == new_hash:
            return  # No actual change
        
        # Delete old chunks and reindex
        self.delete_file_chunks(file_path)
        self.index_file(file_path)
    
    def delete_file_chunks(self, file_path: str):
        """Delete all chunks for a file."""
        relative_path = str(Path(file_path).relative_to(self.workspace_path))
        
        self.vector_db.delete(
            filter={"file_path": {"$eq": relative_path}}
        )
        
        self.file_hashes.pop(file_path, None)
        print(f"Deleted chunks for {relative_path}")
    
    def initial_index(self):
        """Index all existing files in workspace."""
        print(f"Starting initial index of {self.workspace_path}")
        
        for file_path in self.workspace_path.rglob('*'):
            if file_path.is_file() and self.should_process(str(file_path)):
                self.index_file(str(file_path))
        
        print("Initial indexing complete")
    
    def start_watching(self):
        """Start the file watcher."""
        observer = Observer()
        observer.schedule(self, str(self.workspace_path), recursive=True)
        observer.start()
        print(f"Watching {self.workspace_path} for changes...")
        return observer
```

## Embedding Client

```python
import json
import boto3
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest
import requests

class EmbeddingClient:
    """Client for the deployed Jina Code Embeddings API."""
    
    def __init__(self, api_url: str, region: str = "us-east-1"):
        self.api_url = api_url.rstrip('/')
        self.region = region
        self.session = boto3.Session()
    
    def get_embedding(self, text: str) -> list:
        """Get embedding for a single text."""
        endpoint = f"{self.api_url}/predict"
        payload = {"inputs": text}
        
        credentials = self.session.get_credentials()
        request = AWSRequest(
            method="POST",
            url=endpoint,
            data=json.dumps(payload),
            headers={"Content-Type": "application/json"},
        )
        SigV4Auth(credentials, "execute-api", self.region).add_auth(request)
        
        response = requests.post(
            endpoint,
            data=json.dumps(payload),
            headers=dict(request.headers),
        )
        response.raise_for_status()
        return response.json()
    
    def get_embeddings_batch(self, texts: list, batch_size: int = 10) -> list:
        """Get embeddings for multiple texts."""
        embeddings = []
        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            for text in batch:
                embeddings.append(self.get_embedding(text))
        return embeddings
```

## Vector Database Integration

### Option 1: Pinecone

```python
from pinecone import Pinecone, ServerlessSpec

class PineconeVectorDB:
    def __init__(self, api_key: str, index_name: str = "code-embeddings"):
        self.pc = Pinecone(api_key=api_key)
        self.index_name = index_name
        
        # Create index if not exists
        if index_name not in self.pc.list_indexes().names():
            self.pc.create_index(
                name=index_name,
                dimension=1536,
                metric="cosine",
                spec=ServerlessSpec(cloud="aws", region="us-east-1")
            )
        
        self.index = self.pc.Index(index_name)
    
    def upsert(self, id: str, vector: list, metadata: dict):
        self.index.upsert(vectors=[{
            "id": id,
            "values": vector,
            "metadata": metadata
        }])
    
    def delete(self, filter: dict):
        self.index.delete(filter=filter)
    
    def search(self, vector: list, top_k: int = 10, filter: dict = None):
        return self.index.query(
            vector=vector,
            top_k=top_k,
            filter=filter,
            include_metadata=True
        )
```

### Option 2: Qdrant

```python
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct, Filter, FieldCondition, MatchValue

class QdrantVectorDB:
    def __init__(self, url: str = "localhost", port: int = 6333, collection_name: str = "code-embeddings"):
        self.client = QdrantClient(url, port=port)
        self.collection_name = collection_name
        
        # Create collection if not exists
        collections = self.client.get_collections().collections
        if collection_name not in [c.name for c in collections]:
            self.client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(size=1536, distance=Distance.COSINE)
            )
    
    def upsert(self, id: str, vector: list, metadata: dict):
        self.client.upsert(
            collection_name=self.collection_name,
            points=[PointStruct(
                id=hash(id) % (2**63),  # Qdrant needs int IDs
                vector=vector,
                payload={**metadata, "chunk_id": id}
            )]
        )
    
    def delete(self, filter: dict):
        field = list(filter.keys())[0]
        value = filter[field]["$eq"]
        self.client.delete(
            collection_name=self.collection_name,
            points_selector=Filter(
                must=[FieldCondition(key=field, match=MatchValue(value=value))]
            )
        )
    
    def search(self, vector: list, top_k: int = 10, filter: dict = None):
        return self.client.search(
            collection_name=self.collection_name,
            query_vector=vector,
            limit=top_k
        )
```

### Option 3: PostgreSQL with pgvector

```python
import psycopg2
from pgvector.psycopg2 import register_vector

class PgVectorDB:
    def __init__(self, connection_string: str):
        self.conn = psycopg2.connect(connection_string)
        register_vector(self.conn)
        self._init_schema()
    
    def _init_schema(self):
        with self.conn.cursor() as cur:
            cur.execute("CREATE EXTENSION IF NOT EXISTS vector")
            cur.execute("""
                CREATE TABLE IF NOT EXISTS code_embeddings (
                    id TEXT PRIMARY KEY,
                    embedding vector(1536),
                    file_path TEXT,
                    file_hash TEXT,
                    chunk_index INTEGER,
                    chunk_type TEXT,
                    start_line INTEGER,
                    end_line INTEGER,
                    name TEXT,
                    content TEXT,
                    indexed_at TIMESTAMP DEFAULT NOW()
                )
            """)
            cur.execute("""
                CREATE INDEX IF NOT EXISTS code_embeddings_file_path_idx 
                ON code_embeddings(file_path)
            """)
            cur.execute("""
                CREATE INDEX IF NOT EXISTS code_embeddings_vector_idx 
                ON code_embeddings USING ivfflat (embedding vector_cosine_ops)
            """)
        self.conn.commit()
    
    def upsert(self, id: str, vector: list, metadata: dict):
        with self.conn.cursor() as cur:
            cur.execute("""
                INSERT INTO code_embeddings (id, embedding, file_path, file_hash, 
                    chunk_index, chunk_type, start_line, end_line, name, content)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET
                    embedding = EXCLUDED.embedding,
                    file_hash = EXCLUDED.file_hash,
                    content = EXCLUDED.content,
                    indexed_at = NOW()
            """, (
                id, vector, metadata.get('file_path'), metadata.get('file_hash'),
                metadata.get('chunk_index'), metadata.get('chunk_type'),
                metadata.get('start_line'), metadata.get('end_line'),
                metadata.get('name'), metadata.get('content')
            ))
        self.conn.commit()
    
    def delete(self, filter: dict):
        field = list(filter.keys())[0]
        value = filter[field]["$eq"]
        with self.conn.cursor() as cur:
            cur.execute(f"DELETE FROM code_embeddings WHERE {field} = %s", (value,))
        self.conn.commit()
    
    def search(self, vector: list, top_k: int = 10, filter: dict = None):
        with self.conn.cursor() as cur:
            cur.execute("""
                SELECT id, file_path, chunk_type, start_line, end_line, name, content,
                       1 - (embedding <=> %s) as similarity
                FROM code_embeddings
                ORDER BY embedding <=> %s
                LIMIT %s
            """, (vector, vector, top_k))
            return cur.fetchall()
```

## Rerank Model Integration

Reranking improves search quality by using a cross-encoder model to re-score initial retrieval results. This is especially useful when you need high precision.

### Why Rerank?

1. **Two-stage retrieval**: Vector search is fast but approximate. Reranking is slower but more accurate.
2. **Better relevance**: Cross-encoders see query and document together, enabling deeper semantic matching.
3. **Cost-effective**: Retrieve top-100 with vectors, rerank to top-10 with cross-encoder.

### Rerank Client Implementation

```python
import requests
from typing import List, Dict, Optional

class RerankClient:
    """Client for reranking search results using Jina Reranker or Cohere."""
    
    def __init__(self, provider: str = "jina", api_key: str = None):
        """
        Initialize rerank client.
        
        Args:
            provider: "jina" or "cohere"
            api_key: API key for the rerank service
        """
        self.provider = provider
        self.api_key = api_key
        
        if provider == "jina":
            self.endpoint = "https://api.jina.ai/v1/rerank"
            self.model = "jina-reranker-v2-base-multilingual"
        elif provider == "cohere":
            self.endpoint = "https://api.cohere.ai/v1/rerank"
            self.model = "rerank-english-v3.0"
        else:
            raise ValueError(f"Unsupported provider: {provider}")
    
    def rerank(self, query: str, documents: List[str], top_k: int = 10) -> List[Dict]:
        """
        Rerank documents based on relevance to query.
        
        Args:
            query: The search query
            documents: List of document texts to rerank
            top_k: Number of top results to return
        
        Returns:
            List of reranked results with scores
        """
        if self.provider == "jina":
            return self._rerank_jina(query, documents, top_k)
        elif self.provider == "cohere":
            return self._rerank_cohere(query, documents, top_k)
    
    def _rerank_jina(self, query: str, documents: List[str], top_k: int) -> List[Dict]:
        """Rerank using Jina Reranker API."""
        response = requests.post(
            self.endpoint,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            },
            json={
                "model": self.model,
                "query": query,
                "documents": documents,
                "top_n": top_k
            }
        )
        response.raise_for_status()
        
        results = response.json()["results"]
        return [
            {
                "index": r["index"],
                "score": r["relevance_score"],
                "document": documents[r["index"]]
            }
            for r in results
        ]
    
    def _rerank_cohere(self, query: str, documents: List[str], top_k: int) -> List[Dict]:
        """Rerank using Cohere Rerank API."""
        response = requests.post(
            self.endpoint,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            },
            json={
                "model": self.model,
                "query": query,
                "documents": documents,
                "top_n": top_k
            }
        )
        response.raise_for_status()
        
        results = response.json()["results"]
        return [
            {
                "index": r["index"],
                "score": r["relevance_score"],
                "document": documents[r["index"]]
            }
            for r in results
        ]


class LocalRerankClient:
    """Local reranker using sentence-transformers cross-encoder."""
    
    def __init__(self, model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"):
        from sentence_transformers import CrossEncoder
        self.model = CrossEncoder(model_name)
    
    def rerank(self, query: str, documents: List[str], top_k: int = 10) -> List[Dict]:
        """Rerank documents locally."""
        pairs = [[query, doc] for doc in documents]
        scores = self.model.predict(pairs)
        
        # Sort by score descending
        scored_docs = list(zip(range(len(documents)), scores, documents))
        scored_docs.sort(key=lambda x: x[1], reverse=True)
        
        return [
            {"index": idx, "score": float(score), "document": doc}
            for idx, score, doc in scored_docs[:top_k]
        ]
```

## vgrep - Grep-like Semantic Search Tool

A command-line tool that works like `grep` or `ripgrep`, but searches semantically using the vector database.

### CLI Implementation

```python
#!/usr/bin/env python3
"""
vgrep - Vector-based grep for semantic code search.

Usage:
    vgrep "parse json config"                    # Search with natural language
    vgrep -c "def load_config" --similar         # Find similar code
    vgrep "authentication" -f "*.py"             # Filter by file pattern
    vgrep "error handling" -n 20                 # Return top 20 results
    vgrep "database connection" --rerank         # Use reranker for better results
    vgrep "api endpoint" -A 5 -B 5               # Show context lines
"""

import argparse
import sys
import os
import re
from pathlib import Path
from typing import Optional, List
from dataclasses import dataclass

# ANSI color codes
class Colors:
    PURPLE = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'
    END = '\033[0m'

@dataclass
class SearchResult:
    file_path: str
    start_line: int
    end_line: int
    content: str
    score: float
    chunk_type: str
    name: Optional[str] = None

class VGrep:
    """Semantic grep tool using vector search."""
    
    TASK_PREFIXES = {
        "nl2code": "Find the most relevant code snippet given the following query:\n",
        "code2code": "Find an equivalent code snippet given the following code snippet:\n",
    }
    
    def __init__(self, embedding_client, vector_db, rerank_client=None):
        self.embedding_client = embedding_client
        self.vector_db = vector_db
        self.rerank_client = rerank_client
    
    def search(
        self,
        query: str,
        is_code: bool = False,
        top_k: int = 10,
        file_pattern: Optional[str] = None,
        use_rerank: bool = False,
        rerank_top_k: Optional[int] = None
    ) -> List[SearchResult]:
        """
        Perform semantic search.
        
        Args:
            query: Search query (natural language or code)
            is_code: If True, treat query as code for code-to-code search
            top_k: Number of results to return
            file_pattern: Glob pattern to filter files (e.g., "*.py", "src/**/*.ts")
            use_rerank: Whether to apply reranking
            rerank_top_k: Final number of results after reranking
        """
        # Determine task type
        task = "code2code" if is_code else "nl2code"
        prefix = self.TASK_PREFIXES[task]
        prefixed_query = f"{prefix}{query}"
        
        # Get query embedding
        query_embedding = self.embedding_client.get_embedding(prefixed_query)
        
        # Build filter
        filter_dict = None
        if file_pattern:
            # Convert glob to regex for filtering
            filter_dict = {"file_path": {"$regex": self._glob_to_regex(file_pattern)}}
        
        # Retrieve more results if reranking
        retrieve_k = top_k * 5 if use_rerank else top_k
        
        # Search vector database
        raw_results = self.vector_db.search(
            vector=query_embedding,
            top_k=retrieve_k,
            filter=filter_dict
        )
        
        # Convert to SearchResult objects
        results = self._parse_results(raw_results)
        
        # Apply reranking if enabled
        if use_rerank and self.rerank_client and results:
            results = self._rerank_results(query, results, rerank_top_k or top_k)
        
        return results[:top_k]
    
    def _glob_to_regex(self, pattern: str) -> str:
        """Convert glob pattern to regex."""
        pattern = pattern.replace(".", r"\.")
        pattern = pattern.replace("**/", ".*")
        pattern = pattern.replace("*", "[^/]*")
        pattern = pattern.replace("?", ".")
        return pattern
    
    def _parse_results(self, raw_results) -> List[SearchResult]:
        """Parse raw vector DB results into SearchResult objects."""
        results = []
        for r in raw_results:
            # Handle different vector DB response formats
            if hasattr(r, 'metadata'):
                meta = r.metadata
                score = r.score if hasattr(r, 'score') else 0.0
            elif isinstance(r, dict):
                meta = r.get('metadata', r)
                score = r.get('score', 0.0)
            elif isinstance(r, tuple):
                # pgvector format
                meta = {
                    'file_path': r[1],
                    'chunk_type': r[2],
                    'start_line': r[3],
                    'end_line': r[4],
                    'name': r[5],
                    'content': r[6]
                }
                score = r[7] if len(r) > 7 else 0.0
            else:
                continue
            
            results.append(SearchResult(
                file_path=meta.get('file_path', 'unknown'),
                start_line=meta.get('start_line', 1),
                end_line=meta.get('end_line', 1),
                content=meta.get('content', ''),
                score=score,
                chunk_type=meta.get('chunk_type', 'block'),
                name=meta.get('name')
            ))
        
        return results
    
    def _rerank_results(self, query: str, results: List[SearchResult], top_k: int) -> List[SearchResult]:
        """Rerank results using cross-encoder."""
        documents = [r.content for r in results]
        reranked = self.rerank_client.rerank(query, documents, top_k)
        
        # Reorder results based on rerank scores
        reranked_results = []
        for item in reranked:
            idx = item['index']
            result = results[idx]
            result.score = item['score']  # Update score with rerank score
            reranked_results.append(result)
        
        return reranked_results
    
    def format_output(
        self,
        results: List[SearchResult],
        show_score: bool = True,
        context_before: int = 0,
        context_after: int = 0,
        color: bool = True,
        workspace_path: Optional[str] = None
    ) -> str:
        """Format results in grep-like output."""
        if not results:
            return "No matches found."
        
        output_lines = []
        
        for result in results:
            # File header
            file_display = result.file_path
            if color:
                file_header = f"{Colors.PURPLE}{Colors.BOLD}{file_display}{Colors.END}"
            else:
                file_header = file_display
            
            # Score display
            score_str = ""
            if show_score:
                score_pct = result.score * 100 if result.score <= 1 else result.score
                if color:
                    score_str = f" {Colors.CYAN}[{score_pct:.1f}%]{Colors.END}"
                else:
                    score_str = f" [{score_pct:.1f}%]"
            
            # Name display (function/class name)
            name_str = ""
            if result.name:
                if color:
                    name_str = f" {Colors.YELLOW}({result.chunk_type}: {result.name}){Colors.END}"
                else:
                    name_str = f" ({result.chunk_type}: {result.name})"
            
            output_lines.append(f"{file_header}:{result.start_line}-{result.end_line}{score_str}{name_str}")
            
            # Content with line numbers
            content_lines = result.content.split('\n')
            
            # Load full file for context if needed
            if (context_before > 0 or context_after > 0) and workspace_path:
                full_path = Path(workspace_path) / result.file_path
                if full_path.exists():
                    try:
                        with open(full_path, 'r') as f:
                            all_lines = f.readlines()
                        
                        start = max(0, result.start_line - 1 - context_before)
                        end = min(len(all_lines), result.end_line + context_after)
                        content_lines = [l.rstrip() for l in all_lines[start:end]]
                        result.start_line = start + 1
                    except:
                        pass
            
            for i, line in enumerate(content_lines):
                line_num = result.start_line + i
                if color:
                    output_lines.append(f"  {Colors.GREEN}{line_num:4d}{Colors.END} │ {line}")
                else:
                    output_lines.append(f"  {line_num:4d} │ {line}")
            
            output_lines.append("")  # Blank line between results
        
        return '\n'.join(output_lines)


def main():
    parser = argparse.ArgumentParser(
        description="vgrep - Semantic code search using vector embeddings",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  vgrep "parse json file"                    Search for code that parses JSON
  vgrep -c "def authenticate" --similar      Find code similar to given snippet
  vgrep "database" -f "**/*.py"              Search only Python files
  vgrep "error handling" -n 20               Return top 20 results
  vgrep "api call" --rerank                  Use reranker for better precision
  vgrep "config" -A 3 -B 3                   Show 3 lines of context
  vgrep "logging" --no-color                 Disable colored output
        """
    )
    
    parser.add_argument("query", help="Search query (natural language or code)")
    parser.add_argument("-c", "--code", action="store_true",
                        help="Treat query as code (code-to-code search)")
    parser.add_argument("--similar", action="store_true",
                        help="Alias for --code")
    parser.add_argument("-n", "--num", type=int, default=10,
                        help="Number of results to return (default: 10)")
    parser.add_argument("-f", "--file", dest="file_pattern",
                        help="Filter by file pattern (glob syntax, e.g., '*.py', 'src/**/*.ts')")
    parser.add_argument("--rerank", action="store_true",
                        help="Use reranker for improved relevance")
    parser.add_argument("--rerank-top", type=int,
                        help="Number of results after reranking (default: same as -n)")
    parser.add_argument("-A", "--after-context", type=int, default=0,
                        help="Show NUM lines after match")
    parser.add_argument("-B", "--before-context", type=int, default=0,
                        help="Show NUM lines before match")
    parser.add_argument("-C", "--context", type=int,
                        help="Show NUM lines before and after match")
    parser.add_argument("--no-color", action="store_true",
                        help="Disable colored output")
    parser.add_argument("--no-score", action="store_true",
                        help="Hide relevance scores")
    parser.add_argument("--api-url", default=os.environ.get("VGREP_API_URL"),
                        help="Embedding API URL (or set VGREP_API_URL env var)")
    parser.add_argument("--db-url", default=os.environ.get("VGREP_DB_URL"),
                        help="Vector database URL (or set VGREP_DB_URL env var)")
    parser.add_argument("--workspace", default=os.getcwd(),
                        help="Workspace path for context display (default: current dir)")
    parser.add_argument("--rerank-provider", default="jina", choices=["jina", "cohere", "local"],
                        help="Rerank provider (default: jina)")
    parser.add_argument("--rerank-api-key", default=os.environ.get("RERANK_API_KEY"),
                        help="API key for rerank service (or set RERANK_API_KEY env var)")
    
    args = parser.parse_args()
    
    # Handle context shorthand
    if args.context:
        args.before_context = args.context
        args.after_context = args.context
    
    # Validate required config
    if not args.api_url:
        print("Error: --api-url required or set VGREP_API_URL environment variable", file=sys.stderr)
        sys.exit(1)
    
    # Initialize clients
    embedding_client = EmbeddingClient(api_url=args.api_url)
    
    # Initialize vector DB (example with pgvector, adjust as needed)
    if args.db_url:
        vector_db = PgVectorDB(args.db_url)
    else:
        print("Error: --db-url required or set VGREP_DB_URL environment variable", file=sys.stderr)
        sys.exit(1)
    
    # Initialize reranker if requested
    rerank_client = None
    if args.rerank:
        if args.rerank_provider == "local":
            rerank_client = LocalRerankClient()
        else:
            if not args.rerank_api_key:
                print(f"Error: --rerank-api-key required for {args.rerank_provider} reranker", file=sys.stderr)
                sys.exit(1)
            rerank_client = RerankClient(provider=args.rerank_provider, api_key=args.rerank_api_key)
    
    # Create vgrep instance
    vgrep = VGrep(embedding_client, vector_db, rerank_client)
    
    # Perform search
    results = vgrep.search(
        query=args.query,
        is_code=args.code or args.similar,
        top_k=args.num,
        file_pattern=args.file_pattern,
        use_rerank=args.rerank,
        rerank_top_k=args.rerank_top
    )
    
    # Format and print output
    output = vgrep.format_output(
        results,
        show_score=not args.no_score,
        context_before=args.before_context,
        context_after=args.after_context,
        color=not args.no_color and sys.stdout.isatty(),
        workspace_path=args.workspace
    )
    
    print(output)
    
    # Exit with appropriate code
    sys.exit(0 if results else 1)


if __name__ == "__main__":
    main()
```

### Installation & Setup

```bash
# Install as a CLI tool
pip install -e .

# Or create an alias
alias vgrep='python /path/to/vgrep.py'

# Set environment variables
export VGREP_API_URL="https://YOUR_API_ID.execute-api.us-east-1.amazonaws.com/prod"
export VGREP_DB_URL="postgresql://user:pass@localhost/codedb"
export RERANK_API_KEY="your-jina-or-cohere-api-key"  # Optional, for reranking
```

### Usage Examples

```bash
# Basic natural language search
vgrep "function to validate email address"

# Find similar code (code-to-code search)
vgrep -c "def connect_database(host, port):" --similar

# Search only in Python files
vgrep "error handling" -f "**/*.py"

# Search in specific directory
vgrep "authentication" -f "src/auth/**/*"

# Get more results
vgrep "logging" -n 25

# Use reranking for better precision
vgrep "parse configuration file" --rerank

# Show context around matches (like grep -C)
vgrep "database connection" -C 5

# Show only lines after match
vgrep "import statement" -A 10

# Combine options
vgrep "api endpoint handler" -f "**/*.ts" -n 15 --rerank -C 3

# Disable colors for piping
vgrep "test function" --no-color | head -50

# Hide scores
vgrep "utility function" --no-score
```

### Output Format

```
src/utils/config.py:45-62 [87.3%] (function: load_config)
    45 │ def load_config(path: str) -> dict:
    46 │     """Load configuration from JSON file."""
    47 │     with open(path, 'r') as f:
        48 │         return json.load(f)

src/core/settings.py:12-28 [82.1%] (function: parse_settings)
    12 │ def parse_settings(config_path: str) -> Settings:
    13 │     """Parse settings from config file."""
    14 │     raw = load_config(config_path)
    15 │     return Settings(**raw)
```

## Search Client

```python
class CodeSearchClient:
    """Search interface for code retrieval."""
    
    TASK_PREFIXES = {
        "nl2code": "Find the most relevant code snippet given the following query:\n",
        "code2code": "Find an equivalent code snippet given the following code snippet:\n",
        "code2nl": "Find the most relevant comment given the following code snippet:\n",
        "qa": "Find the most relevant answer given the following question:\n"
    }
    
    def __init__(self, embedding_client: EmbeddingClient, vector_db):
        self.embedding_client = embedding_client
        self.vector_db = vector_db
    
    def search(self, query: str, task: str = "nl2code", top_k: int = 10, 
               file_filter: str = None) -> list:
        """
        Search for relevant code.
        
        Args:
            query: Search query (natural language or code)
            task: One of "nl2code", "code2code", "code2nl", "qa"
            top_k: Number of results to return
            file_filter: Optional file path pattern to filter results
        
        Returns:
            List of matching code chunks with metadata
        """
        # Add task-specific prefix
        prefix = self.TASK_PREFIXES.get(task, self.TASK_PREFIXES["nl2code"])
        prefixed_query = f"{prefix}{query}"
        
        # Get query embedding
        query_embedding = self.embedding_client.get_embedding(prefixed_query)
        
        # Search vector database
        filter_dict = None
        if file_filter:
            filter_dict = {"file_path": {"$contains": file_filter}}
        
        results = self.vector_db.search(
            vector=query_embedding,
            top_k=top_k,
            filter=filter_dict
        )
        
        return results
    
    def find_similar_code(self, code: str, top_k: int = 5) -> list:
        """Find code similar to the given snippet."""
        return self.search(code, task="code2code", top_k=top_k)
    
    def search_by_description(self, description: str, top_k: int = 10) -> list:
        """Search code by natural language description."""
        return self.search(description, task="nl2code", top_k=top_k)
```

## Complete Usage Example

```python
import time
from pathlib import Path

def main():
    # Configuration
    API_URL = "https://YOUR_API_ID.execute-api.us-east-1.amazonaws.com/prod"
    WORKSPACE_PATH = "/path/to/your/code/project"
    
    # Initialize components
    embedding_client = EmbeddingClient(api_url=API_URL)
    
    # Choose your vector database
    # Option 1: Pinecone
    # vector_db = PineconeVectorDB(api_key="your-pinecone-key")
    
    # Option 2: Qdrant (local)
    # vector_db = QdrantVectorDB()
    
    # Option 3: PostgreSQL
    vector_db = PgVectorDB("postgresql://user:pass@localhost/codedb")
    
    # Initialize indexer
    indexer = CodeIndexer(
        workspace_path=WORKSPACE_PATH,
        embedding_client=embedding_client,
        vector_db=vector_db
    )
    
    # Initial indexing
    indexer.initial_index()
    
    # Start file watcher
    observer = indexer.start_watching()
    
    # Initialize search client
    search_client = CodeSearchClient(embedding_client, vector_db)
    
    # Example searches
    print("\n--- Search Examples ---\n")
    
    # Natural language to code
    results = search_client.search_by_description("function to parse JSON file")
    print("Results for 'function to parse JSON file':")
    for r in results[:3]:
        print(f"  - {r}")
    
    # Find similar code
    code_snippet = """
    def read_config(path):
        with open(path) as f:
            return json.load(f)
    """
    similar = search_client.find_similar_code(code_snippet)
    print(f"\nSimilar code to config reader:")
    for r in similar[:3]:
        print(f"  - {r}")
    
    # Keep running
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()

if __name__ == "__main__":
    main()
```

## Performance Considerations

1. **Batch Processing**: For initial indexing of large codebases, batch embedding requests to reduce API calls.

2. **Debouncing**: File watchers can trigger multiple events for a single save. Implement debouncing:
   ```python
   from threading import Timer
   
   class DebouncedHandler(FileSystemEventHandler):
       def __init__(self, delay=1.0):
           self.delay = delay
           self.timers = {}
       
       def on_modified(self, event):
           if event.src_path in self.timers:
               self.timers[event.src_path].cancel()
           
           timer = Timer(self.delay, self._process, [event])
           self.timers[event.src_path] = timer
           timer.start()
   ```

3. **Incremental Updates**: Use file hashes to skip unchanged files during reindexing.

4. **Embedding Caching**: Cache embeddings locally to avoid re-computing for unchanged content.

## Cost Optimization

1. **Truncate Embeddings**: Jina supports Matryoshka dimensions (128, 256, 512, 1024, 1536). Use smaller dimensions for cost savings with minimal quality loss.

2. **Filter Before Embedding**: Skip binary files, generated code, and vendored dependencies.

3. **Batch API Calls**: Reduce per-request overhead by batching multiple chunks.

4. **Use Spot Instances**: For the SageMaker endpoint, consider spot instances for non-production workloads.

## Security Notes

1. The API Gateway uses IAM authentication - ensure proper IAM policies for users/services.

2. Store vector database credentials securely (AWS Secrets Manager, environment variables).

3. Be cautious about indexing sensitive code - embeddings can potentially leak information.

4. Implement access controls on the vector database to restrict who can query the index.
