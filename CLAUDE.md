# CLAUDE.md — Campus Trading Agent

> **项目类型**：Python Agent Service + Vue 3 前端 + Java Backend 对接
> **最后更新**：2026-07-23
> **当前阶段**：全功能完成，多轮渐进式交互已实现

---

## 1. 项目概述

**Campus Trading Agent** 是 SCMU_taotao（校园淘淘）的 AI Agent 扩展，核心理念：Intent-Driven Interaction（意图驱动交互）。

### 关键设计决策

| 决策 | 说明 |
|------|------|
| Agent 独立 Python 服务 | 非嵌入 Java，LangGraph 原生 Python 生态 |
| Agent 前端独立部署 | Vue 3 + Vite，直连 Agent Service SSE |
| Agent 通过 HTTP 调 Java Internal API | 不直连数据库，走 `/internal/*`，`X-Internal-Secret` 鉴权 |
| SSE 流式对话 | 不复用 STOMP WebSocket，SSE 天然适配 LLM 流式输出 |
| 任务级会话 | 页面打开=新会话，Workflow 完成后清理专用状态 |

---

## 2. 目录结构

```
campus-trading-agent/
├── agent/                          # Python Agent Service
│   ├── src/
│   │   ├── main.py                 # FastAPI：/chat(SSE), /confirm, 中断检测+resume
│   │   ├── config.py               # pydantic-settings + setup_logging()
│   │   ├── graph/
│   │   │   ├── __init__.py         # 主图：route_intent→4子图+MemorySaver
│   │   │   ├── state.py            # AgentState TypedDict（17字段）
│   │   │   ├── router.py           # Intent Router：LLM四分类
│   │   │   ├── llm.py              # get_llm() 工厂函数
│   │   │   ├── utils.py            # 3个消息提取工具函数
│   │   │   ├── publish_workflow.py # 发布：6节点+多轮修改循环+状态清理
│   │   │   ├── search_workflow.py  # 搜索：4节点+渐进细化+keyword切换检测
│   │   │   └── assist_workflow.py  # 助手：分类→Tool/LLM回复
│   │   └── tools/
│   │       ├── client.py           # httpx + MOCK_MODE + mock数据
│   │       ├── vision.py           # 多模态LLM图片分析
│   │       ├── goods.py            # 搜索/分类/发布
│   │       └── user.py             # 用户商品/收藏/交易/信息
│   └── tests/
├── agent-frontend/                 # Vue 3 前端
│   ├── vite.config.js              # proxy: /agent→8100, /api→8080
│   └── src/
│       ├── App.vue                 # TokenBar/ChatPanel路由
│       ├── api/agent.js            # login/chatStream/confirmStream
│       ├── components/
│       │   ├── TokenBar.vue        # 登录页
│       │   ├── ChatPanel.vue       # 主对话面板
│       │   ├── MessageBubble.vue   # Markdown/ConfirmCard/思考动画
│       │   ├── ConfirmCard.vue     # 发布草稿确认卡片
│       │   └── ImageUploader.vue   # 图片上传：选择/粘贴/拖拽+压缩
│       └── utils/sse.js            # SSE流解析器
├── docs/
├── .agents/AGENTS.md               # Java Backend架构文档
└── README.md
```

---

## 3. 技术栈

| 层 | 技术 | 关键依赖 |
|----|------|----------|
| Agent Service | Python 3.11+, FastAPI | langgraph, langchain, langchain-openai, httpx, sse-starlette |
| Agent 前端 | Vue 3, Vite 6 | @vitejs/plugin-vue, marked |
| LLM | OpenAI 兼容协议 | 默认 DeepSeek (deepseek-v4-flash)，Vision MiMo (mimo-v2.5) |
| 后端对接 | HTTP → Java Spring Boot | `127.0.0.1:8080/api/v1/campus-taotao/internal/*` |

---

## 4. 编码规范

### 4.1 Python（Agent Service）

- **LangGraph**：`StateGraph(AgentState)` 构建子图，`main_graph.compile(checkpointer=memory)` 编译
- **工具定义**：`@tool` 装饰器，`async` 函数，`ainvoke` 调用
- **LLM**：`get_llm(streaming=True/False)` 工厂函数
- **State 更新**：节点返回 dict，`messages` 用 `add_messages` 自动追加
- **日志**：统一 `logging.getLogger(__name__)`，`config.py:setup_logging()` 全局配置
- **字段名标准**：与 Java Internal API 返回字段严格一致（`id`/`name`/`list`/`remark`），不做映射
- **HTTP 调用**：统一 `internal_get` / `internal_post`，自动校验 `code == 200`

### 4.2 前端（Vue 3）

- **组件风格**：Vue 3 Composition API（`<script setup>`）
- **字段名**：ConfirmCard 字段与后端 `publish_draft` 一致

### 4.3 通用原则

- 注释使用中文，标识符使用英文
- 不硬编码敏感信息
- 禁止 `print()` 调试 → 使用 logger
- 禁止在 Tool 层做字段名映射 → 与 Java 严格一致

---

## 5. 当前实现状态

| 模块 | 状态 | 关键特性 |
|------|:---:|------|
| FastAPI 框架 | ✅ | `/chat`(SSE+中断检测), `/confirm`, SSE事件生成器复用 |
| Intent Router | ✅ | LLM 四分类：publish/search/assist/chat |
| 发布 Workflow | ✅ | 6节点+多轮修改循环+状态清理 |
| 搜索 Workflow | ✅ | 4节点+渐进细化+keyword切换二次LLM+分类名→ID映射 |
| 助手 Workflow | ✅ | rule/data/mixed分类+Tool/LLM回复 |
| Tools 层 | ✅ | 7个Tool，字段名与Java对齐，Mock数据一致 |
| Agent 前端 | ✅ | 5组件+SSE流式+Markdown+图片压缩上传+拖拽/粘贴 |
| 统一日志 | ✅ | `setup_logging()` 全项目覆盖，抑制第三方噪音 |

