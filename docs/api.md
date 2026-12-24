# 接口文档

> 版本：V1.0
> 编写：周俊楠
> 状态：已定稿（与 `src/server.py` 一致）

## 1 约定

- 基础地址：`http://127.0.0.1:8000`
- 请求体与响应均为 JSON（UTF-8）
- 除登录外，所有接口需在请求头携带：`X-Token: <登录返回的 token>`
- 统一响应格式：

```json
{ "code": 0, "message": "ok", "data": {} }
```

- 失败时 `code` 取 HTTP 状态码（400 / 401 / 403 / 404），`message` 为可读原因，`data` 为 `null`
- 所有接口在服务端完成登录校验与角色校验（`AGENTS.md` 规则 6、BR-01）

## 2 接口清单

| 编号 | 方法 | 路径 | 说明 | 权限 | 关联需求 |
| --- | --- | --- | --- | --- | --- |
| API-01 | GET | `/` | 返回单页前端 `web/index.html` | 公开 | FR-01 |
| API-02 | POST | `/api/login` | 账号密码登录，返回 token 与用户信息 | 公开 | FR-01 |
| API-03 | POST | `/api/logout` | 使当前 token 失效 | 已登录 | FR-01 |
| API-04 | GET | `/api/me` | 返回当前登录用户 | 已登录 | FR-01 |
| API-05 | GET | `/api/courses` | 当前用户可见的课程列表 | 已登录 | FR-02 |
| API-06 | POST | `/api/ask` | 提问并返回答案与引用 | 已登录、课程成员 | FR-05、FR-06、FR-07 |
| API-07 | GET | `/api/history?course_id=` | 本人历史问答（含引用） | 已登录 | FR-08 |
| API-08 | GET | `/api/conversations` | 本人会话列表 | 已登录 | FR-08 |
| API-09 | GET | `/api/conversations/{id}` | 某个会话的全部消息 | 已登录、本人会话 | FR-08 |
| API-10 | POST | `/api/feedback` | 对答案提交反馈 | 已登录 | FR-08 |
| API-11 | GET | `/api/stats?course_id=` | 教师端统计：总数、拒答、未命中、反馈、近 7 天 | 教师 / 管理员 | FR-09 |
| API-12 | GET | `/api/params` | 读取全部参数 | 已登录 | FR-10 |
| API-13 | POST | `/api/params` | 修改参数（校验范围 + 写日志） | 管理员 | FR-10 |
| API-14 | GET | `/api/logs` | 查询操作日志（最近 60 条） | 管理员 | FR-10 |

## 3 主要接口示例

### 3.1 POST /api/login

请求：

```json
{ "username": "student1", "password": "123456" }
```

响应（成功）：

```json
{
  "code": 0, "message": "ok",
  "data": {
    "token": "a1b2c3...",
    "user": { "id": 2, "username": "student1", "role": "student", "display_name": "学生甲" }
  }
}
```

失败：`401`，`message` 为「用户名或密码错误」。

### 3.2 POST /api/ask

请求：

```json
{ "course_id": 1, "question": "梯度消失怎么缓解？", "conversation_id": 3 }
```

（`conversation_id` 可省略；省略时新建一个会话，返回的 `conversation_id` 可用于后续追问。）

响应（已生成）：

```json
{
  "code": 0, "message": "ok",
  "data": {
    "qa_id": 12,
    "status": "已生成",
    "answer": "根据课程资料：\n《第01讲-梯度消失与激活函数.md》第1页：……",
    "citations": [
      { "seq": 1, "chunk_id": 1, "material_name": "第01讲-梯度消失与激活函数.md",
        "page_no": 1, "excerpt": "……" }
    ],
    "best_score": 0.4979,
    "reason": "ok",
    "conversation_id": 3
  }
}
```

响应（拒答）：

```json
{
  "code": 0, "message": "ok",
  "data": {
    "qa_id": 13, "status": "已拒答",
    "answer": "课程资料中未找到相关依据。建议：更换问法、确认课程范围，或联系教师补充资料。",
    "citations": [], "best_score": 0.0, "reason": "no_hit", "conversation_id": 4
  }
}
```

`reason` 取值：`ok`（高于阈值）、`low_confidence`（低于阈值但检索到内容）、`no_hit`（无检索结果）。

业务拒绝（400）：非课程成员、知识库未启用、提问为空或超长、达到每日上限。

### 3.3 GET /api/stats

响应 `data` 主要字段：

| 字段 | 含义 |
| --- | --- |
| `total` | 本课程提问总数 |
| `refused` | 其中「已拒答」数 |
| `unanswered` | 未命中问题清单（id、question、created_at） |
| `feedback` | 反馈分布（key 为反馈类型，value 为次数） |
| `daily` | 近 7 天每日 `{date, total, refused}` |

### 3.4 POST /api/params

请求：

```json
{ "key": "relevance_threshold", "value": "0.30" }
```

响应：成功返回 `{"saved": true}`；超出范围返回 `400`，`message` 为「取值超出范围：允许 0.0 ~ 1.0」。

修改成功会写一条 `audit_logs`：`action = 参数变更`，`before_val` / `after_val` 记录前后值。

## 4 错误码

| code | 含义 | 触发场景 | 返回提示 |
| --- | --- | --- | --- |
| 400 | 请求或业务校验不通过 | 参数越界、提问为空、非课程成员、知识库未启用、反馈类型非法 | 具体原因说明 |
| 401 | 未登录或会话失效 | 缺少 / 无效的 `X-Token`；密码错误 | 「未登录或会话已过期」/「用户名或密码错误」 |
| 403 | 越权 | 非管理员改参数或查日志、学生查教师统计 | 「无权执行该操作」 |
| 404 | 资源不存在 | 路径不存在、会话不存在或不属于本人 | 「接口不存在」/「会话不存在」 |
| 500 | 服务器内部错误 | 未预期异常 | 不暴露堆栈（NFR 要求） |
