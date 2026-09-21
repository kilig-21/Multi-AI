# CODI-70｜系统架构与技术决策 v1

日期：2026-09-12。需求依据：[requirements.md](requirements.md)。本文件冻结首期架构边界；依赖补丁版本在 CODI-71 实际安装验证后锁定。

## 1. 技术决策

| 决策 | v1 选择 | 原因、代价与替换边界 |
| --- | --- | --- |
| ADR-01 前端 | React、TypeScript、Vite（当前基础骨架）；Next.js（后续 Web 工作台） | 当前先验证 React 与 API 契约；后续迁移 Next.js 的路由、服务端渲染和部署能力；API 客户端与组件分离 |
| ADR-02 业务后端 | Python、FastAPI、Pydantic；SQLAlchemy + Alembic 管业务库 | HTTP、鉴权、类型契约与执行器分层；不在路由里写 Agent 循环 |
| ADR-03 Agent | LangGraph 管图、检查点及中断；统一 Agent 内核，模型适配器独立 | 有依赖节点顺序执行；LangChain 仅用于需要的模型/工具适配，不重复套两套内核 |
| ADR-04 存储 | PostgreSQL + pgvector；本地持久文件卷 | 一套数据库存业务、事件和向量；首期低并发便于运维。文件通过 Storage 接口可替换对象存储 |
| ADR-05 后台 | 独立 Python Worker；数据库任务队列、租约、心跳、fencing token | API 返回后继续运行；代价是自行实现可靠调度，故障测试为必做。首期不引入 Redis/Celery |
| ADR-06 检索 | 语义向量召回 + Unicode 文本关键词兜底；应用层倒数排名融合 | 初始各召回 20 条，融合取 5；相关性阈值在检索集上校准。关键词不能绕过授权过滤 |
| ADR-07 会话 | 同源 HttpOnly Cookie + 服务端 Session，CSRF token 保护写请求 | 支持 SSE 原生 Cookie；首期预置账号，无自注册、密码找回或外部 SSO |
| ADR-08 配置 | 角色、团队、图、模型配置均有版本；运行创建时深拷贝快照 | 编辑仅影响新运行；不把可变提示词引用留给运行中任务 |
| ADR-09 模型 | Provider 接口 + mock/real 两实现；供应商由服务端配置选择 | 供应商尚未知，不锁定品牌/价格；要求真实适配器支持工具请求和用量记录 |
| ADR-10 恢复 | PostgreSQL 持久 checkpointer；图状态与业务结果用执行凭据对账 | 不宣称两个存储操作是同一事务；模型调用可能重复，文件发布必须幂等 |

