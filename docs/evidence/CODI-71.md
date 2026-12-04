# CODI-71｜工程初始化与基础服务搭建

## 启动记录（2026-09-21）

用户要求依据项目文档和 Multica 任务安排开始推进。已核对开发基线、总方案第 13～18 步、架构技术决策以及 Multica 实时任务详情。

- 前置 CODI-69、CODI-70 均为 `done`。
- CODI-71 已由 `todo` 更新为 `in_progress`，接口返回 revision=2；负责人保持原成员，不启动 Multica Agent。
- 本次完成任务启动与环境预检，尚未完成工程初始化或任何代码验收。

## 环境预检

| 检查 | 实际结果 |
| --- | --- |
| 本地内容 | 现有需求、架构、数据模型、接口、案例与实施方案；尚无应用代码 |
| Git | CLI 可用；项目目录尚未初始化为 Git 仓库 |
| Node / npm | v24.16.0 / 11.13.0 |
| Python | 3.13.14；项目依赖兼容性待实际安装验证 |
| uv / psql | 当前 PATH 未发现 |
| Docker | CLI 存在；无法连接 Docker Engine，com.docker.service 为 Stopped；读取用户 Docker 配置时同时出现访问被拒绝提示 |
| PostgreSQL | 未发现名称匹配的 Windows 服务或本机 5432 监听；不据此断言其他位置或端口未安装数据库 |

Docker/PostgreSQL 可用性影响真实数据库迁移和联调验收；工程文件与依赖配置可先准备。不得将 SQLite 或纯模拟验证记录成 PostgreSQL 验收。

## 实施顺序与检查点

1. **第 13 步，当前下一步：**建立 React + TypeScript + Vite 基础前端和 FastAPI 后端，补齐测试/格式检查入口、配置示例、启动说明；实际安装并验证后生成依赖锁文件。后续 Web 工作台迁移 Next.js。模型与数据库配置留在服务端。
2. **第 14 步：**准备 PostgreSQL + pgvector 开发服务，按数据模型建立 Alembic 迁移与幂等种子数据；验证空库升级和两名隔离用户。
3. **第 15 步：**实现存活/就绪检查、统一错误、请求 ID 和基础日志；验证数据库断开时就绪检查失败。
4. **第 16 步：**实现登录、服务端 Session、退出、CSRF 和资源所有权校验；验证未登录拒绝与跨用户隔离。
5. **第 17 步：**连接前端路由、API 客户端、登录页与任务空列表；验证刷新、会话过期和后端断开。
6. **第 18 步：**加入可替换模型模拟器，所有模拟记录明确 `execution_mode=mock`；按 README 复现完整启动。

阶段验收目标：从空环境启动，前端访问后端，用户登录后仅能访问自己的任务，并能识别模拟模式。完成运行验证并记录证据后，再更新阶段完成状态。

## 第 13 步验收记录（2026-09-21）

第 13 步已完成，工程当前包含：

- `frontend/`：React、TypeScript、Vite，含 ESLint、Prettier、Vitest 与生产构建入口；Next.js 作为后续 Web 工作台目标。
- `backend/`：FastAPI、Pydantic Settings、SQLAlchemy async、asyncpg，含 Ruff、Pytest、配置、统一错误、请求 ID、结构化请求日志和健康检查。
- 根目录 `.env.example` 只含占位配置；模型密钥仅有服务端 `APP_MODEL_API_KEY`，没有 `VITE_` 密钥字段。
- 前端 `package-lock.json` 与后端 `requirements.lock` 均由本机实际安装结果形成；npm 使用项目内缓存，不修改全局缓存配置。
- 项目已初始化为 `main` 分支的 Git 仓库；本轮未替用户创建提交。

实际验证环境与结果：

| 验证 | 结果 |
| --- | --- |
| Python | 3.13.14；Ruff 通过；Pytest 2 项通过 |
| 后端依赖 | FastAPI 0.141.1、SQLAlchemy 2.0.54、Alembic 1.20.0、asyncpg 0.31.0 等已安装并导入 |
| Node | 24.16.0；npm 11.13.0 |
| 前端依赖 | React 19.3.0、Vite 8.3.0、TypeScript 6.0.3 等已安装；ESLint 与 Prettier 通过 |
| 前端测试与构建 | Vitest 1 项通过；生产构建成功，26 个模块完成转换 |
| 运行探测 | Uvicorn 实际启动；`/api/health/live` 返回 200、`execution_mode=mock` 并回传请求 ID |
| 数据库就绪 | PostgreSQL 未启动；`/api/health/ready` 实际返回 503 `DATABASE_UNAVAILABLE`，符合当前阶段预期，不能记作数据库验收 |

测试运行出现来自当前 Starlette/FastAPI 测试客户端依赖的两条弃用警告，不影响本轮通过结果；后续依赖更新或测试客户端切换时消除，不静默屏蔽。

下一步进入第 14 步。助手先准备 PostgreSQL/pgvector 启动配置与 Alembic 框架，再以“登录用户只能看到自己的任务”为教学主线，让用户实现第一组关键实体关系与所有权规则。当前没有提前实现该核心业务逻辑。

## 第 14 步基础设施准备（2026-09-21）

