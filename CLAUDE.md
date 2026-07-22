# CLAUDE.md — Campus Trading Agent

> **项目类型**：Python Agent Service + Vue 3 前端 + Java Backend 对接
> **最后更新**：2026-07-22
> **当前阶段**：阶段三完成（意图路由 + 发布 Workflow），阶段四/五/六待开发

---

## 1. 项目概述

**Campus Trading Agent** 是 SCMU_taotao（校园淘淘）的 AI Agent 扩展，核心理念：**Intent-Driven Interaction（意图驱动交互）**。

用户通过自然语言与 Agent 对话即可完成商品发布、搜索、平台咨询，无需学习传统菜单式操作。

### 关键设计决策

| 决策 | 说明 |
|------|------|
| Agent 独立 Python 服务 | 非嵌入 Java，LangGraph 原生 Python 生态 |
| Agent 前端独立部署 | Vue 3 + Vite，直连 Agent Service SSE，不经 Java 中转 |
| Agent 通过 HTTP 调 Java Internal API | 不直连数据库，所有业务操作走 `/internal/*`，`X-Internal-Secret` 鉴权 |
| SSE 流式对话 | 不复用 STOMP WebSocket，SSE 天然适配 LLM 流式输出 |
| Token 透传校验 | Agent 调 `/internal/auth/verify` 验证用户 Token，获取 userId |

### 架构三层

```
Vue 3 前端 (5173) ──SSE/HTTP──> FastAPI Agent (8100) ──HTTP──> Java Backend (8080)
```

---

## 2. 目录结构

```
campus-trading-agent/
├── agent/                          # Python Agent Service
│   ├── pyproject.toml              # 依赖声明：fastapi, langgraph, langchain-openai, httpx, sse-starlette
│   ├── requirements.txt
│   ├── .env                        # 实际配置文件（gitignore）
│   ├── src/
│   │   ├── main.py                 # FastAPI 入口：/chat (SSE), /confirm, /health
│   │   ├── config.py               # pydantic-settings 配置：LLM, Vision, Java Backend, Server
│   │   ├── graph/                  # LangGraph 工作流
│   │   │   ├── __init__.py         # 主图：route_intent → 4条子图 + MemorySaver checkpoint
│   │   │   ├── state.py            # AgentState TypedDict（含 intent/publish_*/search_*/assist_* 字段）
│   │   │   ├── router.py           # Intent Router：LLM 四分类 (publish/search/assist/chat)
│   │   │   ├── llm.py              # get_llm() 工厂函数：ChatOpenAI，支持 streaming 切换
│   │   │   ├── utils.py            # _get_user_messages() 提取用户消息
│   │   │   ├── publish_workflow.py # 发布 Workflow：分析→补全→草稿→interrupt→发布
│   │   │   ├── search_workflow.py  # 搜索 Workflow：提取条件→搜索→去重→LLM重排序
│   │   │   └── assist_workflow.py  # 助手 Workflow：分类(rule/data/mixed)→Tool/LLM 回复
│   │   └── tools/                  # Agent Tools（@tool 装饰器，封装 Java Internal API 调用）
│   │       ├── __init__.py
│   │       ├── client.py           # httpx 客户端 + MOCK_MODE + internal_get/internal_post
│   │       ├── vision.py           # analyze_image：多模态 LLM 提取商品特征
│   │       ├── goods.py            # search_similar_goods / get_categories / publish_goods
│   │       └── user.py             # get_my_goods / get_my_favorites / get_my_trades / get_user_info
│   └── tests/
│       ├── test_import.py
│       └── test_interrupt.py
├── agent-frontend/                 # Vue 3 独立前端
│   ├── package.json                # vue, vite, @vitejs/plugin-vue
│   ├── vite.config.js              # 端口 5173，proxy /agent → 127.0.0.1:8100
│   ├── index.html
│   └── src/
│       ├── main.js
│       ├── App.vue                 # 占位页面
│       ├── api/                    # (空) SSE 连接 + HTTP 请求
│       ├── components/             # (空) Vue 组件
│       └── utils/                  # (空) 工具函数
├── docs/
│   ├── PRD-V1.md                   # 产品需求文档（完整架构/Workflow/Tool/前端设计）
│   └── IMPLEMENTATION_PLAN.md      # 实现计划书（6 阶段任务清单）
├── .agents/
│   └── AGENTS.md                   # Java Backend 架构文档（18 张表、API 路由、Internal API）
└── README.md
```

---

## 3. 技术栈

