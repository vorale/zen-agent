# Session 系统测试指南

本文档描述如何测试 Zen Agent 的 Session 管理系统，包括 Redis + S3 混合存储和 claudecodeui 集成。

## 前置条件

- Docker 和 Docker Compose
- Python 3.12+
- Node.js 18+
- 已安装 zen-agent-cli 依赖 (`uv sync`)
- 已安装 claudecodeui 依赖 (`npm install`)

## 架构概览

```
┌─────────────────────────────────────────────────────────────┐
│                    测试环境架构                              │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐   │
│  │ zen-agent-cli│───▶│    Redis     │    │  LocalStack  │   │
│  │   (写入)     │    │  (热数据)    │    │   (S3模拟)   │   │
│  └──────────────┘    └──────────────┘    └──────────────┘   │
│         │                                       ▲            │
│         │                                       │            │
│         └───────────────────────────────────────┘            │
│                     写入 S3 JSONL                            │
│                                                              │
│  ┌──────────────┐                       ┌──────────────┐    │
│  │ claudecodeui │──────────────────────▶│  LocalStack  │    │
│  │   (读取)     │    GET /api/sessions  │   (S3模拟)   │    │
│  └──────────────┘                       └──────────────┘    │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

## 测试步骤

### Step 1: 启动 Docker 服务

```bash
cd zen-agent-cli

# 方式一：使用一键脚本
./scripts/dev-setup.sh

# 方式二：手动启动
docker-compose -f docker-compose.dev.yml up -d
```

验证服务状态：
```bash
# 检查容器运行状态
docker-compose -f docker-compose.dev.yml ps

# 预期输出：
# NAME                STATUS
# zen-redis           Up
# zen-localstack      Up
```

### Step 2: 配置环境变量

```bash
cd zen-agent-cli

# 复制环境变量模板
cp .env.dev.example .env.dev

# 加载环境变量
source .env.dev
```

环境变量说明：
```bash
# Redis 配置
REDIS_URL=redis://localhost:6379

# S3 配置 (LocalStack)
S3_BUCKET=zen-agent-dev
AWS_ENDPOINT_URL=http://localhost:4566
AWS_REGION=us-east-1
AWS_ACCESS_KEY_ID=test
AWS_SECRET_ACCESS_KEY=test
```

### Step 3: 运行单元测试

```bash
cd zen-agent-cli

# 运行所有 session 相关测试
python -m pytest tests/test_session/ -v

# 预期结果：48+ tests passed
```

### Step 4: 运行 Live Integration Tests

这些测试需要 Docker 服务运行：

```bash
cd zen-agent-cli

# 运行集成测试
python -m pytest tests/test_session/test_integration_live.py -v -m integration

# 测试内容：
# - Redis 连接和读写
# - LocalStack S3 连接和读写
# - 混合存储（Redis + S3）
```

### Step 5: 手动测试 Session 写入

创建测试脚本验证写入流程：

```python
# test_manual_session.py
import asyncio
from src.session import (
    ZenSessionRepository,
    ZenSessionManager,
    generate_subagent_id,
)

async def test_session_flow():
    # 1. 创建 Repository
    repo = ZenSessionRepository(
        redis_url="redis://localhost:6379",
        s3_bucket="zen-agent-dev",
        s3_endpoint_url="http://localhost:4566",
    )
    
    # 2. 创建 Session Manager
    session_id = "test-session-001"
    manager = ZenSessionManager(
        session_id=session_id,
        session_repository=repo,
        s3_bucket="zen-agent-dev",
    )
    
    # 3. 注册 Subagent
    subagent_id = generate_subagent_id("researcher")
    manager.register_subagent(
        subagent_id=subagent_id,
        subagent_name="researcher",
        parent_agent_id="main",
        created_by_task="Test research task",
    )
    
    # 4. 查看 Subagent 层级
    hierarchy = manager.get_subagent_hierarchy()
    print(f"Subagent hierarchy: {hierarchy}")
    
    # 5. 关闭（刷新 JSONL 缓冲）
    manager.close()
    
    print("✅ Session flow test completed!")

