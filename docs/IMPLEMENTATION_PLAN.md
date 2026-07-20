# Campus Trading Agent V1 — 实现计划书

> **版本**：V1.0
> **日期**：2026-07-18
> **对应需求**：[PRD-V1.md](./PRD-V1.md)

---

## 项目现状

项目骨架已搭建，核心功能未实现：

| 模块 | 当前状态 |
|------|----------|
| **Agent Service** | FastAPI 框架就绪（`main.py` + `config.py`），`/health` 端点可用，依赖已声明，但 `graph/` 和 `tools/` 目录为空 |
| **Agent 前端** | Vue 3 + Vite 骨架，仅有占位页面，Vite 代理已配置（`/agent` → `127.0.0.1:8100`） |
| **Java Backend** | 位于 `E:\code\Maven\SCMU_taotao`，18 张表、60+ 接口、业务逻辑完整，但**无 `/internal/*` 接口** |

---

## 总览

| 阶段 | 名称 | 优先级 | 预估工作量 |
|------|------|--------|------------|
| 一 | Agent Service 基础框架搭建 | P0 | 中 |
| 二 | Java Backend Internal API 开发 | P0 | 中 |
| 三 | 意图路由与发布 Workflow | P0 | 大 |
| 四 | 搜索与助手 Workflow | P0/P1 | 中 |
| 五 | Agent 前端完整开发 | P0 | 大 |
| 六 | 联调与交付验证 | P0 | 中 |

**依赖关系**：

```
阶段一（Agent 骨架）
    │
    ├──→ 阶段三（发布 Workflow）──┐
    │                              ├──→ 阶段六（联调验证）
    ├──→ 阶段四（搜索+助手）───────┘
    │
阶段二（Java Internal API）
    │
    └──→ 阶段五（Agent 前端）──────→ 阶段六（联调验证）
```

- 阶段一和阶段二可并行开发
- 阶段三和阶段四依赖阶段一完成，且需要阶段二的对应接口就绪
- 阶段五依赖阶段一和二（SSE 接口 + Token 校验）
- 阶段六在所有开发完成后进行

---

## 阶段一：Agent Service 基础框架搭建

**目标**：打通"前端 → Agent → LLM → 返回"的最小闭环。

### 任务清单

| 编号 | 任务 | 涉及文件 |
|------|------|----------|
| 1.1 | **LangGraph 骨架** — 创建 `AgentState`（`graph/state.py`），定义 StateGraph 空壳，挂载一个 echo 节点验证流程能跑通 | `graph/state.py`, `graph/__init__.py` |
| 1.2 | **SSE 对话接口** — 实现 `POST /chat`，接收 `{message, images?, session_id}`，返回 SSE 流（使用 `sse-starlette`） | `main.py` |
| 1.3 | **LLM 适配层** — 封装 `langchain-openai`，支持 OpenAI / Qwen / DeepSeek 三套 base_url + model 切换 | `graph/llm.py` |
| 1.4 | **Token 透传校验** — 解析前端 `Authorization` header，调 Java `/internal/auth/verify` 验证（若 Java 侧尚未就绪，先用 mock 返回 userId） | `main.py`, `tools/client.py` |
| 1.5 | **会话管理** — `thread_id = userId`，使用 LangGraph `MemorySaver`（内存 checkpoint） | `main.py` |

**交付物**：用户可发送消息，Agent 调用 LLM 流式回复。此时无意图路由、无 Tool 调用。

---

## 阶段二：Java Backend Internal API 开发

**目标**：在 Java 后端新增 `/internal/*` 接口，为 Agent 的 Tool 调用提供数据通道。

> **注意**：此阶段在 `E:\code\Maven\SCMU_taotao` 项目中开发，不在当前 workspace。

### 任务清单

| 编号 | 任务 | 涉及文件 |
|------|------|----------|
| 2.1 | **AgentInternalController** — 新建 Controller，`@RequestMapping("/internal")`，配置仅监听 `127.0.0.1`（或 `X-Internal-Secret` 校验） | `controller/agent/AgentInternalController.java` |
| 2.2 | **Token 校验接口** — `POST /internal/auth/verify`，复用 `TokenUtil` 校验，返回 `{userId, userRole}` | 同上 |
| 2.3 | **商品搜索接口** — `GET /internal/goods/search`，增强搜索：支持分类过滤、价格区间 | 同上 |
| 2.4 | **商品详情接口** — `GET /internal/goods/{id}`，返回完整商品信息（含图片 URL、发布者） | 同上 |
| 2.5 | **发布商品接口** — `POST /internal/goods`，复用已有 GoodsService 发布逻辑 | 同上 |
| 2.6 | **分类列表接口** — `GET /internal/categories`，返回全部分类 | 同上 |
| 2.7 | **推荐接口** — `GET /internal/recommend`，复用 `RecommendationService` | 同上 |
| 2.8 | **用户数据接口** — `GET /internal/user/goods`、`/internal/user/favorites`、`/internal/user/trades`、`/internal/user/info` | 同上 |
| 2.9 | **DTO 定义** — `TokenVerifyRequest`、`AgentInternalResponse` 等 | `dto/agent/` |

**交付物**：Java 侧 9 个 internal 接口全部可用，Agent 可通过 HTTP 调用操作业务数据。

---

## 阶段三：意图路由与发布 Workflow（P0 核心）

**目标**：实现 V1 最核心的智能商品发布能力。

### 任务清单