| 层 | 技术 | 关键依赖 |
|----|------|----------|
| Agent Service | Python 3.11+, FastAPI | langgraph≥0.2.0, langchain≥0.3.0, langchain-openai≥0.2.0, httpx≥0.27.0, sse-starlette≥2.0 |
| Agent 前端 | Vue 3, Vite 6 | @vitejs/plugin-vue |
| LLM | OpenAI 兼容协议 | 默认 DeepSeek (deepseek-v4-flash)，Vision 默认 MiMo (mimo-v2.5)，均可切换 |
| 后端对接 | HTTP → Java Spring Boot | `127.0.0.1:8080/api/v1/campus-taotao/internal/*`，`X-Internal-Secret` 鉴权 |

---

## 4. 编码规范

### 4.1 Python（Agent Service）

- **LangGraph**：使用 `StateGraph(AgentState)` 构建子图，`main_graph.compile(checkpointer=memory)` 编译
- **工具定义**：使用 `@tool` 装饰器（`langchain_core.tools`），`async` 函数，`ainvoke` 调用
- **配置**：`pydantic-settings` 的 `Settings` 类，`.env` 文件加载
- **LLM**：`get_llm(streaming=True/False)` 工厂函数，按需创建 `ChatOpenAI` 实例
- **State 更新**：节点返回 dict，`messages` 字段用 `Annotated[list[BaseMessage], add_messages]` 自动追加
- **子图编译**：每个 workflow 用 `build_xxx_workflow()` 返回 `StateGraph`，在主图 `__init__.py` 中 `.compile()` 挂载
- **Mock 模式**：`client.py` 中 `MOCK_MODE = True` 时返回模拟数据，无需 Java Backend 运行
- **HTTP 调用**：统一走 `internal_get(path, params)` / `internal_post(path, body)`，自动校验 `code == 200`

### 4.2 前端（Vue 3）

- **组件风格**：Vue 3 Composition API（`<script setup>`）
- **SSE 连接**：通过 Vite proxy（`/agent` → `127.0.0.1:8100`）
- **Token 传递**：`Authorization` header

### 4.3 通用原则

- 注释使用中文，标识符使用英文
- 遵循现有代码风格，不引入新的范式
- 修改文件时保持最小化变更
- 不硬编码敏感信息，所有连接/密钥走配置
- 不主动创建测试文件，不自动 git commit/push

---

## 5. 核心开发流程

### 5.1 启动 Agent Service

```bash
cd agent
pip install -r requirements.txt
cp .env.example .env  # 编辑 LLM API Key 等配置
uvicorn src.main:app --host 0.0.0.0 --port 8100
```

### 5.2 启动 Agent 前端

```bash
cd agent-frontend
npm install
npm run dev                 # 端口 5173，/agent 代理到 8100
```

### 5.3 当前 Mock 模式

`tools/client.py` 中 `MOCK_MODE = True`，Agent Service 可独立运行和测试，无需 Java Backend。联调时设为 `False` 并确保 Java Backend 已启动。

### 5.4 新增 Tool

1. 在 `tools/` 下创建文件，用 `@tool` 装饰异步函数
2. 函数参数即 Tool 参数（LangChain 自动生成 schema）
3. 内部调用 `internal_get` / `internal_post` 对接 Java
4. 在 Workflow 节点中通过 `await tool.ainvoke({...})` 调用

### 5.5 新增 Workflow

1. 新建 `graph/xxx_workflow.py`，定义 `build_xxx_workflow() -> StateGraph`
2. 在 `graph/state.py` 按需添加状态字段（用 `NotRequired`）
3. 在 `graph/__init__.py` 中注册子图和路由
4. 在 `graph/router.py` 的 `ROUTER_PROMPT` 和 `select_workflow` 中添加分发逻辑

---

## 6. 当前实现状态

| 模块 | 状态 | 关键文件 |
|------|------|----------|
| FastAPI 框架 | ✅ 完成 | `main.py`：`/chat` (SSE), `/confirm`, `/health` |
| LangGraph 主图 | ✅ 完成 | `graph/__init__.py`：4 条子图 + MemorySaver |
| Intent Router | ✅ 完成 | `graph/router.py`：LLM 四分类 |
| 发布 Workflow | ✅ 完成 | `graph/publish_workflow.py`：5 步 + interrupt |
| 搜索 Workflow | ✅ 骨架 | `graph/search_workflow.py`：4 步（搜索/去重/重排） |
| 助手 Workflow | ✅ 骨架 | `graph/assist_workflow.py`：分类→Tool/LLM 回复 |
| Tools 层 | ✅ 完成 | 7 个 Tool + Mock 模式 |
| Java Internal API | ✅ 完成（Java 侧） | 10 个 `/internal/*` 接口（详见 `.agents/AGENTS.md` §10） |
| Agent 前端 | ❌ 仅占位 | `App.vue` 占位，阶段五开发 |
| 联调验证 | ❌ 待做 | 阶段六 |

