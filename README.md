# 多智能体开发平台

先实现一个能在本地工作区查资料、操作工具和验证结果的单 Agent，再复用内核交付一个四角色协作开发工作台。产品范围、技术栈、Multica 阶段和验收条件见 [本地 Agent 与多智能体协作开发路线](docs/agent-roadmap.md)。

## 当前进度

- CODI-69、CODI-70 保存原需求范围与架构设计的验收记录。
- 从 CODI-71 的本地工程基线接入新路线，随后在 CODI-72 手写单 Agent 循环。
- 后端：FastAPI + SQLAlchemy + Alembic，已提供存活和就绪探针。
- 前端：React + TypeScript + Vite 骨架已完成，计划用于本地工作台。
- 数据库：PostgreSQL 18 + pgvector，Docker Compose 配置已固定。

## 技术栈

| 层次 | 当前方案 | 后续方向 |
| --- | --- | --- |
| Web | React、TypeScript、Vite | 本地工作台 |
| API | FastAPI、Pydantic | 持续演进 |
| 数据 | PostgreSQL 18、pgvector | 文档索引和向量检索，单机运行状态采用 SQLite |
| 工程 | npm、pytest、ruff、Docker Compose | CI/CD |

## 本地要求

- Node.js 24、npm 11
- Python 3.13
- Docker Desktop

## 首次安装

```powershell
Copy-Item .env.example .env

python -m venv backend/.venv
Push-Location backend
.venv/Scripts/python.exe -m pip install -r requirements.lock
Pop-Location

npm install --prefix frontend --cache .npm-cache
```

## 启动数据库

```powershell
docker compose --env-file .env -f deploy/compose.yaml up -d database
backend/.venv/Scripts/python.exe -m alembic -c backend/alembic.ini upgrade head
```

数据库镜像为 `pgvector/pgvector:0.8.6-pg18-bookworm`。PostgreSQL 用于后续 RAG 阶段，单 Agent 起步练习可以独立运行。

## 启动服务

后端：

```powershell
backend/.venv/Scripts/python.exe -m uvicorn app.main:app --app-dir backend --reload --port 8000
```

前端（另开一个终端）：

```powershell
npm run dev:frontend
```

访问 `http://127.0.0.1:5173`。Vite 会把 `/api` 请求转发到 `http://127.0.0.1:8000`。

## 检查

```powershell
backend/.venv/Scripts/python.exe -m ruff check backend
backend/.venv/Scripts/python.exe -m pytest backend/tests
npm run lint:frontend
npm run test:frontend
npm run build:frontend
```

当前可验证 `GET /api/health/live`；`GET /api/health/ready` 会实际检查 PostgreSQL，数据库未启动时按契约返回 503。

## 项目文档

- [当前开发路线](docs/agent-roadmap.md)
- [旧版设计与历史资料索引](docs/README.md)
- [阶段证据](docs/evidence/)
- [学习练习](docs/learning/)

项目约定是：重复性的工程工作由助手完成，核心代码由开发者在讲解和审阅中完成。详细规则见 [`AGENTS.md`](AGENTS.md)。
