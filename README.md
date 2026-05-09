# RAG Multi-Agent Deep Research

这是一个基于 LangGraph 的多智能体深度调研系统学习项目，目标是实现一个可以写进简历的 Research Agent：用户输入一个复杂研究主题后，系统自动完成任务规划、网页搜索、正文抓取、文档切块、向量检索，并最终生成带证据支撑的研究报告。

当前项目处于 RAG 检索链路已跑通、Writer/Reviewer 待升级阶段。

## 项目目标

示例输入：

```text
Write a 2026 global AI agent industry report, focusing on open-source framework comparison.
```

预期系统流程：

```text
Planner Agent
  -> Researcher Agent
  -> Chunker
  -> Retriever / RAG
  -> Writer Agent
  -> Reviewer Agent
```

核心技术点：

- LangGraph 多节点 workflow 编排
- Planner / Researcher / Writer / Reviewer 多角色协作
- Tavily 搜索与网页正文获取
- RecursiveCharacterTextSplitter 文档切块
- Gemini Embedding + ChromaDB 本地向量库
- 基于 retrieved chunks 的证据检索

## 当前架构

当前 LangGraph 流程：

```text
START
  -> planner
  -> researcher
  -> chunker
  -> retriever
  -> writer
  -> reviewer
  -> END
```

各节点职责：

- `planner`：调用 Gemini LLM，把用户研究主题拆成 3-5 个搜索子任务。
- `researcher`：调用统一搜索工具，默认使用 Tavily，获取搜索结果和网页正文。
- `chunker`：使用 `RecursiveCharacterTextSplitter` 把长文档切成适合 RAG 的文本块。
- `retriever`：使用 Gemini Embedding 将 chunks 向量化，写入 ChromaDB，并检索最相关证据块。
- `writer`：当前仍是占位实现，下一阶段会升级为基于 RAG 证据写作。
- `reviewer`：当前仍是占位实现，下一阶段会升级为 LLM 审核。

## 当前进度

已经完成：

- 项目基础结构与虚拟环境配置
- LangGraph 线性 workflow 骨架
- Gemini Planner Agent
- Tavily 主搜索路径
- DDG + web fetch fallback 路径
- 网页正文抓取与基础过滤
- `documents` 状态结构
- `document_chunks` 状态结构
- 基于 `RecursiveCharacterTextSplitter` 的语义切块
- Gemini Embedding 工具层
- ChromaDB 本地向量库工具层
- `retrieved_chunks` 检索结果状态
- Retriever 节点：`document_chunks -> embeddings -> ChromaDB -> retrieved_chunks`
- `main.py` 调试输出：Plan Items、Search Results、Documents、Document Chunks、Retrieved Chunks、Errors、Final Report

一次当前阶段运行结果示例：

```text
Search Results: 12
Fetched documents: 12
Generated chunks: 425
Retrieved chunks: 15
```

这说明当前已经跑通：

```text
网页搜索 -> 正文获取 -> 文档切块 -> 向量化 -> ChromaDB 检索
```

## 项目结构

```text
rag_multi_agent_deep_research/
  main.py                    # 命令行入口，运行完整 LangGraph workflow
  requirements.txt           # Python 依赖
  README.md                  # 项目说明
  .env.example               # 环境变量示例

  src/
    graph.py                 # LangGraph 图结构
    state.py                 # 全局 ResearchState 和 TypedDict 类型

    llm/
      gemini.py              # Gemini 文本生成接口

    nodes/
      planner.py             # 规划节点
      researcher.py          # 搜索与正文获取节点
      chunker.py             # 文档切块节点
      retriever.py           # RAG 检索节点
      writer.py              # 报告写作节点，当前为占位实现
      reviewer.py            # 报告审核节点，当前为占位实现

    rag/
      embeddings.py          # Gemini Embedding 封装
      vector_store.py        # ChromaDB 写入与检索封装

    tools/
      search.py              # Tavily / DDG 统一搜索工具
      webpage.py             # 网页正文抓取 fallback
      splitter.py            # RecursiveCharacterTextSplitter 文本切块
```

## 环境变量

复制 `.env.example` 为 `.env`，并填写自己的 API key：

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

- `GEMINI_API_KEY` 同时用于 LLM 和 Embedding。
- Embedding 当前使用 `models/gemini-embedding-001`。
- ChromaDB 使用本地持久化目录 `.chroma/`，该目录不会提交到 Git。

## 运行方式

安装依赖：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

运行默认调研任务：

```powershell
.\.venv\Scripts\python.exe main.py
```

运行自定义调研任务：

```powershell
.\.venv\Scripts\python.exe main.py "Write a report about open-source AI agent frameworks in 2026."
```

## 当前限制

- `writer` 仍是模拟报告，没有真正使用 `retrieved_chunks` 生成正式报告。
- `reviewer` 仍是模拟审核，没有真正检查事实一致性或证据覆盖。
- 图结构目前是线性流程，暂时没有 reviewer 不通过后回到 writer 的条件边。
- URL 规范化去重还不完善，带 `utm_*`、`srsltid` 的重复网页可能会重复入库。
- ChromaDB 当前采用每次运行重建 collection 的原型策略，尚未做长期增量知识库。

## 下一步计划

优先级从高到低：

1. Writer Agent v2：让 Writer 基于 `retrieved_chunks` 写结构化报告，并附来源 URL。
2. Reviewer Agent v2：让 Reviewer 检查报告是否覆盖用户重点、是否基于证据、是否存在明显幻觉。
3. LangGraph 条件边：Reviewer 不通过时回到 Writer 重写，达到最大轮次后输出当前最好版本。
4. URL 规范化：去除 `utm_*`、`srsltid` 等 tracking 参数，减少重复 documents 和 chunks。
5. 报告导出：支持把最终报告保存为 Markdown 文件。

## 学习重点

这个项目的学习路线不是一次性做复杂系统，而是逐步搭建：

```text
线性多节点 workflow
  -> LLM Planner
  -> 搜索与网页正文
  -> 文档切块
  -> Embedding + ChromaDB
  -> 证据写作
  -> 审核与重写循环
```

当前已经完成到 `Embedding + ChromaDB` 阶段。