---

## 7. 重要约定与约束

### 7.1 禁止行为

- **禁止修改 Java 后端**（不在当前 workspace，位于 `E:\code\Maven\SCMU_taotao`）
- **禁止修改 `agent/.env`**（含真实 API Key）
- **禁止删除文件**
- **禁止硬编码敏感信息**（API Key、Internal Secret 等）
- **禁止自动 git commit / push / 创建分支**
- **禁止 `print()` 调试**——使用日志或返回消息中的调试字段

### 7.2 跨项目依赖

Java Backend 位于 `E:\code\Maven\SCMU_taotao`，不在当前 workspace。修改 Java 代码需在 Java 项目中操作。

Agent 侧开发时：
- **优先用 Mock 模式**（`client.py` 中 `MOCK_MODE = True`）
- 联调时确保 Java Backend 已启动并配置 `internal_secret`

### 7.3 Java Backend 参考

Java Backend 架构文档见 `.agents/AGENTS.md`：
- 18 张数据表（完整 ER 关系）
- 60+ 公开 REST API
- 10 个 Internal API（`§10.2` 路由表）
- Internal 发布商品请求体格式（`§10.3`）
- Token 认证流程（`§10.6`）
- Result 统一响应格式 `{code, msg, data, total}`（`§10.7`）

---

## 8. 下一阶段开发（阶段四/五/六）

详见 `docs/IMPLEMENTATION_PLAN.md`：
- **阶段四**（P0/P1）：搜索 Workflow 完善 + 助手 Workflow 完善
- **阶段五**（P0）：Agent 前端完整开发（TokenBar, ChatPanel, SSE, ConfirmCard, ImageUploader）
- **阶段六**（P0）：Agent ↔ Java 联调 + 端到端验证

---

## 9. CodeGraph 符号速查

CodeGraph 索引已就绪（`.codegraph/codegraph.db`），覆盖 **22 个文件、181 个符号、330 条边**。

通过 `codegraph_explore` 可一笔获取符号源码 + 调用链 + 影响范围，替代 grep + Read。

### 9.1 核心符号调用链

```
main.py: chat(SSE) / confirm
  └── compiled_graph (graph/__init__.py:53)
        └── main_graph.add_conditional_edges("route_intent", select_workflow, ...)
              ├── publish_workflow (子图，.compile() 后挂载)
              │     ├── analyze_images_node → analyze_image (vision.py)
              │     ├── search_reference_node → get_categories, search_similar_goods (goods.py)
              │     ├── generate_draft_node → get_llm()
              │     ├── confirm_node → interrupt() ← 人机协作暂停点
              │     └── execute_publish_node → publish_goods (goods.py) → internal_post (client.py)
              ├── search_workflow (子图)
              │     ├── extract_criteria_node → get_llm()
              │     ├── multi_search_node → search_similar_goods (goods.py) → internal_get
              │     ├── merge_dedup_node (纯 Python 去重)
              │     └── rerank_node → get_llm() (LLM 重排序)
              ├── assist_workflow (子图)
              │     ├── classify_assist_node → get_llm() (rule/data/mixed 分类)
              │     └── execute_assist_node → get_my_goods/favorites/trades/info (user.py) → internal_get
              └── reply_node → get_llm() (兜底闲聊)
```

### 9.2 `get_llm()` 影响范围

`graph/llm.py:5` 被 **13 处**引用，修改其签名/行为将波及所有 Workflow：

| 调用者 | 文件 | 用途 |
|--------|------|------|
| `reply_node` | `graph/__init__.py` | 兜底闲聊 |
| `route_intent` | `graph/router.py` | 意图分类 |
| `generate_draft_node` | `graph/publish_workflow.py` | 生成发布草稿 |
| `extract_criteria_node` | `graph/search_workflow.py` | 提取搜索条件 |
| `rerank_node` | `graph/search_workflow.py` | LLM 重排序 |
| `classify_assist_node` | `graph/assist_workflow.py` | 助手意图分类 |
| `execute_assist_node` | `graph/assist_workflow.py` | 数据格式化回复 |

### 9.3 常用 CodeGraph 查询

```bash
# 查某个符号的源码 + 调用者 + 被调用者
codegraph_explore "publish_workflow confirm_node" --projectPath .

# 查修改某个符号的影响范围
codegraph_explore "get_llm internal_get" --projectPath .

# 查状态字段使用
codegraph_explore "AgentState publish_draft search_criteria" --projectPath .
```
