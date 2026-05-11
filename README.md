# InsightGraph: Multi-Agent Deep Research System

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

- Gemini LLM 负责 `planner / summarizer / writer / reviewer`
- Tavily 为主搜索引擎，DDG + web fetch 为 fallback
- `RecursiveCharacterTextSplitter` 负责语义切块
- Gemini Embedding + ChromaDB 负责向量检索
- `reviewer` 会对报告质量进行打分并给出建议
- 最终报告会保存为 `outputs/final_report.md`

## 当前完成度

项目已经打通端到端链路，当前可以：

- 从用户问题生成 3-5 个子任务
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
运行实例
![运行结果截图](./images/对话界面.png)
![查询历史对话截图](./images/历史记录.png)
## Docker 部署

如果想直接用容器跑完整系统：

```powershell
docker compose up --build
```

然后访问：

```text
http://localhost:8000
```

说明：

- `app` 负责 Chainlit UI
- `postgres` 负责 LangGraph checkpoint 持久化
- `redis` 负责缓存
- Chroma 仍然使用本地 embedded 模式，通过 `.chroma/` 卷持久化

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
