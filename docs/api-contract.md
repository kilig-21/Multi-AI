# CODI-70｜HTTP API 与 SSE 契约 v1

日期：2026-09-12；前缀 `/api`，正文 UTF-8 JSON。此为实现基线，尚无运行中的接口。UUID 在例子中使用合法格式；时间为 UTC ISO-8601；列表稳定按 created_at、id 排序。

## 1. 通用协议

- 除登录外均需 Session Cookie；`GET /api/health/live`、`GET /api/health/ready` 可匿名，但不暴露配置。就绪失败返回 503。
- 写请求必须携带 `X-CSRF-Token`，登录除外但仍校验 Origin；登录和 CSRF token 取得流程见下表。
- 任务创建、人工回复、取消、重试、修订携带 `Idempotency-Key`（1～128 字符）。作用域=用户+操作+目标资源；同键同正文返回首次成功响应，同键不同正文 409。
- 创建前做完整参数校验；缺失/非法字段 422。拒绝的校验请求不冻结幂等键，成功事务才保存响应。
- 修改配置和回复携带 `expected_version`，版本落后 409；禁止 last-write-wins 静默覆盖。
- 列表查询 `limit` 默认 20、最大 100，`cursor` 为服务端不透明游标；返回 `{items:[],next_cursor:null}`。用户不能用过滤条件修改查询 owner。
- 错误统一 `{error:{code,message,retryable,details},request_id}`，details 只含允许展示的字段/冲突状态，不带堆栈、密钥或他人内容。

## 2. 身份与配置

| 方法与路径 | 输入 | 成功响应 | 主要失败 |
| --- | --- | --- | --- |
| POST /auth/login | username、password | 200 `{user:{id,username}}`；设置 Session Cookie，轮换会话 | 401 INVALID_CREDENTIALS、429 LOGIN_RATE_LIMITED |
| GET /auth/session | 无 | 200 `{user,csrf_token,expires_at}`，Cache-Control:no-store | 401 SESSION_EXPIRED |
| POST /auth/logout | 空对象 + CSRF | 204；撤销会话，清除 Cookie | 401 未登录；CSRF 无效 403 |
| GET /agents | cursor/limit，enabled 可选 | 200 分页 AgentSummary：id、name、role_key、visibility、enabled、current_version、row_version | 401 |
| GET /agents/{id} | 无 | 200 summary + current_config，无密钥 | 404 RESOURCE_NOT_FOUND |
| GET /agents/{id}/versions/{version} | 无 | 200 不可变配置版本 | 404 |
| POST /agents | name、role_key、instructions、model_profile、parameters、tool_allowlist、output_schema_version | 201 AgentSummary；private、owner=当前用户、version=1 | 422 TOOL_NOT_ALLOWED / MODEL_PROFILE_UNKNOWN |
| PATCH /agents/{id} | expected_version、可选 name/enabled/instructions/parameters/model_profile/tool_allowlist | 200 新 summary；内容变更生成 config 版本，启停只增 row_version | 409 VERSION_CONFLICT；system 预设修改为 403，只能克隆 |
| GET /teams | cursor/limit | 200 分页 `{id,name,version,graph_version,role_versions,enabled}` | 401 |

`role_key` 只能是 requirements/technical/reviewer/writer；平台固定输出 schema 不由普通用户自定义。克隆系统配置使用 POST /agents 携带已读取的允许字段。首期团队模板为种子配置，只读；运行创建可在固定四角色拓扑内用 `role_overrides` 选择自己的合法角色版本，不提供任意图编辑 API。

## 3. 资料接口

| 方法与路径 | 输入 | 成功响应 | 主要失败 |
| --- | --- | --- | --- |
| POST /documents | multipart file；可选 client_upload_id(UUID) | 202 `{id,name,version,status:"uploaded",size_bytes}`，Worker 异步解析索引 | 413 FILE_TOO_LARGE、415 UNSUPPORTED_MEDIA_TYPE、429 STORAGE_QUOTA |
| GET /documents | cursor/limit | 200 分页 DocumentSummary | 401 |
| GET /documents/{id} | 无 | 200 `{id,name,version,status,index_version,error,created_at}` | 404 |
| POST /documents/{id}/reindex | expected_version、Idempotency-Key | 202 文档/索引任务状态 | 409 DOCUMENT_IN_USE 或已索引中；不可修复解析失败 422 |
| DELETE /documents/{id} | 无 | 202 `{id,status:"deleted"}`；立即逻辑删除和撤除检索，物理清理异步 | 409 DOCUMENT_IN_USE；404 |

上传检测成功不等于解析成功。文本提取失败时状态 unsupported/failed，GET 返回错误说明；创建任务必须只接受 ready 索引。相同用户同 client_upload_id 相同文件 hash 返回已有文档，不同 hash 为 409。新增上传产生新 document_id，不修改旧版本。

## 4. 任务创建与查询

`POST /runs` 团队模式最小请求：

