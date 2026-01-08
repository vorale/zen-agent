#!/bin/bash
# Local development environment setup script
# Usage: ./scripts/dev-setup.sh

set -e

echo "🚀 Setting up Zen Agent local development environment..."

# Check Docker
if ! command -v docker &> /dev/null; then
    echo "❌ Docker not found. Please install Docker first."
    exit 1
fi

# Start Docker services
echo "📦 Starting Docker services (Redis + LocalStack)..."
docker compose -f docker-compose.dev.yml up -d

# Wait for services to be healthy
echo "⏳ Waiting for services to be ready..."
sleep 5

# Check Redis
echo "🔍 Checking Redis..."
if docker exec zen-agent-redis redis-cli ping | grep -q PONG; then
    echo "✅ Redis is ready"
else
    echo "❌ Redis not responding"
    exit 1
fi

# Check LocalStack
echo "🔍 Checking LocalStack S3..."
if curl -s http://localhost:4566/_localstack/health | grep -q '"s3": "available"'; then
    echo "✅ LocalStack S3 is ready"
else
    echo "⚠️  LocalStack S3 may not be ready yet, waiting..."
    sleep 10
fi

# Create .env.dev if not exists
if [ ! -f .env.dev ]; then
    echo "📝 Creating .env.dev from template..."
    cp .env.dev.example .env.dev
fi

# Install cloud dependencies
echo "📦 Installing cloud dependencies..."
uv pip install -e ".[cloud]"

echo ""
echo "✅ Development environment ready!"
echo ""
echo "📋 Quick commands:"
echo "  - Run unit tests:        pytest tests/test_session/ -v -m 'not integration'"
echo "  - Run integration tests: pytest tests/test_session/test_integration_live.py -v"
echo "  - Stop services:         docker compose -f docker-compose.dev.yml down"
echo "  - View Redis:            docker exec -it zen-agent-redis redis-cli"
echo "  - View S3 buckets:       aws --endpoint-url=http://localhost:4566 s3 ls"
echo ""
echo "🔧 Environment variables (already set in .env.dev):"
echo "  REDIS_URL=redis://localhost:6379"
echo "  AWS_ENDPOINT_URL=http://localhost:4566"
echo "  S3_BUCKET=zen-agent-sessions"
