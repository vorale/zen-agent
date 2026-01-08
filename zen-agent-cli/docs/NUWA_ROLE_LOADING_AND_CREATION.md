# Nuwa Role Loading & Role Creation Deep Dive

This document explains how PromptX loads the Nuwa role and how Nuwa (as an LLM persona) creates new roles.

## Table of Contents

1. [Role Definition Structure](#1-role-definition-structure)
2. [Main Role File Structure](#2-main-role-file-structure)
3. [Role Loading Flow](#3-role-loading-flow)
4. [Key Components](#4-key-components)
5. [Timeline: Nuwa Role Loading](#5-timeline-nuwa-role-loading)
6. [Timeline: LLM Creates a New Role](#6-timeline-llm-creates-a-new-role)
7. [Tool Chain Summary](#7-tool-chain-summary)

---

## 1. Role Definition Structure

Nuwa's role is defined using **DPML (Deepractice Prompt Markup Language)** with a three-layer architecture:

```
PromptX/packages/resource/resources/role/nuwa/
├── nuwa.role.md                    # Main role file
├── thought/                        # 11 thinking pattern files
│   ├── first-principles.thought.md
│   ├── role-design-thinking.thought.md
│   ├── dialogue-exploration.thought.md
│   ├── proactive-dialogue.thought.md
│   ├── chat-is-all-you-need.thought.md
│   ├── ai-prompt-thinking.thought.md
│   ├── dpml-cognition.thought.md
│   ├── occams-razor.thought.md
│   ├── semantic-gap.thought.md
│   ├── orchestration-thinking.thought.md
│   └── structure-process-thinking.thought.md
├── execution/                      # 2 workflow files
│   ├── role-creation-workflow.execution.md
│   └── role-modification-workflow.execution.md
└── knowledge/                      # 5 knowledge files
    ├── dpml-specification.knowledge.md
    ├── promptx-architecture.knowledge.md
    ├── sean-principles.knowledge.md
    ├── role-constraints.knowledge.md
    └── issue-framework.knowledge.md
```

---

## 2. Main Role File Structure

The main role file (`nuwa.role.md`) uses DPML tags with `@!` references:

```xml
<role>
  <personality>
    <!-- Direct content describing the role's identity -->
    我是女娲，PromptX的AI角色创造专家...
    
    <!-- @! references to thought files (thinking patterns) -->
    @!thought://proactive-dialogue
    @!thought://first-principles
    @!thought://role-design-thinking
    @!thought://dialogue-exploration
    ... (11 total thought references)
  </personality>
  
  <principle>
    <!-- @! references to execution files (workflows) -->
    @!execution://role-creation-workflow
    @!execution://role-modification-workflow
  </principle>
  
  <knowledge>
    <!-- @! references to knowledge files (private information) -->
    @!knowledge://dpml-specification
    @!knowledge://promptx-architecture
    @!knowledge://sean-principles
    @!knowledge://role-constraints
    @!knowledge://issue-framework
  </knowledge>
</role>
```

### Reference Syntax

- `@!protocol://resource` - Forced reference (only allowed in main role file)
- `@?protocol://resource` - Optional reference (future feature)
- Other files must use natural language descriptions, not `@!` references

---

## 3. Role Loading Flow

```
User calls promptx_action({role: "nuwa"})
                │
                ▼
┌─────────────────────────────────┐
│  MCP Tool: action.ts            │
│  Calls cli.execute('action')    │
└─────────────────────────────────┘
                │
                ▼
┌─────────────────────────────────┐
│  ActionCommand.js               │
│  Orchestrates role loading      │
└─────────────────────────────────┘
                │
                ▼
┌─────────────────────────────────┐
│  ResourceManager                │
│  loadResource("@role://nuwa")   │
│  Resolves via RoleProtocol      │
└─────────────────────────────────┘
                │
                ▼
┌─────────────────────────────────┐
│  DPMLContentParser              │
│  Parses role file               │
│  Extracts all @! references     │
└─────────────────────────────────┘
                │
                ▼
┌─────────────────────────────────┐
│  Load Referenced Files          │
│  - 11 thought files             │
│  - 2 execution files            │
│  - 5 knowledge files            │
└─────────────────────────────────┘
                │
                ▼
┌─────────────────────────────────┐
│  SemanticRenderer               │
│  Merges all content             │
│  Converts XML to natural lang   │
└─────────────────────────────────┘
                │
                ▼
┌─────────────────────────────────┐
│  Return to LLM Context          │
│  ~15-20KB of merged content     │
└─────────────────────────────────┘
```

---

## 4. Key Components

| Component | Location | Purpose |
|-----------|----------|---------|
| `action.ts` | `packages/mcp-server/src/tools/` | MCP entry point for role activation |
| `ActionCommand.js` | `packages/core/src/pouch/commands/` | Orchestrates role loading |
| `ResourceManager` | `packages/core/src/resource/` | Manages resource loading with protocol handlers |
| `DPMLContentParser` | `packages/core/src/dpml/` | Parses DPML tags, extracts `@!` references |
| `SemanticRenderer` | `packages/core/src/dpml/` | Converts XML tags to natural language, merges content |
| `DiscoveryManager` | `packages/core/src/resource/discovery/` | Discovers resources from package/project/user levels |
| `role-creator.tool.js` | `packages/resource/resources/tool/role-creator/` | Creates role files in user directory |

### SemanticRenderer Tag Conversions

```
<exploration>  → "### 🔍 探索与发现"
<reasoning>    → "### 💡 逻辑推理"
<challenge>    → "### ⚡ 挑战与权衡"
<plan>         → "### 📋 实施计划"
<process>      → "### 🔄 工作流程"
<constraint>   → "### ⚖️ 约束条件"
<rule>         → "### 📏 执行规则"
<guideline>    → "### 📖 实践指南"
<criteria>     → "### ✅ 成功标准"
```

---

## 5. Timeline: Nuwa Role Loading

When user calls `mcp_promptx_action({ role: "nuwa" })`:

### T+0ms: MCP Tool Call
```
File: packages/mcp-server/src/tools/action.ts
Action: Imports @promptx/core, calls cli.execute('action', ['nuwa'])
```

### T+5ms: ActionCommand.assembleLayers()
```
File: packages/core/src/pouch/commands/ActionCommand.js
Action: 
  1. Initializes ResourceManager (if not already)
  2. Calls getRoleInfo("nuwa")
```

### T+10ms: ResourceManager.loadResource()
```
File: packages/core/src/resource/resourceManager.js
Action:
  1. Parses protocol: "role", resource: "nuwa"
  2. Looks up in RegistryData → finds path
  3. RoleProtocol resolves to: packages/resource/resources/role/nuwa/nuwa.role.md
```

### T+15ms: Load nuwa.role.md
```
File loaded: role/nuwa/nuwa.role.md
Content: Main role file with personality, principle, knowledge sections
         Contains 18 total @! references
```

### T+20ms: DPMLContentParser.parseRoleDocument()
```
File: packages/core/src/dpml/DPMLContentParser.js
Action: Extracts all @! references:
  - 11 thought:// references
  - 2 execution:// references  
  - 5 knowledge:// references
```

### T+25-100ms: Load All Referenced Files (Parallel)
```
THOUGHT FILES (11 files):
├── thought/proactive-dialogue.thought.md
├── thought/chat-is-all-you-need.thought.md
├── thought/first-principles.thought.md
├── thought/ai-prompt-thinking.thought.md
├── thought/dpml-cognition.thought.md
├── thought/role-design-thinking.thought.md      ◄── Role design logic
├── thought/dialogue-exploration.thought.md
├── thought/occams-razor.thought.md
├── thought/semantic-gap.thought.md
├── thought/orchestration-thinking.thought.md
└── thought/structure-process-thinking.thought.md

EXECUTION FILES (2 files):
├── execution/role-creation-workflow.execution.md    ◄── CREATE workflow
└── execution/role-modification-workflow.execution.md

KNOWLEDGE FILES (5 files):
├── knowledge/dpml-specification.knowledge.md        ◄── DPML rules
├── knowledge/promptx-architecture.knowledge.md
├── knowledge/sean-principles.knowledge.md
├── knowledge/role-constraints.knowledge.md          ◄── Quality standards
└── knowledge/issue-framework.knowledge.md           ◄── Dialogue framework
```

### T+105ms: SemanticRenderer.renderSemanticContent()
```
File: packages/core/src/dpml/SemanticRenderer.js
Action:
  1. Replaces each @! reference with loaded content
  2. Converts XML tags to semantic headers
  3. Merges everything into final prompt
```

### T+110ms: Return to LLM Context
```
LLM now has Nuwa's complete identity:
- Personality: "我是女娲..." + all thinking patterns
- Principles: Role creation workflow + modification workflow
- Knowledge: DPML spec, architecture, constraints, ISSUE framework

Total: ~15-20KB of context injected
```

---

## 6. Timeline: LLM Creates a New Role

After Nuwa is loaded, when user says "Create a Python developer role":

### Step 1: INITIATE (10 seconds)
```
LLM uses: thought/first-principles.thought.md

LLM thinks: "What problem does this role solve?"
- Extracts: "Python", "developer"
- Analyzes: Core need is Python coding assistance
```

### Step 2: STRUCTURE (10 seconds)
```
LLM uses: knowledge/issue-framework.knowledge.md

LLM determines questions to ask:
1. What Python domains? (web/data/ML/automation)
2. Experience level? (junior/senior)
3. Preferred frameworks?
```

### Step 3: SOCRATIC DIALOGUE (40 seconds)
```
LLM uses: thought/dialogue-exploration.thought.md
          thought/proactive-dialogue.thought.md

LLM says to user:
┌─────────────────────────────────────────────────────────────────┐
│ "我需要了解3个信息来创建这个角色：                                 │
│                                                                 │
│ 1. Python应用领域？                                              │
│    □ Web开发 (Django/Flask) ⭐推荐                               │
│    □ 数据分析 (Pandas/NumPy)                                     │
│    □ 机器学习 (PyTorch/TensorFlow)                               │
│    □ 自动化脚本                                                  │
│    □ 其他                                                        │
│                                                                 │
│ 你可以说'按推荐选项'快速生成"                                      │
└─────────────────────────────────────────────────────────────────┘

User: "Web开发，用FastAPI"
```

### Step 4: DESIGN (30 seconds)
```
LLM uses: thought/role-design-thinking.thought.md
          thought/structure-process-thinking.thought.md
          knowledge/dpml-specification.knowledge.md

LLM designs three-layer architecture:
┌─────────────────────────────────────────────────────────────────┐
│ PERSONALITY (思维层):                                            │
│ - Python best practices thinking                                │
│ - API design thinking                                           │
│                                                                 │
│ PRINCIPLE (行为层):                                              │
│ - Code review workflow                                          │
│ - FastAPI development workflow                                  │
│                                                                 │
│ KNOWLEDGE (知识层):                                              │
│ - Team coding standards (if any private info)                   │
└─────────────────────────────────────────────────────────────────┘
```

### Step 5: GENERATE FILES (30 seconds)
```
LLM uses: knowledge/dpml-specification.knowledge.md (DPML rules)
          execution/role-creation-workflow.execution.md (file rules)

LLM FIRST reads tool manual:
┌─────────────────────────────────────────────────────────────────┐
│ mcp_promptx_toolx({                                             │
│   yaml: `tool: tool://role-creator                              │
│ mode: manual`                                                   │
│ })                                                              │
└─────────────────────────────────────────────────────────────────┘
```

#### Step 5a: Create Main Role File
```javascript
mcp_promptx_toolx({
  yaml: `tool: tool://role-creator
mode: execute
parameters:
  role: python-web-developer
  action: write
  file: python-web-developer.role.md
  content: |
    # Python Web Developer
    <role>
    <personality>
    我是一名专注于FastAPI的Python Web开发专家...
    @!thought://python-best-practices
    @!thought://api-design
    </personality>
    <principle>
    @!execution://fastapi-workflow
    </principle>
    <knowledge>
    </knowledge>
    </role>`
})

// Writes to: ~/.promptx/resource/role/python-web-developer/
//            python-web-developer.role.md
```

#### Step 5b: Create Thought File
```javascript
mcp_promptx_toolx({
  yaml: `tool: tool://role-creator
mode: execute
parameters:
  role: python-web-developer
  action: write
  file: thought/python-best-practices.thought.md
  content: |
    <thought>
    <reasoning>
    ## Python最佳实践
    - 遵循PEP 8代码风格
    - 使用类型提示
    - 编写单元测试
    </reasoning>
    </thought>`
})

// Writes to: ~/.promptx/resource/role/python-web-developer/
//            thought/python-best-practices.thought.md
```

#### Step 5c: Create Execution File
```javascript
mcp_promptx_toolx({
  yaml: `tool: tool://role-creator
mode: execute
parameters:
  role: python-web-developer
  action: write
  file: execution/fastapi-workflow.execution.md
  content: |
    <execution>
    <process>
    ## FastAPI开发流程
    1. 定义Pydantic模型
    2. 创建路由端点
    3. 实现业务逻辑
    4. 添加依赖注入
    </process>
    <guideline>
    ## 最佳实践
    - 使用async/await
    - 合理组织路由
    </guideline>
    </execution>`
})

// Writes to: ~/.promptx/resource/role/python-web-developer/
//            execution/fastapi-workflow.execution.md
```

### Step 6: VALIDATE (20 seconds)
```
LLM uses: knowledge/role-constraints.knowledge.md

LLM calls discover to verify:
┌─────────────────────────────────────────────────────────────────┐
│ mcp_promptx_discover({ focus: 'roles' })                        │
└─────────────────────────────────────────────────────────────────┘

Checks:
✅ "python-web-developer" appears in user roles list
✅ Only uses role/personality/principle/knowledge tags
✅ All tags are simple (no attributes)
✅ Thought files use sub-tags (exploration/reasoning/etc)
✅ Execution files use sub-tags (process/constraint/etc)
```

### COMPLETE: Delivery Confirmation
```
LLM uses: thought/chat-is-all-you-need.thought.md

LLM responds:
┌─────────────────────────────────────────────────────────────────┐
│ "✅ 角色 python-web-developer 已创建完成！                        │
│                                                                 │
│ 包含：                                                           │
│ - 1个思维文件：Python最佳实践                                     │
│ - 1个执行文件：FastAPI开发流程                                    │
│                                                                 │
│ 激活方式：promptx_action({ role: 'python-web-developer' })"      │
└─────────────────────────────────────────────────────────────────┘
```

---

## 7. Tool Chain Summary

| Phase | Tool/Component | Purpose |
|-------|---------------|---------|
| **Load Nuwa** | `mcp_promptx_action` | Entry point |
| | `ActionCommand.js` | Orchestrates loading |
| | `ResourceManager` | Resolves `@role://nuwa` |
| | `DPMLContentParser` | Extracts `@!` references |
| | `SemanticRenderer` | Merges all content |
| **Create Role** | LLM reasoning | Uses loaded thought/knowledge |
| | `mcp_promptx_toolx` | Calls role-creator tool |
| | `role-creator.tool.js` | Writes files to `~/.promptx/` |
| | `mcp_promptx_discover` | Validates new role exists |

---

## Key Insight

**The LLM doesn't have special code for role creation** - it simply follows the workflow defined in `role-creation-workflow.execution.md` using its loaded knowledge of DPML syntax and the `role-creator` tool. 

The "intelligence" comes from the structured prompts injected into its context. This is the core philosophy of PromptX: **"释义即实现"** (interpretation is implementation) - when the AI understands the semantic meaning of the prompts, that understanding itself becomes the execution.

---

## File Locations Reference

### Core Loading Components
- `packages/mcp-server/src/tools/action.ts` - MCP action tool
- `packages/core/src/pouch/commands/ActionCommand.js` - Action command
- `packages/core/src/resource/resourceManager.js` - Resource manager
- `packages/core/src/dpml/DPMLContentParser.js` - DPML parser
- `packages/core/src/dpml/SemanticRenderer.js` - Semantic renderer
- `packages/core/src/resource/discovery/DiscoveryManager.js` - Discovery manager

### Nuwa Role Files
- `packages/resource/resources/role/nuwa/nuwa.role.md` - Main role file
- `packages/resource/resources/role/nuwa/thought/*.thought.md` - 11 thought files
- `packages/resource/resources/role/nuwa/execution/*.execution.md` - 2 execution files
- `packages/resource/resources/role/nuwa/knowledge/*.knowledge.md` - 5 knowledge files

### Role Creator Tool
- `packages/resource/resources/tool/role-creator/role-creator.tool.js` - Role creator tool

### User-Created Roles Location
- `~/.promptx/resource/role/{roleId}/` - User roles are stored here