```json
{
  "mode": "team",
  "execution_mode": "mock",
  "goal": "根据课程资料策划校园二手交易平台",
  "team_id": "10000000-0000-4000-8000-000000000001",
  "team_version": 1,
  "role_overrides": {},
  "document_ids": ["20000000-0000-4000-8000-000000000001"]
}
```

规则：goal 必填 1～12000 字符；附件最多 5 个且归属当前用户、ready；team 与版本存在且启用；覆盖角色必须 role_key 对应一致、当前启用、对当前用户可见。配置、图和附件版本冻结后写事务。

single 模式将 team 字段替换为 `agent_id,agent_version,role_input`，role_input 按需求文档的四角色契约校验。team/single 参数互斥；mock/real 由服务端允许模式进一步限制，不能通过客户端标记让模拟结果冒充真实。

成功返回 202：

```json
{
  "id": "30000000-0000-4000-8000-000000000001",
  "status": "queued",
  "mode": "team",
  "execution_mode": "mock",
  "row_version": 1,
  "last_event_seq": 1,
  "created_at": "2026-09-12T08:00:00Z"
}
```

| 方法与路径 | 输入 | 成功响应 | 主要失败 |
| --- | --- | --- | --- |
| GET /runs | cursor/limit、status 可选 | 200 RunSummary 列表（id、goal、mode、status、created_at、updated_at） | 422 INVALID_STATUS |
| GET /runs/{id} | 无 | 200 RunSnapshot，详见下文 | 404 |
| GET /runs/{id}/events | Last-Event-ID 或 after 游标 | 200 text/event-stream | 401/404、410 EVENT_CURSOR_EXPIRED |
| POST /runs | 上述联合请求 | 202 新运行/幂等重放 | 409 DOCUMENT_NOT_READY / CONFIG_DISABLED / IDEMPOTENCY_CONFLICT；503 MODEL_NOT_CONFIGURED |

RunSnapshot 字段：`id,mode,status,execution_mode,row_version,goal,config_summary,steps[{id,node_key,status,attempt,input_version,output_version,summary,error}],current_question,artifacts[{id,status,version}],usage{input_tokens,output_tokens,estimated_cost,currency},error,last_event_seq,parent_run_id,created_at,updated_at`。查询时在一致的数据库快照里读取投影和 last_event_seq；只返回 user 可见摘要，不返回系统提示词中的秘密配置或内部消息全文。

## 5. 人工回复、取消、重试和修订

`POST /runs/{id}/responses`：

```json
{
  "question_id": "40000000-0000-4000-8000-000000000001",
  "expected_version": 1,
  "answers": [{"field_id": "payment_policy", "text": "以课程要求为准，首期只做线下交易"}],
  "continue_with_new_budget": false
}
```

answers 1～20 项，每项 text 1～6000 字符；必须覆盖所有 blocking 字段。expected_version 指问题 row_version。needs_attention 继续要求 `continue_with_new_budget=true` 和实际修正文本；新预算从服务端既定上限分配，客户端不可指定无限额度。恢复同一 run，202 返回 `{id,status:"queued",row_version,last_event_seq}`；旧问题/重复不同答案 409 QUESTION_ALREADY_CONSUMED，同幂等请求回放首次结果。

| 方法与路径 | 请求 | 响应及语义 |
| --- | --- | --- |
| POST /runs/{id}/cancel | `{}` + Idempotency-Key | 202 cancelling；已 cancelled 返回 200 cancelled；已 succeeded/failed 为 409 TERMINAL_STATE_CONFLICT |
| POST /runs/{id}/retry | `{}` + Idempotency-Key | 仅 failed 且允许重试，202 新运行；复制原输入/配置，重新跑图；原资料已删除或角色已停用为 409，需新建任务 |
| POST /runs/{id}/revisions | `{feedback,role_overrides?}` + Idempotency-Key | 仅原 team succeeded，202 新运行；保留原输入并追加反馈，使用当前有效模板/角色的新快照；原报告保持 published |

feedback 1～12000 字符。重试关系 relation_type=retry，修订=revision。single 角色输出的修订首期通过创建新的 single 任务完成，不伪装完整团队修订。

业务允许转换：queued→running；running→waiting_input/needs_attention/failed/succeeded；waiting_input/needs_attention→queued（有效回复）；非终态→cancelling→cancelled。failed/succeeded 不原地复活。控制器必须负责收敛没有活动 Worker 的取消任务。

## 6. 成果与下载

| 方法与路径 | 请求 | 成功响应 |
| --- | --- | --- |
| GET /artifacts | cursor/limit、run_id 可选 | 200 分页 `{id,run_id,status,version,filename,created_at,published_at}`，只显示自己的成果 |
| GET /artifacts/{id} | 无 | 200 元数据 + markdown、content_hash、source_refs、reviewed_versions、parent_artifact_id；安全预览仍由前端清洗 |
| GET /artifacts/{id}/download | 无 | 200 text/markdown; charset=utf-8，Content-Disposition 附件中文文件名，返回文件真实字节 |