数据库领取使用短事务锁定符合条件的队列行并跳过已锁定行。PostgreSQL 官方说明 `SKIP LOCKED` 可用于队列类多消费者场景；不能把它当作所有业务查询的一致性方案。[PostgreSQL SELECT](https://www.postgresql.org/docs/current/sql-select.html)

## 2. 部署和职责

```mermaid
flowchart TD
    UI[React / Next.js 工作台] -->|同源 HTTP| API[FastAPI 业务服务]
    API -->|快照与 SSE| UI
    API --> DB[(PostgreSQL 业务与事件)]
    API --> FILE[受控持久文件卷]
    WORKER[独立 Worker] -->|领取与提交| DB
    WORKER --> GRAPH[LangGraph 四角色图]
    GRAPH --> AGENT[统一 Agent 工具循环]
    AGENT --> MODEL[模型适配器]
    AGENT --> TOOL[白名单工具服务]
    TOOL --> DB
    TOOL --> FILE
    GRAPH --> CP[(持久检查点 schema)]
```

首期同一主机运行 API、Worker、PostgreSQL 和前端反向代理；API 与 Worker 共享文件卷，浏览器不可直接访问文件目录。开发时前端代理 `/api` 到后端；生产按同源部署，Cookie 在 HTTPS 环境启用 Secure。禁止将文件根目录直接作为公开静态目录。

API 负责认证、参数校验、创建/控制任务、查询和授权下载。Worker 负责解析/索引任务以及 Agent 长任务。运行工具执行在 Worker 中，由服务端注入 owner_id、run_id 和授权资料集合。数据库保存业务事实；图检查点负责恢复位置；事件表负责可靠进度读取。SSE 断开仅关闭订阅，不取消运行。

## 3. 模型、工具与角色协议

`ModelAdapter.generate(messages, tool_schemas, output_schema, limits)` 返回以下联合结果之一：

- `tool_requests[{call_id,name,args}]`：进入工具校验和执行，结果按 call_id 回传。
- `final{structured_output,usage,provider_request_id}`：先校验角色输出，再记节点结果。
- `needs_input{questions}`：通过业务人工问题和图中断暂停。
- `error{code,retryable,provider_request_id}`：由统一错误策略处理。

配置中的 provider/model 是服务端可用模型别名，客户端不能上传任意 base_url 或密钥。模型文本不能自行设定业务状态，所有结果通过业务校验后才能推进。

工具固定为 `read_document(document_id,location?)`、`search_documents(query,document_ids?)`、`write_markdown(content,section_manifest,source_refs)`。返回统一 `{ok,data,error,elapsed_ms,operation_id}`，错误时 data=null；读写都校验上下文权限。用户和模型不能提供存储根目录、owner_id 或最终成果发布状态。

角色结果结构见需求文档；字段具体类型由 Pydantic 实现，遇到结构错误最多给模型一次修正机会，计入同一调用预算，仍无效则 `INVALID_MODEL_OUTPUT`。真实工具执行要独立日志，不从模型声称“读过文件”推断工具已经运行。

## 4. 图状态与路由

GraphState 固定字段：`schema_version, run_id, epoch, input_revision, requirements, technical_plan, review, source_refs, pending_question_id, artifact_ids, rework_count, total_rework_count, completed_step_keys, error`。大文件与完整工具结果使用 ID 引用；角色私有工作消息单独存 Message，不传完整历史给所有角色。

```mermaid
flowchart TD
    START[创建运行] --> REQUIRE[需求角色]
    REQUIRE -->|关键条件齐全| TECH[技术角色]
    REQUIRE -->|关键条件不足| WAIT[持久化问题并暂停]
    WAIT -->|用户有效回复| REQUIRE
    TECH --> REVIEW[审查角色]
    REVIEW -->|通过| WRITE[文档角色]
    REVIEW -->|返工且未超限| ROUTE{修复目标}
    ROUTE -->|需求问题| REQUIRE
    ROUTE -->|技术问题| TECH
    REVIEW -->|两轮后仍失败| ATTENTION[需人工处理]
    ATTENTION -->|明确修正与新预算| REQUIRE
    WRITE --> VERIFY[校验内容和文件]
    VERIFY --> DONE[发布成果并完成]
```

上图展示业务分支；所有节点还受统一错误、超时、取消和预算控制。审查初始不计返工，进入修复分支才加 1；需求变更使技术方案及审查失效，技术变更使审查失效。审查 `reviewed_versions` 必须等于当前上游版本，writer 只接受有效 pass。

人工暂停保存问题和检查点，恢复沿原 thread 进行。LangGraph 中断需要检查点，恢复时节点可能从头执行；故中断前只允许读取、幂等问题创建或有稳定 operation_id 的副作用。[LangGraph Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)

## 5. 业务任务与检查点映射

- 一个 TaskRun 对应一个 UUID `thread_id=run_id`，同一次人工补充仍使用该 thread。
- 图版本、角色版本、模型配置、输入附件版本在任务创建时冻结，GraphState 保存 `schema_version`。恢复时只加载与快照兼容的实现；不兼容则 needs_attention 并说明 `GRAPH_VERSION_UNAVAILABLE`。
- 失败后的用户重试创建新 run_id 和新 thread_id，`parent_run_id` 指回旧运行；首期重新执行整个图，不跨 thread 拷贝半成品检查点。自动 Worker 崩溃恢复才使用原 thread 的检查点。
- 已成功报告修订也使用新运行；parent_run_id、revision_root_id 与反馈记录保留报告历史。
- 持久化使用 PostgreSQL checkpointer；内存 checkpointer 仅允许测试，不作为重启恢复实现。[LangGraph Persistence](https://docs.langchain.com/oss/python/langgraph/persistence)

## 6. 调度、提交与恢复协议

### 6.1 创建与领取

创建事务锁定幂等键，校验 enabled 配置与 ready 资料，写入 TaskRun、快照、资料绑定、RunJob 和初始事件；成功提交后返回 202。未提交不对浏览器返回可执行 run_id。

Worker 短事务内锁定调度容量行，检查全局 2/用户 1 活动上限，再用 `FOR UPDATE SKIP LOCKED` 领取 RunJob，增加 fencing_token，设置 lease_owner、lease_until，释放事务后调用图。初始租约 90 秒，心跳 15 秒；长调用期间独立续约。人工等待、排队不占活动槽，取消处理中在释放前仍占槽。

只有 `lease_owner + fencing_token + 未过期租约` 均匹配，Worker 才可提交业务状态。不能在模型请求期间持有数据库行锁。

### 6.2 节点提交与双存储对账

1. 创建 StepRun，稳定执行键由 `run_id + epoch + node_key + input_revision + node_attempt` 组成。
2. 执行前查询该键是否已有成功输出，有则复用；无则运行 Agent，并将工具副作用按 operation_id 去重。
3. 短事务校验租约、取消标志和输入版本，写 StepRun 输出、状态、事件与执行回执；这是业务事实提交点。
4. 节点将同一回执返回图，由 checkpointer 保存包含该回执的状态。
5. 崩溃后若业务成功而检查点落后，重放节点复用回执，不重新写文件；若图已前进但业务投影落后，恢复器按回执补齐投影和去重事件。
6. 找不到有效回执或输入哈希不一致，不猜测成功；回退到可证实节点，不能安全重放时进入 needs_attention。

检查点保存也须经过租约校验与每个 run 的独占恢复门；封装 checkpointer 写入在短事务内验证相同 fencing_token，不能仅检查业务表而允许旧 Worker 写图状态。内置 checkpointer 不直接宣称支持业务 fencing，此适配器与故障测试属于 CODI-76/77 必做工作。

外部模型调用不保证恰好一次。进程在响应落库前崩溃可能再次调用，费用记为可能重复或未知；不得承诺消除第三方重复费用。

### 6.3 文件副作用

写工具先登记唯一 operation_id 和稳定存储键，再写同目录临时文件、校验 hash、原子替换目标，最后将 Artifact 标 draft。崩溃重试以 operation_id 找目标文件并验证 hash，匹配则复用；不匹配报冲突，不覆盖既有版本。

writer 生成后必须校验六章、引用、上游版本与关键结构化内容；校验不通过最多重新渲染一次，仍失败为 `REPORT_VALIDATION_FAILED`。校验通过再以单一业务事务将 Artifact=published、TaskRun=succeeded 并追加事件。取消已先提交则不可发布。孤立临时文件由清理任务按 operation 记录对账后删除，不按随意路径清理。

### 6.4 人工输入、取消和终态

人工回复接口在事务内消费当前 question_id，保存回答、恢复命令和 queued 状态。Worker 读取命令调用图恢复；崩溃重领通过 question_id 判断是否已应用，不重复推进。needs_attention 继续时 epoch+1，重置本区间的有限预算并保留 total_rework_count，不自动循环解锁。

取消 API 锁定运行，写 cancelling、cancel_requested_at 和事件；Worker 在模型调用前、工具副作用前、节点提交前检查。终态提交使用数据库状态版本比较，完成和取消按最先合法提交决定。queued/等待任务由控制扫描器直接收敛 cancelled；不可让它们等待没有执行者的回调。取消后迟到结果只记审计，不修改终态。

## 7. 鉴权、文件与数据边界

预置账号密码用 Argon2id 哈希。Session 保存随机令牌 hash，浏览器只存随机令牌 Cookie；登录轮换，退出失效，默认有效 24 小时。登录限速按 IP+账号。写请求要求同源 Origin 和 CSRF token；获取 token 需已登录。生产 HTTPS、Secure、HttpOnly、SameSite=Lax；开发仅 localhost 可关闭 Secure。

资源查询统一追加 owner_id；公开预设配置 `owner_id=null,visibility=system` 只读，用户编辑先克隆为自己的版本。运行和文件没有公开访问。模型工具不接受可更改所有者，授权文档集合由运行快照注入。用户上传数据永远低于平台指令权限。

文件类型按内容验证，禁止路径穿越、脚本执行和任意联网抓取。默认不渲染原始 HTML，链接协议白名单，远程图片不自动加载。原文件、正文、日志有明确归属。默认不自动删除业务历史；演示用户可删除文档，但活动任务引用的资料返回 409，避免运行中输入变更。删除资料立即撤出检索，历史仅显示来源元信息和“原文已删除”。

密钥只来自服务端环境/秘密存储；`.env.example` 仅占位，数据库快照和模型参数不含密钥；日志过滤令牌、Authorization、Cookie 和原始凭证。不保存内部思维链。真实调用将选中的资料发送到所配置供应商，界面应显示供应商/模型和运行模式。

## 8. 已知实现风险与放行边界

| 风险 | 必须落实的措施 | 验收任务 |
| --- | --- | --- |
| 自建数据库调度复杂 | 短事务、租约 fencing、心跳、容量行锁、恢复走查 | CODI-77 |
| 检查点/业务非同一事务 | 稳定回执与对账；checkpointer 写入也受租约保护 | CODI-76/77 |
| 模型不稳定 | schema、有限修正、预算、真实/模拟分开测试 | CODI-72/80 |
| 向量模型变化 | 文档索引保存模型/维度/版本，重建后切换 ready | CODI-74 |
| 课程约束尚未知 | 当前已选架构；新增硬约束按基线变更流程处理 | 负责人收敛 |

本阶段交付是确定的设计，不宣称队列、检查点或安全验证已经运行通过。
