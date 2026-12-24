# 架构设计

> 版本：V1.0
> 编写：方与皓
> 状态：已定稿（与 main 分支代码一致）

## 1 架构目标

1. 在 4 人小团队、有限课时内完成可运行、可演示、可测试的系统。
2. 打通核心链路：资料上传 → 解析切分索引 → 检索 → 带引用的答案 → 检索不到时拒答。
3. 模块边界清晰，四个成员能各自在自己的模块里开发、互不阻塞。
4. 不引入外部服务依赖（数据库用 SQLite、HTTP 用标准库），保证在实验机上可离线运行。

## 2 架构关注点

| 关注点 | 来源 | 架构应对 |
| --- | --- | --- |
| 答案必须可溯源 | BR-11、BR-12 | 引用记录关联 `chunk_id` 与 `page_no`，答案返回 citations 列表 |
| 检索不到必须拒答，不得编造 | BR-13 | 检索结果按相关度阈值判定，低于阈值返回「已拒答」 |
| 权限必须在后端校验 | BR-01 | server 层统一校验 token 与会话角色，Service 层校验课程成员 |
| 关键操作可追溯 | BR-21 | `audit_logs` 记录操作人、角色、前后取值 |
| 数值参数可配置 | NFR-08 | `params` 表 + `config.get_param`，改参数即时生效 |
| 环境受限、网络不稳定 | 现实约束 | 只用 Python 标准库；可选 `pymupdf` 解析 PDF |

## 3 候选架构比较

| 方案 | 优点 | 缺点 | 结论 |
| --- | --- | --- | --- |
| 简单单体（无分层） | 上手快 | 模块耦合，四个人无法并行改代码 | 不选 |
| **模块化单体（按模块分目录 + 分层）** | 边界清晰、可并行、易写单元测试 | 需要提前约定接口 | **选用** |
| 微服务 | 独立部署 | 4 人课程项目运维与联调成本过高 | 不选 |

## 4 最终架构选择

- 语言与运行时：Python 3.10+，仅标准库（PDF 解析可选依赖 `pymupdf`）
- HTTP 服务：`http.server.ThreadingHTTPServer`，`src/server.py`
- 数据存储：SQLite 单文件 `data/app.db`，`src/common/db.py`
- 前端：单文件 `src/web/index.html`（原生 HTML/CSS/JS，无构建步骤）
- 检索：关键词命中率 + TF-IDF 余弦相似度，混合打分

## 5 模块划分

| 模块 | 目录 | 负责人 | 职责 |
| --- | --- | --- | --- |
| M0 公共层 | `src/common/` | 应雨挺 | 数据库表结构、默认参数、分词工具 |
| M1 知识库 | `src/kb/` | 应雨挺 | 课程与资料管理、解析（txt/md/docx/pdf）、切分、建立索引 |
| M2 检索 | `src/retrieval/` | 方与皓 | 关键词打分、TF-IDF 余弦、混合排序、命中词与最低分过滤 |
| M3 问答 | `src/qa/` | 周俊楠 | 阈值判定、生成/低置信/拒答、引用构造、答案截断 |
| M4 治理 | `src/governance/` | 杨子涵 | 账号与角色、参数配置、操作日志、统计与反馈 |
| 集成 | `src/server.py`、`src/seed.py`、`src/web/` | 应雨挺 | JSON 接口、演示数据、页面 |

## 6 分层规则

| 层 | 位置 | 规则 |
| --- | --- | --- |
| 接口层 | `src/server.py` | 只做请求解析、登录态校验、调用服务层、返回统一 JSON；不写业务规则 |
| 业务层 | `kb.service`、`qa.pipeline`、`governance.*`、`retrieval.ranker` | 业务规则、状态流转、权限判断 |
| 数据层 | `src/common/db.py` | 只负责建表与连接，不写业务判断 |

## 7 数据模型

共 12 张表（见 `src/common/db.py` 的 `SCHEMA`）：

- 基础：`users`、`courses`、`course_members`
- 知识库：`materials`、`chunks`、`chunk_terms`
- 问答：`conversations`、`qa_records`、`citations`、`feedbacks`
- 治理：`params`、`audit_logs`

关键关系：课程 1—N 资料，资料 1—N 资料块，资料块 1—N 引用，一次问答 1—N 引用。

## 8 权限与安全设计

- 登录后发放随机 token（`SESSIONS` 内存表，请求头 `X-Token` 携带）。
- 角色：`student` / `teacher` / `assistant` / `admin`。
- 接口级：`Handler._require(roles)` 统一校验角色，越权返回 403。
- 业务级：`pipeline.ask` 校验课程成员与知识库启用状态。
- 参数配置只有 `admin` 可写；日志只有 `admin` 可查。

## 9 状态流转设计

- 资料状态：`待解析 → 解析中 → 已解析 → 已索引`；失败时 `解析失败`（对应 SRS 7.1 SM-01）。
- 问答状态：`已提交 → 检索完成 → 已生成 / 已拒答`；生成异常时 `降级`（对应 SRS 7.2 SM-02）。
- 状态变更集中在服务层完成，接口层不直接改状态字段。

## 10 接口与错误处理规范

- 返回统一结构：`{ "code": 0, "message": "ok", "data": ... }`。
- 失败时 `code` 使用 HTTP 状态：`400` 业务/参数拒绝、`401` 未登录、`403` 越权、`404` 不存在、`500` 未预期。
- 接口清单与错误码见 `docs/api.md`。

## 11 可测试性设计

- 每个模块独立测试，`python -m unittest discover -s tests` 一次跑完 27 个用例。
- 测试使用 SQLite 内存库（`connect(":memory:")`），不依赖外部服务与文件。
- `pipeline.ask` 的 `retriever` 参数可注入替身，问答测试不依赖检索实现。
- PDF 用例在缺少 `pymupdf` 时自动跳过（`skipUnless`）。

## 12 AI Coding 架构约束

与 `AGENTS.md` 保持一致：

1. Controller 只收发，不写业务逻辑；Service 管业务规则与权限；Repository 管数据访问。
2. 接口统一返回 `code / message / data`。
3. 权限必须在后端校验，前端隐藏按钮不作为权限依据。
4. 不修改与当前任务无关的文件；不引入未经确认的新依赖。
5. AI 生成的代码必须配套测试。