- 已添加独立 Compose 项目 `multi-intelligent-platform`，固定镜像 `pgvector/pgvector:0.8.6-pg18-bookworm`，仅把 5432 发布到本机回环地址。
- Docker Engine 29.6.2 已启动；数据库容器健康。实际查询得到 PostgreSQL 18.6，pgvector 可用版本 0.8.6。
- 已添加 SQLAlchemy 声明基类、约束命名规则、Alembic 配置和异步迁移环境；离线 SQL 生成及连接真实数据库执行空迁移均成功。
- 数据库运行时再次启动 API，`/api/health/ready` 实际返回 200 `{"status":"ready"}`，请求 ID 正常回传。
- PostgreSQL 18 首次因旧式 `/var/lib/postgresql/data` 挂载失败；已依据容器日志改为 `/var/lib/postgresql`，并用新卷 `postgres_data_v18` 成功启动。
- 自动审批拒绝删除首次创建的旧卷，理由是尚未用只读证据证明卷为空且删除不可逆；因此保留 `deploy_postgres_data` 和 `multi-intelligent-platform_postgres_data`，没有用规避方式清理。

第 14 步尚未完成：核心实体及首批迁移留待教学练习后实现。练习说明见 [练习 01：任务所有权模型](../learning/01-ownership-model.md)。2026-09-21 后续前端基线改为 React；当前 Vite 骨架会同步迁移，Next.js 留在后续 Web 工作台阶段。

## React 前端迁移记录（2026-09-21）

- 用户确认前端技术路线改为 React，后期 Web 工作台采用 Next.js。
- 已移除原前端组件、路由、状态管理、Lint 与测试依赖，改为 React 19.3.0、React DOM 19.3.0、React Router 7.18.4、Vite React 插件和 React Testing Library。
- 当前页面已迁移到 `App.tsx` 与 `main.tsx`，健康检查行为保持不变；Vite 只是当前可验证的基础壳，Next.js 不在本次 CODI-71 骨架中提前接入。
- React 迁移后的 ESLint、Prettier、Vitest 和生产构建均通过；前端测试 1 项通过，构建转换 24 个模块。
- 文档、协作分工和 Multica CODI-70～80 的技术栈说明已同步为 React；后续 Web 工作台任务明确迁移 Next.js。

依据：[开发基线](../README.md)、[架构](../architecture.md)、[数据模型](../data-model.md)、[API 契约](../api-contract.md)、[总方案](../../多智能体平台实施方案.md)。

## 01.1 与 01.2 验收记录（2026-12-04）

### 环境复现（CODI-235）

- 统一使用 `backend/.venv`（Python 3.13.14），六个核心依赖导入验证通过；根目录重复的 `.venv` 已删除，PyCharm 解释器切至 `backend/.venv`。
- `docker compose --env-file .env -f deploy/compose.yaml up -d database` 启动数据库，`ps` 显示 `healthy`。
- Uvicorn 实际启动；`GET /api/health/live` 返回 200 且 `execution_mode=mock`；`GET /api/health/ready` 返回 200。
- 失败路径：停止 database 后 `ready` 返回 503 `DATABASE_UNAVAILABLE`；恢复数据库后重新返回 200。
- `ruff check backend`：`All checks passed!`；`pytest backend/tests`：11 passed。
- 仍有 `.pytest_cache` 目录的 Windows 权限警告，不影响测试结果，未静默屏蔽。

### 所有权模型

- 用户实现：`backend/app/db/models/identity.py` 的 `User`、`runs.py` 的 `TaskRun`、`models/__init__.py`。
- 结构：`users(id UUID 主键, username 唯一且非空, password_hash 非空)`；`task_runs(id UUID 主键, owner_id UUID 非空外键 users.id, goal 非空文本)`；`User.runs` 与 `TaskRun.owner` 通过 `back_populates` 配对，`owner_id` 建索引。
- 助手完成：6 个模型测试、`migrations/env.py` 模型包导入、迁移生成与执行。
- 迁移 `93e4c7d6dbe7_create_users_and_task_runs.py` 实际执行成功；`psql` 确认外键 `fk_task_runs_owner_id_users` 和索引 `ix_task_runs_owner_id`；`downgrade -1` 删除两张表，再次 `upgrade head` 恢复。

### 脚本化 CLI（CODI-238）

- 用户实现：`backend/app/agent/model.py`（`ModelReply`、`scripted_model`）、`cli.py`（参数解析、模式分发）、`__main__.py`。
- 助手完成：3 个 CLI 测试与 import 格式修复。
- `python -m app.agent "帮我查看 README"` 连续两次均输出 `[mode=scripted] 脚本化模型收到：帮我查看 README`，结果一致。
- `--mode real` 输出 `[real] 不可用：真实模型模式尚未接入；当前只验证脚本化夹具。`，退出码 2。
- 测试合计 11 passed：health 2 项、模型 6 项、CLI 3 项。

### 实现者与未验证项

- 用户亲手实现：`User` / `TaskRun` 模型、脚本化模型与 CLI 入口。
- 助手实现：测试、Alembic 接线、迁移、文档与格式整理。
- 尚未实现或验证：真实模型接入（CODI-236）、登录会话与 owner 查询过滤、CSRF、前端业务页面。
- 脚本化模型不计作真实模型验收；本记录只覆盖无模型凭证、无外部模型的本地运行。
