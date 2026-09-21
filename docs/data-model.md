# CODI-70｜数据模型与迁移设计 v1

日期：2026-09-12。数据库：PostgreSQL；业务 schema=`app`，图检查点 schema=`graph_checkpoint`，向量扩展 pgvector。以下为迁移设计，尚未在数据库执行。

## 1. 通用规则

主键为 UUID；时间使用 timestamptz/UTC，展示时转本地时区。未标 `?` 为非空；`?` 为可空；JSONB 保存带 schema_version 的结构化快照/输出，不能替代必要的唯一约束和关系字段。可变资源使用 `row_version bigint default 1` 乐观锁，创建/更新时间都有值。

业务枚举用 text + CHECK，由迁移管理，避免客户端任意字符串。金额使用 numeric、币种显式存储；token/耗时未知为 NULL。内部存储键永不作为公开下载 URL。

## 2. 核心实体关系

```mermaid
erDiagram
    USERS ||--o{ SESSIONS : owns
    USERS ||--o{ AGENT_CONFIGS : owns
    AGENT_CONFIGS ||--|{ AGENT_VERSIONS : versions
    USERS ||--o{ TEAM_TEMPLATES : owns
    TEAM_TEMPLATES ||--|{ TEAM_VERSIONS : versions
    USERS ||--o{ TASK_RUNS : owns
    TASK_RUNS ||--o{ STEP_RUNS : executes
    STEP_RUNS ||--o{ TOOL_CALLS : invokes
    TASK_RUNS ||--o{ MESSAGES : records
    TASK_RUNS ||--o{ HUMAN_QUESTIONS : asks
    TASK_RUNS ||--o{ RUN_DOCUMENTS : binds
    DOCUMENTS ||--o{ RUN_DOCUMENTS : supplies
    DOCUMENTS ||--o{ CHUNKS : contains
    TASK_RUNS ||--o{ ARTIFACTS : produces
    TASK_RUNS ||--o{ RUN_EVENTS : emits
    TASK_RUNS ||--|| RUN_JOBS : schedules
    TASK_RUNS ||--|| CHECKPOINT_REFS : maps
```

系统预设 AgentConfig/TeamTemplate 可以没有用户所有者；用户的克隆必须有所有者。上述图省略预设的可空关系、文档索引表和派生外键，详细约束以下表为准。

## 3. 字段字典

### 3.1 身份、配置和模板

| 表 | 字段（除通用 id/created_at/updated_at） | 唯一、索引和规则 |
| --- | --- | --- |
| users | username text、password_hash text、is_active bool、row_version | UNIQUE(username)；不存明文密码 |
| sessions | user_id FK、token_hash text、csrf_hash text、expires_at、revoked_at? | UNIQUE(token_hash)；INDEX(user_id,expires_at)；会话只属于一个用户 |
| agent_configs | owner_id FK?、visibility(system/private)、role_key、name、enabled bool、current_version int、row_version | visibility=system 时 owner=null，否则非空；INDEX(owner_id,enabled) |
| agent_versions | agent_id FK、version int、instructions text、model_profile text、parameters jsonb、tool_allowlist jsonb、output_schema_version int、created_by FK? | UNIQUE(agent_id,version)；不可更新/删除已引用版本；无密钥 |
| team_templates | owner_id FK?、visibility、name、enabled、current_version、row_version | 同角色所有权规则；首期只有预设四角色图 |
| team_versions | team_id FK、version int、graph_version text、role_versions jsonb | UNIQUE(team_id,version)；role_versions 必含四种合法角色及精确 agent/version |

角色版本 JSON 引用的合法性由事务校验，运行时再次检查角色归属和 enabled。数据库可额外拆 `team_role_versions(team_version_id,role_key,agent_id,agent_version)` 建复合外键；v1 **采用此关系表**承载权威引用，team_versions.role_versions 仅作展示快照，不能成为另一套可独立编辑的事实。

### 3.2 任务、步骤和控制