if __name__ == "__main__":
    asyncio.run(test_session_flow())
```

运行：
```bash
cd zen-agent-cli
python test_manual_session.py
```

### Step 6: 验证 S3 存储

```bash
# 使用 AWS CLI 查看 LocalStack S3 内容
aws --endpoint-url=http://localhost:4566 s3 ls s3://zen-agent-dev/ --recursive

# 预期看到：
# sessions/session_test-session-001/session.json
# jsonl/test-session-001/main.jsonl
# jsonl/test-session-001/subagent_researcher_xxx.jsonl
```

### Step 7: 测试 claudecodeui S3 API

#### 7.1 配置 claudecodeui

```bash
cd claudecodeui

# 编辑 .env 文件，添加：
S3_BUCKET=zen-agent-dev
AWS_ENDPOINT_URL=http://localhost:4566
AWS_REGION=us-east-1
```

#### 7.2 启动 claudecodeui

```bash
cd claudecodeui
npm run dev
```

#### 7.3 测试 API 端点

```bash
# 测试获取 session 历史
curl "http://localhost:3001/api/sessions/test-session-001/history?agentId=main" \
  -H "Authorization: Bearer YOUR_TOKEN"

# 测试列出 agents
curl "http://localhost:3001/api/sessions/test-session-001/agents" \
  -H "Authorization: Bearer YOUR_TOKEN"

# 测试 zen-agent 路由（自动 S3 优先）
curl "http://localhost:3001/api/zen-agent/sessions/test-session-001/messages?projectPath=/test" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

### Step 8: 端到端测试

完整的端到端测试流程：

```
1. zen-agent-cli 创建 session
   └─> ZenSessionManager 写入消息
       ├─> Redis (热数据，最近 50 条)
       ├─> S3 /sessions/ (Strands 格式)
       └─> S3 /jsonl/ (claudecodeui 格式)

2. claudecodeui 读取 session
   └─> GET /api/zen-agent/sessions/:id/messages
       └─> 优先从 S3 /jsonl/ 读取
       └─> Fallback 到本地文件

3. 验证数据一致性
   └─> 比较写入和读取的消息内容
```

## 常见问题

### Q: Docker 服务启动失败

```bash
# 检查端口占用
lsof -i :6379  # Redis
lsof -i :4566  # LocalStack

# 清理并重启
docker-compose -f docker-compose.dev.yml down -v
docker-compose -f docker-compose.dev.yml up -d
```

### Q: S3 Bucket 不存在

LocalStack 启动时会自动创建 bucket（通过 init-localstack.sh）。如果失败：

```bash
# 手动创建
aws --endpoint-url=http://localhost:4566 s3 mb s3://zen-agent-dev
```

### Q: Redis 连接失败

```bash
# 测试 Redis 连接
redis-cli -h localhost -p 6379 ping
# 预期输出: PONG
```

### Q: claudecodeui 无法读取 S3

1. 确认环境变量已设置
2. 确认 `@aws-sdk/client-s3` 已安装
3. 检查 LocalStack 日志：`docker logs zen-localstack`

## 清理测试环境

```bash
cd zen-agent-cli

# 停止并删除容器和数据
docker-compose -f docker-compose.dev.yml down -v

# 删除测试数据
rm -rf ~/.zen/projects/test-*
```

## 相关文档

- [ZEN_AGENT_SESSION_ARCHITECTURE.md](../../aicode-compare/ZEN_AGENT_SESSION_ARCHITECTURE.md) - Session 架构设计
- [ZEN_AGENT_POOL_ARCHITECTURE.md](../../aicode-compare/ZEN_AGENT_POOL_ARCHITECTURE.md) - 资源池架构
- [ZEN_AGENT_ECS_MIGRATION.md](../../aicode-compare/ZEN_AGENT_ECS_MIGRATION.md) - ECS 迁移计划
