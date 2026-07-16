# Cleer Property

AI 原生配方性质预测与优化平台。前端使用 React + TypeScript + Vite，Flask 后端复用 CheMixHub 本地模型，并通过 OpenAI 兼容接口调用 Qwen 完成机理分析。任务运行记录持久化到 MySQL。

## 服务结构

```text
React / Vite : http://127.0.0.1:5173
Flask API   : http://127.0.0.1:8765
MySQL 8     : 127.0.0.1:3307 / cleer_property
CheMixHub   : /Users/kk/Chem-World
```

后端按职责拆分，`server.py` 只保留启动入口：

```text
server.py              Flask 应用入口
backend/routes.py      HTTP 路由与请求编排
backend/chat_service.py 会话上下文与模型对话服务
backend/runtime.py     CheMixHub 路径、配置、可选依赖加载
backend/analysis_service.py Qwen 对话与本地机理分析
backend/catalog_service.py 任务、数据集、模型、分析工具目录用例
backend/prediction_service.py 单点预测与趋势扫描用例
db.py                  MySQL 连接、任务仓储、聊天仓储
core.py                兼容门面：任务目录与本地推理领域服务
```

## 首次启动

启动项目独立数据库：

```bash
cd /Users/kk/tmp/chem-world
docker compose up -d mysql
```

安装后端依赖：

```bash
/Users/kk/Chem-World/.venv/bin/pip install -r requirements.txt
```

启动 Flask：

```bash
cd /Users/kk/tmp/chem-world
env \
  CHEMIXHUB_ROOT=/Users/kk/Chem-World \
  QWEN_API_KEY=your_key \
  QWEN_BASE_URL=https://api-slb.packyapi.com/v1 \
  CHEMIXHUB_CHAT_MODEL=qwen3.7-plus \
  PORT=8765 \
  /Users/kk/Chem-World/.venv/bin/python server.py
```

启动前端：

```bash
cd /Users/kk/tmp/chem-world/frontend
npm install
npm run dev -- --host 0.0.0.0
```

数据库默认开发配置记录在 `.env.example`。`docker-compose.yml` 会创建独立容器 `cleer-property-mysql`、数据库 `cleer_property` 和持久化 volume。

## 真实工作流

1. 前端从 `/api/catalog` 读取 CheMixHub 配置、数据集 schema、单位和模型指标。
2. `/api/predict` 创建 MySQL 任务记录并标记为 `running`。
3. CheMixHub 本地 checkpoint 完成单点预测。
4. Qwen 只解释本地模型结果，不参与数值预测。
5. 预测结果写入任务快照并标记为 `completed`；异常任务标记为 `failed`。
6. `/api/predict/sweep` 使用本地模型逐点生成温度或二元配比响应曲线，并追加到同一任务记录。
7. 任务管理页支持筛选、详情、归档、恢复和载入工作台复跑。
8. Cleer AI 会话按 `session_id + scope` 写入 MySQL，服务重启后仍可恢复上下文。

## 主要 API

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/catalog` | 真实任务目录与输入 schema |
| GET | `/api/assets/datasets` | 数据集资产与字段结构 |
| GET | `/api/assets/models` | 本地 checkpoint、任务映射与指标 |
| GET | `/api/assets/providers` | 已配置分析模型与服务状态 |
| POST | `/api/predict` | 本地预测、Qwen 分析与任务落库 |
| POST | `/api/predict/sweep` | 本地模型参数扫描 |
| POST | `/api/chat` | 基于当前预测会话继续追问 |
| GET | `/api/chat/history` | 读取指定 scope 的持久化会话 |
| POST | `/api/chat/reset` | 清空指定 scope 的会话 |
| GET | `/api/task-runs` | 任务列表、筛选与统计 |
| GET | `/api/task-runs/<id>` | 完整请求、结果和趋势快照 |
| POST | `/api/task-runs/<id>/archive` | 归档或恢复任务 |

## 数据原则

- 预测数值只来自本地 CheMixHub 模型。
- 趋势曲线由本地模型逐点推理生成，不使用前端插值或 Mock。
- Qwen 只生成解释，并严格使用数据集元数据中的单位。
- R²、MAE、Pearson 等是测试集基准，不作为单次预测置信度。
