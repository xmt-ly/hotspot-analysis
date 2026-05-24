# A 股热点分析 — 启动文档

按顺序执行即可完成**后端 + 前端**联调启动。更完整的架构与接口说明见 [DEVELOPMENT.md](./DEVELOPMENT.md)。

---

## 前置条件

| 组件 | 要求 |
|------|------|
| Python | 3.10+（推荐；与 AkShare / LangChain 兼容） |
| Node.js | 18+（用于前端 Vite） |
| 网络 | 可访问 AkShare 数据源与（可选）DashScope |

可选：使用 Conda 环境，例如解释器路径  
`D:\Anaconda3\envs\face_env\python.exe`（工作区 `.vscode/settings.json` 已可指向该路径）。

---

## 第一步：后端依赖

在 **`backend`** 目录执行（将 `python` 换成你的解释器路径亦可）：

```powershell
cd d:\DevelopTools\热点分析\backend
python -m pip install -r requirements.txt
```

若后续运行中报 `stock_news_em` / `curl_cffi` 相关错误：

```powershell
python -m pip install curl_cffi
```

---

## 第二步：环境变量（可选但推荐）

Agent 使用通义千问时需要 API Key。

```powershell
cd d:\DevelopTools\热点分析\backend
copy env.example .env
```

用编辑器打开 **`backend/.env`**，至少配置其一：

- `QWEN_API_KEY=你的密钥`  
- 或 `DASHSCOPE_API_KEY=你的密钥`  

不配置时，Agent 会以**离线工具汇总**模式运行，其余看板仍可拉取行情与要闻。

---

## 第三步：启动后端

```powershell
cd d:\DevelopTools\热点分析\backend
$env:PYTHONPATH = "."
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

看到类似 `Uvicorn running on http://127.0.0.1:8000` 即成功。

- 接口文档：<http://127.0.0.1:8000/docs>  
- 健康检查：<http://127.0.0.1:8000/api/health>

**注意**：必须在 `backend` 目录下执行，且设置 `PYTHONPATH` 为当前目录（`.`），否则 `import app` 会失败。

---

## 第四步：启动前端

**另开一个终端**：

```powershell
cd d:\DevelopTools\热点分析\frontend
npm install
npm run dev
```

首次克隆项目时需 `npm install`；已安装过依赖可直接 `npm run dev`。

终端会打印本地地址，一般为：

<http://127.0.0.1:5173>

浏览器打开该地址即可使用看板；前端通过开发代理把 **`/api`** 转到 **`http://127.0.0.1:8000`**，请勿关闭后端窗口。

---

## 启动检查清单

| 检查项 | 正常表现 |
|--------|----------|
| 后端 | 8000 端口无报错，/docs 可打开 |
| 前端 | 5173 页面可打开，点击「刷新数据」无持续报错 |
| 仅前端报错 / 502 | 先确认后端已启动且端口为 8000 |

---

## 停止服务

- 后端、前端终端中分别按 **`Ctrl+C`** 结束进程。

---

## 仅验证后端（不启前端）

```powershell
cd d:\DevelopTools\热点分析\backend
$env:PYTHONPATH = "."
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

浏览器访问 <http://127.0.0.1:8000/docs> 手动调接口即可。

---

## 常见问题（启动相关）

| 问题 | 处理 |
|------|------|
| `ModuleNotFoundError: No module named 'app'` | 在 `backend` 目录执行，并设置 `$env:PYTHONPATH="."` |
| 前端「刷新数据」失败 | 确认后端已起、防火墙未拦 8000 |
| 端口被占用 | 改 uvicorn 端口如 `--port 8001`，并同步修改 `frontend/vite.config.ts` 里 `proxy.target` |
| AkShare 请求失败 | 检查网络；非交易日涨停数据可能为空属正常 |

更详细的模块说明与 API 列表见 **[DEVELOPMENT.md](./DEVELOPMENT.md)**。