下载允许自己的 published 和有效 draft（UI 清楚标草稿），writing/failed 为 409 ARTIFACT_NOT_READY，实际文件缺失为 410 ARTIFACT_FILE_MISSING 并记录交付异常。权限失败为 404；禁止由外部公开路径绕过 API。

## 7. SSE 事件

业务更新和事件同事务，SSE 从持久事件表读取，15 秒发送一次注释心跳。首期不另设消息总线，可短间隔轮询事件表。`id` 使用 `<run_uuid>:<seq>`；Last-Event-ID 优先于 after，必须属于当前 run。没有游标从 seq=0 重放；若将来做保留清理，游标过期 410，前端重新获取快照后订阅。

```text
id: 30000000-0000-4000-8000-000000000001:18
event: step.completed
data: {"schema_version":1,"type":"step.completed","run_id":"30000000-0000-4000-8000-000000000001","seq":18,"step_id":"50000000-0000-4000-8000-000000000001","occurred_at":"2026-09-12T08:02:00Z","payload":{"node_key":"technical","output_version":1,"summary":"技术方案已形成，等待审查"}}

```

| event | 必需 payload 字段 |
| --- | --- |
| run.status_changed | previous_status、status、row_version、reason? |
| step.started | node_key、attempt、input_revision |
| step.completed | node_key、output_version、summary |
| tool.completed | call_id、tool_name、ok、elapsed_ms、summary、error_code? |
| review.requested_changes | reviewed_versions、issues、rework_count |
| input.required | question_id、question_version、kind、questions |
| artifact.ready | artifact_id、status、version、filename、content_hash |
| run.failed | code、message、retryable |

统一 envelope 的 type 与 event 一致；`step_id` 不适用时为 null。客户端按 seq 去重，不依赖文本推断状态。先 GET snapshot，再订阅 after=snapshot.last_event_seq，补上两次请求之间的事件；运行到终态后服务端发完已提交事件可结束连接。连接建立和续存期间需检查会话，过期关闭，前端重新登录后按游标恢复。

## 8. 错误分类与重试

| HTTP / code | 场景 | 可重试规则 |
| --- | --- | --- |
| 401 SESSION_EXPIRED | 无有效身份 | 用户重新登录 |
| 403 CSRF_INVALID / SYSTEM_CONFIG_READ_ONLY | CSRF 不通过/修改系统配置 | 不自动重试 |
| 404 RESOURCE_NOT_FOUND | 不存在或不属于当前用户 | 不泄漏资源是否真实存在 |
| 409 VERSION_CONFLICT / IDEMPOTENCY_CONFLICT | 版本或同键正文不一致 | 拉新状态后由用户重新操作 |
| 409 DOCUMENT_NOT_READY / DOCUMENT_IN_USE | 资料未就绪/活动绑定 | 等待就绪或结束相关任务 |
| 413 FILE_TOO_LARGE / 415 UNSUPPORTED_MEDIA_TYPE | 文件拒绝 | 更换文件 |
| 422 INVALID_ROLE_INPUT / TOOL_NOT_ALLOWED | 契约或工具不合法 | 修正输入 |
| 429 CAPACITY_LIMITED | 请求/上传限流 | 遵循 Retry-After；执行槽已满时任务仍可 queued，不返回假失败 |
| 503 MODEL_NOT_CONFIGURED / SERVICE_UNAVAILABLE | 无模型配置/数据库不可用 | 配置完成或服务恢复后重试 |

运行中错误通过快照/SSE 返回，不把已发送 202 的请求改成 HTTP 500。模型 timeout/rate_limit/service_unavailable 可有限重试；权限/文件不可读/结构无效无盲目重试；预算耗尽 failed，审查上限 needs_attention。error.retryable 指用户是否能发起重试，不意味着后台无限重复。

## 9. 契约桌面样例

以下为静态走查，不是已执行 HTTP 测试。

| 路径 | 请求与预期记录 | 不变量检查 |
| --- | --- | --- |
| 正常 | login→upload D01→GET ready→POST runs K1→queued seq1→running→四节点→artifact published→succeeded→download | 用户/配置/来源/审查版本/文件 hash 每段有字段承接 |
| 补充 | 同 run running→question Q1 + checkpoint→waiting_input→responses K2→queued→Worker consume Q1→恢复→succeeded | Q1 只能消费一次，thread_id 不变 |
| 返工 | plan v1→review rework(1)→plan v2→review pass→writer | review 必须指向 v2；旧 v1 仍有轨迹 |
| 超限 | 初审失败→返工1→复审失败→返工2→复审失败→needs_attention + Q2 | 没有 writer 或 published artifact；继续必须新有限预算 |
| 断线 | snapshot seq10→断线期间 seq11～18→after10 | 读取持久事件补齐，重复事件按 seq 丢弃 |
| 取消竞争 | cancel 事务与发布事务竞争同 run 行 | 先合法提交的状态获胜；cancelled 不被迟到输出覆盖 |
| 崩溃 | 工具已写 A1，业务/图检查点尚未全部提交 | 稳定 operation_id 复用 A1，回执对账，不重复发布 |
