# 多智能体开发平台

项目正在实施 CODI-71（工程初始化与基础服务搭建）。产品与技术基线见 [docs/README.md](docs/README.md)。

## 本地要求

- Node.js 24、npm 11
- Python 3.13
- PostgreSQL 与 pgvector（第 14 步接入；当前尚未完成数据库迁移）

## 首次安装

```powershell
Copy-Item .env.example .env

python -m venv backend/.venv
Push-Location backend
.venv/Scripts/python.exe -m pip install -r requirements.lock
Pop-Location

npm install --prefix frontend --cache .npm-cache
```

## 数据库

Docker Desktop 启动后，在项目根目录运行：

```powershell
docker compose -f deploy/compose.yaml up -d database
backend/.venv/Scripts/python.exe -m alembic -c backend/alembic.ini upgrade head
```

数据库镜像固定为 `pgvector/pgvector:0.8.6-pg18-bookworm`。迁移框架已准备好，首个业务迁移将在关键实体教学练习完成后生成。

## 启动

后端：

```powershell
backend/.venv/Scripts/python.exe -m uvicorn app.main:app --app-dir backend --reload --port 8000
```

前端（另开一个终端）：

```powershell
npm run dev:frontend
```

当前 React + Vite 骨架访问 `http://127.0.0.1:5173`，Vite 会把 `/api` 转发到 `http://127.0.0.1:8000`。后续 Web 工作台阶段迁移到 Next.js。

## 检查

```powershell
backend/.venv/Scripts/python.exe -m ruff check backend
backend/.venv/Scripts/python.exe -m pytest backend/tests
npm run lint:frontend
npm run test:frontend
npm run build:frontend
```

当前可验证 `GET /api/health/live`。`GET /api/health/ready` 会实际检查 PostgreSQL；数据库未启动时按契约返回 503。登录、资源所有权和任务列表将在第 14～17 步实现。