| 表 | 字段 | 唯一、索引和规则 |
| --- | --- | --- |
| task_runs | owner_id FK、mode(team/single)、status、execution_mode(mock/real)、goal、input_snapshot jsonb、config_snapshot jsonb、parent_run_id FK?、relation_type(retry/revision)?、revision_root_id FK、graph_version、epoch int、row_version、cancel_requested_at?、started_at?、finished_at?、error_code?、error_message?、usage jsonb、last_event_seq bigint | INDEX(owner_id,created_at,id)、INDEX(status)；revision_root_id 首次指自己；parent 必须同 owner；所有输入快照不可变，后续回复单独记录 |
| step_runs | run_id FK、node_key、epoch、attempt int、input_revision int、execution_key text、input_hash text、input_refs jsonb、output jsonb?、output_version int?、status、started_at?、finished_at?、error_code?、error_message?、commit_receipt UUID? | UNIQUE(execution_key)、UNIQUE(run_id,node_key,epoch,input_revision,attempt)；成功输出不可原地覆盖 |
| messages | run_id FK、step_id FK?、role(system/user/assistant/tool)、visibility(user/internal)、content jsonb、question_id FK? | INDEX(run_id,created_at,id)；internal 表示工具工作上下文，不含内部思维链 |
| human_questions | run_id FK、epoch、kind(missing_input/conflict/rework_limit/recovery)、questions jsonb、status(open/answered/cancelled)、answer jsonb?、answered_at?、row_version | 部分 UNIQUE(run_id) WHERE status=open；有明确问题版本，不接受过期答复 |
| run_commands | run_id FK、type(resume/cancel)、question_id FK?、payload jsonb、status(pending/applied/failed)、applied_at?、error_code? | UNIQUE(question_id) WHERE type=resume；取消意图由 task_runs 字段作最终判据 |
| run_jobs | run_id FK、available_at、lease_owner?、lease_until?、fencing_token bigint default 0、heartbeat_at?、recovery_count int | UNIQUE(run_id)；INDEX(available_at,lease_until)；领取/续约均受容量和版本条件约束 |
| scheduler_capacity | scope text、scope_id text、active_limit int | 复合主键(scope,scope_id)，全局/用户容量行在领取事务中锁定；活动数量从有效租约计算，不用容易漂移的独立计数 |
| checkpoint_refs | run_id FK、thread_id text、graph_version、checkpoint_id?、namespace text、last_receipt?、updated_at | UNIQUE(run_id)、UNIQUE(thread_id)；thread_id=run_id 字符串；实际 checkpoint 由适配器单独 schema 保存 |
| idempotency_keys | owner_id FK、scope text、key text、request_hash text、response_status int、response_body jsonb、resource_id UUID? | UNIQUE(owner_id,scope,key)；创建/回复/重试/修订使用；响应不含会话秘密；至少保留任务生命周期 |

TaskRun 状态枚举：queued、running、waiting_input、needs_attention、cancelling、cancelled、failed、succeeded。StepRun 状态：pending、running、waiting_input、succeeded、failed、cancelled。一个图中断的节点恢复仍关联同一 execution_key；下一次审查返工改变 input_revision 和 attempt，避免错误复用旧结果。

### 3.3 工具、资料与索引

| 表 | 字段 | 唯一、索引和规则 |
| --- | --- | --- |
| tool_calls | step_id FK、call_id text、operation_id UUID、tool_name、status、args_redacted jsonb、result_ref jsonb?、result_hash?、elapsed_ms bigint?、error_code?、started_at?、finished_at? | UNIQUE(step_id,call_id)、UNIQUE(operation_id)；稳定 operation 在重放时复用；写入结果通过 artifact 关联 |
| model_calls | step_id FK、request_key UUID、provider、model、provider_request_id?、status、input_tokens bigint?、output_tokens bigint?、elapsed_ms?、price_snapshot jsonb?、estimated_cost numeric?、currency?、error_code? | 用于聚合失败和重试成本；无供应商数据时 null，不伪造 0 |
| documents | owner_id FK、original_name、media_type、size_bytes bigint、storage_key、content_hash、version int、status(uploaded/parsing/indexing/ready/failed/unsupported/deleted)、error_code?、error_message?、deleted_at? | UNIQUE(storage_key)、INDEX(owner_id,status)；首期每次重传新 id，version 初始 1，不覆盖原对象 |
| document_indexes | document_id FK、index_version int、embedding_profile、dimension int、chunking_version、status(building/ready/failed/inactive)、error_code? | UNIQUE(document_id,index_version)；同文档仅一个 active ready 索引；切换在事务内完成 |
| chunks | document_id FK、index_id FK、ordinal int、content text、content_hash、location jsonb、embedding vector | UNIQUE(index_id,ordinal)；INDEX(document_id,index_id)；location 只存真实页/标题/偏移 |
| ingestion_jobs | document_id FK、status、available_at、lease_owner?、lease_until?、fencing_token、heartbeat_at?、attempt、error_code? | 每文档最多一个活动作业；解析/嵌入用 Worker，重试按阶段幂等 |
| run_documents | run_id FK、document_id FK、document_version、index_id FK、content_hash | 复合主键(run_id,document_id)；创建时检查同 owner 和 ready |

