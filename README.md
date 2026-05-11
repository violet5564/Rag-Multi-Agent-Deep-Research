# RAG Multi-Agent Deep Research

一个基于 LangGraph 的多智能体深度研究项目。用户输入研究主题后，系统会自动完成任务规划、网页搜索、正文抓取、文档切块、向量检索、子任务总结、报告撰写和报告审核。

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
- Tavily 为主搜索入口，DDGS 等后端作为 fallback
- `RecursiveCharacterTextSplitter` 负责语义切块
- Gemini Embedding + 本地 embedded ChromaDB 负责向量检索
- LangGraph checkpoint 使用 PostgreSQL 持久化
- Redis 缓存搜索、网页正文和 embedding，Redis 不可用时自动回退直连
- 最终报告按 run 保存到 `outputs/runs/{thread_id}/{run_id}/final_report.md`

## 运行示例

默认任务：

```powershell
.\.venv\Scripts\python.exe main.py
```

自定义任务：

```powershell
.\.venv\Scripts\python.exe main.py "Write a report about open-source AI agent frameworks in 2026."
```

复用固定 `thread_id`：

```powershell
.\.venv\Scripts\python.exe main.py --thread-id phase2_smoke_001 "Write a short report about 2026 AI agent trends."
```

CLI 会打印 `Thread ID` 和本次执行的 `Run ID`。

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

POSTGRES_URL=postgresql://postgres:postgres@localhost:5432/deep_research
REDIS_URL=redis://localhost:6379/0
```

## 当前阶段状态

- Phase 2 已完成：LangGraph checkpoints 通过 PostgreSQL 持久化，`thread_id` 负责 checkpoint 线程。
- Phase 3 已完成：Redis 对搜索、网页抓取和 embedding 做 best-effort 缓存，writer/reviewer 生成链路不缓存。
- Phase 4 已完成接入 Chainlit 前置准备：ChromaDB 保持本地 `.chroma/` embedded 模式，但 collection 已按 `run_id` 隔离。
- 不新增自定义 run metadata 表：`run_id` 和 `user_query` 直接写入 LangGraph checkpoint config，并由 LangGraph 存入 checkpoint metadata。

## 展示契约

- 页面主体永远只展示一份报告。
- 审核通过：展示 `final_report`。
- 审核不通过：展示 `draft_report`，并显示警告 `⚠️ 本报告未通过系统严格审核，证据来源可能存在缺失，仅供参考。`
- Chainlit 后续只消费 `build_report_display(state)`，不要直接判断 `draft_report` / `final_report`。

## Phase 2 PostgreSQL Smoke Test

启动依赖服务：

```powershell
docker compose up -d
```

跑一次固定线程任务：

```powershell
.\.venv\Scripts\python.exe main.py --thread-id phase2_smoke_001 "Write a short report about 2026 AI agent trends."
```

检查 checkpoint：

```powershell
.\.venv\Scripts\python.exe scripts/phase2_smoke_test.py check --thread-id phase2_smoke_001
```

重启 Python、VS Code 或 `agent_postgres` 后，再次执行相同检查。`Checkpoint count` 仍非 0 即通过。

## Phase 3 Redis API Cache

Redis 缓存策略：

- 搜索结果：12 小时
- 网页正文：72 小时
- Gemini embedding：30 天

检查缓存：

```powershell
docker exec agent_redis redis-cli DBSIZE
docker exec agent_redis redis-cli --scan --pattern "cache:v1:*"
```

降级测试：

```powershell
docker compose stop redis
.\.venv\Scripts\python.exe main.py "测试Redis关闭后的降级能力"
docker compose start redis
```

Redis 关闭时流程仍能生成报告，只会出现缓存 warning。

## Phase 4 Chroma Run 级隔离

本阶段不做 Chroma Docker 服务化。当前策略：

- Chroma 继续使用本地 `.chroma/` 的 `PersistentClient`
- 每次 `run_research()` 都生成独立 `run_id`
- Chroma collection 使用 `run_id` 生成名称，避免不同研究任务互相污染
- report 输出也按 `thread_id/run_id` 分目录保存
- `list_recent_runs()` 从 LangGraph checkpoint metadata 聚合历史 run，给未来 Chainlit 历史列表使用

验收重点：

- 同一个 `thread_id` 连跑两次，会得到两个不同 `run_id`
- 两次运行对应不同 Chroma collection，不再全局清空同一个 collection
- checkpoint metadata 中能看到 `run_id` 和 `user_query`
- CLI 仍只输出一个 `=== Report ===` 展示区

## 当前限制

- 仍以单次研究 + reviewer 反馈为主，没有做复杂多轮修订。
- Chroma 仍是本地 embedded 模式，适合本地 MVP；真正多用户部署时再考虑服务化。
- 来源质量过滤已经有基础机制，但仍可能混入少量营销类网页。
