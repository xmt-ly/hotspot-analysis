# A 股热点分析 — 开发文档

本文档说明本地开发环境、项目结构、接口约定与常见问题，便于维护与二次开发。

**只想先跑起来？** 请看精简步骤：[STARTUP.md](./STARTUP.md)。

---

## 1. 项目概述

面向 A 股「热点」的多维度分析演示项目：

| 维度 | 实现要点 |
|------|----------|
| 板块 / 概念 | AkShare：`stock_board_industry_name_em`、`stock_board_concept_name_em`，规则热度分 |
| 情绪与话题 | AkShare 要闻（财新数据通 + 东财个股新闻）+ jieba TF-IDF + 简单词典情感 |
| 异动 | AkShare：`stock_zt_pool_em`（按交易日回退） |
| 固定输入 | CSV 上传或示例接口，板块聚合统计 |
| 智能分析 | LangChain `create_agent` + 工具；优先通义千问（DashScope 兼容 OpenAI 协议），可选 OpenAI |

**后端**：Python 3.10+ 推荐（与 AkShare、LangChain 兼容性更好），FastAPI。  
**前端**：Vue 3 + Vite + ECharts，开发时代理 `/api` 到本机 8000 端口。

---

## 2. 目录结构

```
热点分析/
├── backend/                 # FastAPI 服务
│   ├── app/
│   │   ├── main.py          # 应用入口、CORS、路由挂载
│   │   ├── config.py        # pydantic-settings，读取 .env
│   │   ├── api/routes.py    # REST 路由
│   │   ├── models/schemas.py
│   │   └── services/
│   │       ├── eastmoney.py      # 行情（AkShare，asyncio.to_thread）
│   │       ├── eastmoney_sync.py # Agent 工具用同步 AkShare
│   │       ├── crawler.py        # 要闻（AkShare）
│   │       ├── nlp.py
│   │       ├── rules.py
│   │       └── stock_agent.py    # LangChain Agent
│   ├── data/sample_stocks.csv
│   ├── requirements.txt
│   └── env.example          # 环境变量模板（复制为 .env）
├── frontend/                # Vue3 前端
│   ├── src/App.vue
│   ├── src/api/client.ts
│   ├── vite.config.ts       # 开发代理 /api -> 8000
│   └── package.json
├── docs/
│   └── DEVELOPMENT.md       # 本文档
└── .vscode/settings.json    # 可选：工作区 Python 解释器
```

---

## 3. 环境准备

### 3.1 Python（Conda 示例）

工作区已可配置解释器为：

`D:\Anaconda3\envs\face_env\python.exe`

在 **`backend`** 目录安装依赖：

```powershell
cd d:\DevelopTools\热点分析\backend
D:\Anaconda3\envs\face_env\python.exe -m pip install -r requirements.txt
```

若 `stock_news_em` 相关报错，可补充：

```powershell
python -m pip install curl_cffi
```

### 3.2 Node.js（前端）

```powershell
cd d:\DevelopTools\热点分析\frontend
npm install
```

### 3.3 环境变量

```powershell
cd d:\DevelopTools\热点分析\backend
copy env.example .env
```

编辑 **`backend/.env`**（不要提交真实密钥到 Git）：

| 变量 | 说明 |
|------|------|
| `QWEN_API_KEY` 或 `DASHSCOPE_API_KEY` | 通义千问 DashScope API Key，二选一 |
| `QWEN_BASE_URL` | 默认 `https://dashscope.aliyuncs.com/compatible-mode/v1` |
| `QWEN_MODEL` | 如 `qwen-plus`、`qwen-turbo` |
| `OPENAI_API_KEY` | 未配置千问时使用 OpenAI |

未配置任何 LLM Key 时，Agent 仍返回 **离线工具汇总**（板块 + 涨停摘要）。

---

## 4. 本地运行

### 4.1 启动后端

在 **`backend`** 下将 `app` 作为包根（`PYTHONPATH` 指向 `backend`）：