v1 先用无固定维度的 vector 列按 index_id 过滤做精确向量查询；每个 index_id 的 dimension 由写入校验强制一致，查询向量须使用该索引模型。演示规模先保证正确性；如后续加 HNSW，需按已锁定嵌入维度专门迁移建索引，不在本阶段假定未知维度。

解析每个文件最大 10 MB，最多 5 个绑定/运行；服务端可另设用户总配额。资料删除在事务内检查无非终态运行引用，否则 409；随后撤索引和存储，由后台清理作业实现可重试删除。

### 3.4 成果和事件

| 表 | 字段 | 唯一、索引和规则 |
| --- | --- | --- |
| artifacts | owner_id FK、run_id FK、step_id FK、operation_id FK、revision_root_id FK、version int、parent_artifact_id FK?、status(writing/draft/published/failed)、storage_key、filename、content_hash?、size_bytes?、source_refs jsonb、reviewed_versions jsonb、section_manifest jsonb、published_at?、error_code? | UNIQUE(operation_id)、UNIQUE(storage_key)；published 成果根内版本唯一，锁 revision_root 分配；同一终稿类型每 run 最多一个 published |
| run_events | run_id FK、seq bigint、schema_version int、type、step_id FK?、dedupe_key text、payload jsonb、occurred_at | 主键(run_id,seq)、UNIQUE(run_id,dedupe_key)；与状态更新同事务，用 task_runs.last_event_seq 分配 |

单角色 writer 产物保持 draft，可由任务所有者查看和下载但界面明确“试运行草稿”；团队 succeeded 必须有 published 成果。single 的非 writer 成功无需 Artifact，但必须有有效结构化角色结果。

## 4. 数据访问与删除

应用用 run_id 找 TaskRun 再检验 owner，StepRun/ToolCall/Message 不另接受客户端 owner 参数。Artifact 和 Document 自带 owner 用于下载/检索过滤，创建时校验其与 TaskRun 所有者相同。数据库约束和服务端检查同时落实。

历史引用保存文档名、版本、片段定位和 hash。删除原文后 UI 不再提供正文，图上下文不再载入被删片段；已经合法生成的报告保留其内容和来源元信息，并提示源资料不可访问。首期不提供用户注销/全量历史删除，后续另定义清除策略。

## 5. 迁移拆分与校验设计

| 迁移编号 | 内容 | CODI-71 及后续需执行的验证 |
| --- | --- | --- |
| 0001_identity | users、sessions、基础公共字段 | 新库登录数据可初始化；重复 seed 不新增同名用户 |
| 0002_configuration | agent_configs/versions、team_templates/versions/role_versions | 四角色和预设团队有合法版本；private owner 非空 |
| 0003_runs | task_runs、steps、messages、questions、commands、jobs、capacity、idempotency | 完整 FK/唯一约束；失败创建整体回滚 |
| 0004_documents | pgvector、documents、indexes、chunks、ingestion_jobs、run_documents | 扩展安装/权限检查，索引维度隔离与资料绑定 |
| 0005_delivery | tool_calls、model_calls、artifacts、run_events | 稳定 operation、事件 seq、成果版本冲突被拒绝 |
| 0006_checkpoint_bridge | checkpoint_refs；独立 checkpointer setup | 应用迁移与库提供的 checkpoint 初始化分别记录、均可重复执行 |

迁移实际创建顺序可为解决前向外键先建表再 add constraint；表名先后不是强制执行顺序。开发期只允许空测试库回滚，含业务数据环境采用备份后向前修复，不让自动降级删除历史。checkpoint schema 不由普通业务 drop-all 清理。

## 6. 一次运行的追溯示例

`用户 A → run R1（team-v1 快照）→ technical step S2（输入需求 v1）→ tool call C1（operation O1）→ document D01 / chunk D01-3 → plan v1 → reviewer step S3（reviewed_versions=1/1）→ writer S4 → artifact A1（hash H1）→ event seq 18 artifact.ready → succeeded`。

这些为桌面标识符示例，真实接口全部使用 UUID。该链路每段均有 FK 或版本/来源字段承接；实际数据库实现和自动化验证从 CODI-71 开始。
