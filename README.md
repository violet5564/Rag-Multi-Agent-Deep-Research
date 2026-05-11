# RAG Multi-Agent Deep Research

一个基于 LangGraph 的多智能体深度调研项目。

用户输入一个研究主题后，系统会自动完成：
- 任务规划
- 网页搜索与正文抓取
- 文档切块
- 向量检索
- 子任务总结
- 报告撰写
- 报告评审

## 当前流程

```text
START
  -> planner
  -> researcher
  -> chunker
  -> retriever
  -> summarizer
  -> writer
  -> reviewer
  -> END
```

## 核心能力

- Gemini LLM 负责 planner / summarizer / writer / reviewer
- Tavily 为主搜索引擎，DDG + web fetch 为 fallback
- `RecursiveCharacterTextSplitter` 负责语义切块
- Gemini Embedding + ChromaDB 负责向量检索
- reviewer 会对报告质量进行打分并给出建议
- 最终报告会保存为 `outputs/final_report.md`

## 当前完成度

项目已经打通端到端链路，当前可以：
- 从用户问题生成 3–5 个子任务
- 抓取网页搜索结果和正文内容
- 切块并构建本地向量库
- 按用户问题和子任务检索证据
- 为每个子任务生成总结
- 生成结构化 Markdown 报告
- 对报告做质量评审

## 运行示例

默认任务：
```powershell
.\.venv\Scripts\python.exe main.py
```

自定义任务：
```powershell
.\.venv\Scripts\python.exe main.py "Write a report about open-source AI agent frameworks in 2026."
```

## 环境变量

复制 `.env.example` 为 `.env`，并填写：
```env
GEMINI_API_KEY=
GEMINI_MODEL=gemini-3-flash-preview
GEMINI_EMBEDDING_MODEL=models/gemini-embedding-001

SEARCH_API=tavily
TAVILY_API_KEY=
TAVILY_SEARCH_DEPTH=advanced
SEARCH_BACKEND=duckduckgo,brave,yahoo,wikipedia
```

说明：
- `GEMINI_API_KEY` 同时用于 LLM 和 Embedding
- ChromaDB 数据保存在本地 `.chroma/`
- 最终报告保存在 `outputs/final_report.md`

## 输出说明

`main.py` 会打印：
- Plan Items
- Search Results
- Documents
- Document Chunks
- Retrieved Chunks
- Task Summaries
- Review Result
- Final Report

## 目前限制

- 仍以单轮生成 + 评审为主，未做复杂多轮修订
- 目前更偏重“可运行、可演示、可扩展”，不是最终生产版
- 来源里仍可能混入少量营销类文章，已做基础过滤

## 下一步

- 前端接入
- 更细粒度的引用追踪
- 更稳定的来源质量过滤
## Current Phase Status

- Phase 2 is complete in the working model: LangGraph checkpoints are wired to PostgreSQL through `POSTGRES_URL`, `thread_id` scopes each research run, and `list_thread_checkpoints(thread_id)` can read history back.
- The UI-facing report contract is now unified: only one report display area should be shown, with a warning banner when review does not pass.
- Phase 3 is complete in the working model: Redis caches search, web fetch, and embedding calls with best-effort fallback, while writer/reviewer generation stays uncached.

## Display Contract

- Approved report: show the final report content.
- Rejected report: show the draft report content plus the warning `⚠️ 本报告未通过系统严格审核，证据来源可能存在缺失，仅供参考。`
- Do not render separate Draft Report and Final Report panels in the UI.
## Phase 2 PostgreSQL Smoke Test

The local Docker Compose service matches the default checkpoint URL:

```env
POSTGRES_URL=postgresql://postgres:postgres@localhost:5432/deep_research
```

Start PostgreSQL:

```powershell
docker compose up -d
```

Run the pipeline with a fixed `thread_id`:

```powershell
.\.venv\Scripts\python.exe main.py --thread-id phase2_smoke_001 "Write a short report about 2026 AI agent trends."
```

Inspect persisted checkpoints:

```powershell
.\.venv\Scripts\python.exe scripts/phase2_smoke_test.py check --thread-id phase2_smoke_001
```

Optional all-in-one run helper:

```powershell
.\.venv\Scripts\python.exe scripts/phase2_smoke_test.py run --thread-id phase2_smoke_001 "Write a short report about 2026 AI agent trends."
```

Restart Python, optionally restart the `agent_postgres` container, then run the `check` command again with the same `thread_id`. The smoke test passes when the checkpoint count remains non-zero after restart.

## Phase 3 Redis API Cache

Redis is used as a best-effort cache for deterministic external calls:

- search results: 12 hours
- fetched webpage text: 72 hours
- Gemini embeddings: 30 days

The writer/reviewer Gemini generation path is not cached in this phase.

Start PostgreSQL and Redis together:

```powershell
docker compose up -d
```

The local default Redis URL is:

```env
REDIS_URL=redis://localhost:6379/0
```

If Redis is unavailable, the app logs a cache warning and falls back to direct API calls. The cache layer does not append errors to `ResearchState.errors`.

Validated behaviors:

- repeated search and webpage fetch requests reuse `cache:v1:*` entries
- embedding calls are cached with a long TTL
- Redis shutdown does not break the main research flow
