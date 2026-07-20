# Campus Trading Agent

> 以 AI Agent 为统一交互入口的校园二手交易平台

## 项目简介

Campus Trading Agent 是 SCMU_taotao（校园淘淘）的 AI Agent 扩展项目。

用户通过自然语言与 Agent 对话即可完成商品发布、商品搜索、平台咨询等操作，无需学习传统菜单式操作流程。

**核心设计理念**：Intent-Driven Interaction（意图驱动交互）

## 项目结构

```
campus-trading-agent/
├── agent/                    # Python Agent Service（FastAPI + LangGraph）
│   ├── pyproject.toml
│   ├── requirements.txt
│   ├── .env.example
│   ├── src/
│   │   ├── main.py           # FastAPI 入口
│   │   ├── config.py         # 配置管理
│   │   ├── graph/            # LangGraph 工作流定义
│   │   └── tools/            # Agent 工具函数
│   └── tests/
├── agent-frontend/           # Agent 独立前端（Vue 3 + Vite）
│   ├── package.json
│   ├── vite.config.js
│   ├── index.html
│   └── src/
│       ├── main.js
│       ├── App.vue
│       ├── api/              # SSE 连接 + HTTP 请求
│       ├── components/       # Vue 组件
│       └── utils/            # 工具函数
├── .agents/
│   └── AGENTS.md             # Java Backend 架构文档（供 AI 助手参考）
├── docs/
│   └── PRD-V1.md             # 产品需求文档
└── README.md
```

## 技术栈

| 层 | 技术 |
|----|------|
| Agent Service | Python 3.11+, FastAPI, LangGraph, httpx |
| Agent 前端 | Vue 3, Vite, SSE |
| LLM | OpenAI / Qwen / DeepSeek（可切换） |
| 后端对接 | HTTP → Java Spring Boot（SCMU_taotao） |

## 快速开始

### Agent Service

```bash
cd agent
pip install -r requirements.txt
cp .env.example .env  # 编辑配置
uvicorn src.main:app --host 0.0.0.0 --port 8100
```

### Agent 前端

```bash
cd agent-frontend
npm install
npm run dev
```

## 相关文档

- [PRD-V1.md](docs/PRD-V1.md) — 产品需求文档
- [.agents/AGENTS.md](.agents/AGENTS.md) — Java Backend 架构文档
- SCMU_taotao 主项目：`E:\code\Maven\SCMU_taotao`