```powershell
cd d:\DevelopTools\热点分析\backend
$env:PYTHONPATH = "."
D:\Anaconda3\envs\face_env\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- 服务根路径：http://127.0.0.1:8000  
- Swagger：http://127.0.0.1:8000/docs  
- 业务接口前缀：`/api`（见 `config.py` 中 `api_prefix`）

### 4.2 启动前端

```powershell
cd d:\DevelopTools\热点分析\frontend
npm run dev
```

浏览器访问终端提示的地址（一般为 http://127.0.0.1:5173）。`/api` 由 Vite 代理到 `127.0.0.1:8000`。

### 4.3 生产构建前端

```powershell
cd frontend
npm run build
```

产物在 `frontend/dist`，可由任意静态服务器或 Nginx 托管；需将 `/api` 反向代理到后端。

---

## 5. HTTP API 一览

前缀均为 **`/api`**。

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/health` | 健康检查 |
| GET | `/sector/boards` | 行业板块 + 热度分 |
| GET | `/sector/concepts` | 概念板块 + 热度分 |
| GET | `/anomaly/limit-up` | 涨停池摘要与列表 |
| GET | `/sentiment/news` | 要闻 + NLP 关键词与情感比例 |
| GET | `/sample/fixed` | 固定输入示例 JSON |
| POST | `/input/fixed/csv` | 上传 CSV（`symbol`/`代码` 等列） |
| POST | `/agent/chat` | Body: `{"message": "..."}`，Agent 回复 |

请求体模型见 `backend/app/models/schemas.py`。

---

## 6. 核心模块说明

### 6.1 行情 `eastmoney.py`

虽文件名为历史遗留，数据均通过 **AkShare** 获取，并在异步路由中用 **`asyncio.to_thread`** 调用，避免阻塞事件循环。

- 涨停池按自然日向前尝试多个 `date`，以兼容非交易日。

### 6.2 要闻 `crawler.py`

- `fetch_news_akshare`：`stock_news_main_cx` + 多代码 `stock_news_em` 聚合去重。  
- `crawl_eastmoney_cjxw_news` 为兼容别名，内部转调上述函数。

### 6.3 Agent `stock_agent.py`

- 工具：`sector_rotation_brief`、`limit_up_brief`（同步 AkShare）。  
- 有千问/OpenAI Key 时使用 `create_agent`；否则走规则拼接。

### 6.4 CORS

默认允许 `http://localhost:5173` 与 `http://127.0.0.1:5173`。其他前端地址请在 `config.py` 的 `cors_origins` 或环境变量扩展（若你自行增加 `Field`）中配置。

---

## 7. 依赖与数据源说明

- **AkShare**：封装东财等数据源，接口可能随版本变更；遇到问题优先 `pip install -U akshare` 并对照 [AkShare 文档](https://akshare.akfamily.xyz/)。  
- **合规**：本项目仅供学习研究，请注意数据源使用条款、频率与版权；生产环境建议使用持牌数据服务。  
- **密钥**：`.env` 加入 `.gitignore`（若尚未），切勿将真实 API Key 写入 `env.example` 或提交到仓库。

---

## 8. 常见问题

| 现象 | 可能原因 | 处理建议 |
|------|----------|----------|
| 板块/涨停为空或报错 | 非交易时段、网络、AkShare 接口变更 | 换交易日重试；升级 akshare；看 502 返回的 detail |
| `stock_news_em` 失败 | 缺少 `curl_cffi` 或反爬 | `pip install curl_cffi`；稍后重试 |
| Agent 401/403 | 千问 Key 错误或未开通模型 | 检查 DashScope 控制台与 `QWEN_MODEL` |
| 前端连不上 API | 后端未启动或端口不一致 | 确认 8000 与 `vite.config.ts` 中 proxy 一致 |
| 修改 `.env` 不生效 | `get_settings` 带缓存 | 重启 uvicorn 进程 |

---

## 9. 版本与维护

- 后端版本号：`app/main.py` 中 `FastAPI(..., version="0.1.0")`。  
- 建议为重大变更更新本文档「HTTP API」与「目录结构」两节。

如有新接口或新数据源，请同步更新 `routes.py`、`schemas.py` 与本说明。