---

## 6. 核心架构

### 6.1 主图调用链

```
main.py: /chat (SSE)
  ├─ 中断检测 → _resume_chat → modify action
  └─ compiled_graph
        └─ route_intent → select_workflow
              ├─ publish_workflow (含修改循环)
              │     analyze_images → search_reference → generate_draft
              │       ↑ (有图片)     ↑ (无图片)      │
              │       └──────────────┼── modify ─────┘
              │     confirm → execute / cancel → END
              ├─ search_workflow (渐进细化)
              │     extract_criteria → multi_search → merge_dedup → rerank
              ├─ assist_workflow
              │     classify_assist → execute_assist
              └─ reply_node (兜底，限制最近10条历史)
```

### 6.2 字段名标准（Java ↔ Python）

| Java Internal API | data结构 | 单条关键字段 |
|-------------------|----------|-------------|
| `/internal/goods/search` | `{total, pages, list}` | `id`, `name`, `remark`, `price`, `imgUrl` |
| `/internal/user/goods` | `{total, pages, list}` | `id`, `name`, `remark`, `price`, `goodsStatus` |
| `/internal/user/favorites` | `{total, pages, list}` | `id`, `name`, `remark`, `price`, `imgUrl` |
| `/internal/user/trades` | `{total, list}` | `tradeId`, `goodsId`, `tradePrice`, `tradeTime` |
| `/internal/user/info` | 单对象 | `userId`, `userName`, `creditScore`, `creditStar` |
| `POST /internal/goods` | `{goodsId, imgUrls}` | — |
| `/internal/categories` | 扁平列表 | `categoryId`, `categoryName`, `sort` |

### 6.3 AgentState 字段一览

| 字段 | 类型 | 用途 |
|------|------|------|
| `session_id` | `str` | 会话标识 |
| `user_id` | `str` | 用户标识 |
| `messages` | `Annotated[list, add_messages]` | 对话历史（自动追加） |
| `final_response` | `str` | 最终响应 |
| `intent` | `NotRequired[str]` | 意图分类结果 |
| `publish_images` | `NotRequired[list[str]]` | 待分析的商品图片 |
| `publish_analysis` | `NotRequired[dict]` | 图片分析+参考数据 |
| `publish_draft` | `NotRequired[dict]` | 当前发布草稿 |
| `publish_confirmed` | `NotRequired[bool]` | 是否已确认 |
| `publish_action` | `NotRequired[str]` | modify / confirm / cancel |
| `publish_user_feedback` | `NotRequired[str]` | 用户修改反馈文本 |
| `search_criteria` | `NotRequired[dict]` | 累积搜索条件 |
| `search_results` | `NotRequired[list[dict]]` | 搜索原始结果 |
| `search_reranked` | `NotRequired[list[dict]]` | LLM重排后结果 |
| `assist_topic` | `NotRequired[str]` | 助手意图分类 |

### 6.4 发布 Workflow 图结构

```
START → analyze_images → search_reference → generate_draft → confirm
          ↑                  ↑                                  │
          │                  └─────────── modify ───────────────┘
          │              (有新图片时走 analyze_images 路径)
          └────────────────────────────────────────────────────┘

route_after_confirm 三路:
  modify  → analyze_images(有图片)/search_reference(无图片) → generate_draft → confirm
  confirm → execute_publish → END（清理 publish_* 状态）
  cancel  → cancel_publish → END（清理 publish_* 状态）
```

### 6.5 搜索 Workflow 渐进细化

```
extract_criteria:
  1. 读取已有 search_criteria
  2. LLM 第一轮提取（传入已有条件）
  3. keyword 变化 → 第二轮 LLM 提取（清空已有条件，防止历史污染）
  4. 合并：同keyword→覆盖合并；keyword变→清空重建

multi_search:
  - 分类名称→ID 映射（调 get_categories）
  - 调 search_similar_goods

merge_dedup: 按 id 去重，同名取最低价；无结果时返回提示消息
rerank: LLM 重排序 + 推荐理由 + Markdown 格式化
```

---

## 7. 重要约定

### 7.1 禁止行为
- 禁止修改 Java 后端（位于 `E:\code\Maven\SCMU_taotao`）
- 禁止修改 `agent/.env`（含真实 API Key）
- 禁止删除文件、硬编码敏感信息
- 禁止自动 git commit / push / 创建分支
- 禁止 `print()` 调试
- 禁止在 Tool 层做字段名映射

### 7.2 跨项目依赖
Java Backend 位于 `E:\code\Maven\SCMU_taotao`。Agent 侧 `MOCK_MODE = False` 默认联调。

### 7.3 Java Backend 参考
- 10 个 Internal API：`AgentInternalController.java`
- Result 格式：`{code: Integer, msg: String, data: Object, total: Long}`
- 分页 data 结构：`{total: Long, pages: Long, list: [...]}`
- 路由前缀：`/api/v1/campus-taotao/internal`
- 鉴权：`X-Internal-Secret` 请求头
- 详见 `.agents/AGENTS.md`

---

## 8. 常用命令

```bash
# Agent Service
cd agent && uvicorn src.main:app --host 0.0.0.0 --port 8100

# Agent 前端
cd agent-frontend && npm run dev   # 端口 5173
```