| 编号 | 任务 | 涉及文件 |
|------|------|----------|
| 3.1 | **Intent Router** — LLM 分类节点，输入用户消息，输出 `intent`: `publish | search | assist | chat` | `graph/router.py` |
| 3.2 | **图片分析 Tool** — 调用多模态 LLM（GPT-4o/Qwen-VL），从商品图片提取品类/品牌/型号/成色 | `tools/vision.py` |
| 3.3 | **商品 Tools** — `search_similar_goods`（价格参考）、`get_categories`、`publish_goods`，封装 httpx 调用 Java | `tools/goods.py` |
| 3.4 | **发布 Workflow** — 完整 5 步流水线：图片分析 → 信息补全 → 草稿生成 → interrupt 等待确认 → 执行发布 | `graph/publish_workflow.py` |
| 3.5 | **确认协议** — `POST /confirm` 接口，接收 `{session_id, confirmed: true, modified_fields?}`，恢复被 interrupt 的 Graph 执行 | `main.py` |
| 3.6 | **无图片降级路径** — 跳过图片分析，直接从文字描述提取信息 | `graph/publish_workflow.py` |

**交付物**：用户上传商品图片或文字描述，Agent 自动生成草稿、等待确认、完成发布。

---

## 阶段四：搜索与助手 Workflow（P0 + P1）

**目标**：完成搜索和助手两条 Workflow。

### 任务清单

| 编号 | 任务 | 涉及文件 |
|------|------|----------|
| 4.1 | **搜索 Workflow** — LLM 提取搜索条件 → 多策略搜索（关键词 + 推荐）→ 合并去重 → LLM 重排序 + 生成推荐理由 | `graph/search_workflow.py` |
| 4.2 | **用户 Tools** — `get_my_goods`、`get_my_favorites`、`get_my_trades`、`get_user_info` | `tools/user.py` |
| 4.3 | **助手 Workflow** — 规则咨询（System Prompt 内嵌规则摘要）+ 数据查询 Tool 路由 | `graph/assist_workflow.py` |
| 4.4 | **规则摘要** — 将平台核心规则（< 20 条）写入 System Prompt，覆盖实名认证、违规商品、退款规定等 | `graph/assist_workflow.py` |
| 4.5 | **闲聊兜底** — 非结构化对话直接走 LLM 回复 | `graph/router.py` |

**交付物**：四条 Workflow 完整可用，Intent Router 正确分发。

---

## 阶段五：Agent 前端完整开发

**目标**：构建独立的 Agent 聊天界面。

### 任务清单

| 编号 | 任务 | 涉及文件 |
|------|------|----------|
| 5.1 | **Token 登录栏** — 输入框 + 验证按钮，支持 `?token=xxx` URL 参数自动填充，验证后隐藏 | `components/TokenBar.vue` |
| 5.2 | **对话面板** — 消息列表（用户靠右、Agent 靠左），自动滚底，输入框 + 发送按钮 | `components/ChatPanel.vue` |
| 5.3 | **SSE 流式接收** — `fetch` + `ReadableStream` 解析 SSE 事件流，逐字追加渲染 | `api/agent.js`, `utils/sse.js` |
| 5.4 | **Markdown 渲染** — 集成 `marked`，支持商品卡片、推荐列表等结构化展示 | `components/MessageBubble.vue` |
| 5.5 | **消息气泡** — 普通文本、商品卡片、确认卡片三种展示模式 | `components/MessageBubble.vue` |
| 5.6 | **确认卡片** — 草稿字段可编辑，确认/取消按钮，回调 `/confirm` | `components/ConfirmCard.vue` |
| 5.7 | **图片上传** — 粘贴/拖拽/文件选择，压缩后 base64 传给 Agent | `components/ImageUploader.vue` |
| 5.8 | **快捷按钮** — "发布商品""找东西""帮助" 快捷入口 | `components/ChatPanel.vue` |
| 5.9 | **状态处理** — 思考中动画（三个跳动点）、错误提示 + 重试按钮、网络断连提示 | 各组件 |

**交付物**：独立前端页面，完整对话体验。

---

## 阶段六：联调与交付验证

**目标**：全链路打通，验证 V1 交付清单全部达标。

### 任务清单

| 编号 | 任务 |
|------|------|
| 6.1 | **Agent ↔ Java 全链路联调** — 逐 Tool 验证 HTTP 调用正确性，处理异常码和边界情况 |
| 6.2 | **端到端场景测试** — 发布商品（含图片/纯文字）、搜索商品、咨询规则、查个人数据 |
| 6.3 | **配置文件完善** — `.env` / `.env.example` 补齐所有配置项，LLM 切换验证 |
| 6.4 | **非功能验证** — 响应时间（3s/5s/15s）、SSE 首字节 < 1s、限流、错误降级 |
| 6.5 | **README 更新** — 补充开发环境启动指南、配置说明、项目结构说明 |

**交付物**：V1 全部 9 项交付物（D1-D9）验收通过。

---

## 风险提示

| 风险 | 影响阶段 | 应对 |
|------|----------|------|
| Java Backend 不在当前 workspace，跨项目改动需协调 | 阶段二 | 确保 `AGENTS.md` 中包含 internal API 相关文档，Agent 侧可独立 mock 测试 |
| 多模态 LLM 可用性不确定（需 API Key 和配额） | 阶段三 | vision.py 预留 mock 模式，返回模拟的分析结果 |
| LangGraph interrupt 机制与 SSE 协议配合需要调试 | 阶段一、三 | 阶段一即验证 interupt + SSE 的基础协议 |
| 前端 SSE `ReadableStream` 在部分浏览器兼容性 | 阶段五 | 优先使用 `fetch` + `ReadableStream`，降级到 `EventSource` |
