# 练习 01｜用数据库关系表达“任务属于谁”

## 业务场景

用户 A 和用户 B 都有任务。服务端收到 `GET /runs` 时，必须从登录会话取得当前用户 ID，并只查询 `task_runs.owner_id == current_user.id` 的记录。客户端不能通过参数指定 owner。

本次只完成数据层最核心的一小段：`User` 与 `TaskRun` 的所有权关系。状态枚举、时间戳、配置快照等重复字段在关系验证后由助手补齐。

## 你要创建的内容

在 `backend/app/db/models/` 下创建：

1. `__init__.py`
2. `identity.py`：定义 `User(Base)`。
3. `runs.py`：定义 `TaskRun(Base)`。

先实现以下字段和关系：

| 模型 | 内容 |
| --- | --- |
| User | 表名 `users`；UUID 主键 `id`；唯一且不可为空的 `username`；不可为空的 `password_hash`；一对多属性 `runs` |
| TaskRun | 表名 `task_runs`；UUID 主键 `id`；不可为空的 `owner_id`，外键指向 `users.id`；不可为空的 `goal`；多对一属性 `owner` |

使用 SQLAlchemy 2 的类型标注写法：`Mapped[...]`、`mapped_column(...)`、`relationship(...)`。UUID 在 Python 侧使用 `uuid.UUID`，默认值使用函数本身，而不是提前调用函数产生一个固定值。

## 关系必须满足的约束

- `User.runs` 与 `TaskRun.owner` 通过 `back_populates` 成对。
- `TaskRun.owner_id` 必须由数据库外键约束；只写 Python relationship 不足以保证数据完整性。
- `owner_id` 不可为空，因为首期不存在“无主任务”。
- 不在模型中接受前端传来的 owner；身份来源属于后续会话依赖。
- 暂时不要创建迁移，也不要补任务状态、JSON 快照或登录接口。

## 你需要能够解释

完成后，请用自己的话回答：

1. `owner_id` 和 `owner` 分别保存或表示什么？
2. 为什么业务查询仍然必须带 owner 过滤，不能只依赖外键？
3. 为什么 UUID 的 `default` 应传函数，而不是 `uuid4()` 的调用结果？

## 我会怎样验收

助手会先评审模型映射，再补充自动测试并生成第一份 Alembic 迁移。检查点包括：元数据能发现两张表、外键方向正确、用户名唯一、任务必须有 owner，以及 PostgreSQL 空库可升级和回退。
