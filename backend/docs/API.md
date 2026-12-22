# 账号与数据后端接口文档

模块职责：围绕 `users / history / favorites` 三张表，提供认证、历史、收藏与统计取数接口，贯通「登录 → 翻译 → 历史可见 → 收藏 → 统计看板取数」链路。

依据：《概要设计说明书 v1.6》§4.1、§5.3、§10.1、§11.2。

## 路径约定

严格沿用设计文档 §10.1 已定义路径；文档未定义的路径在本模块新增，并在下表以「**新增**」标注，实现时未臆造其它路径。

| 方法 | 路径 | 说明 | 文档状态 |
|---|---|---|---|
| POST | `/api/register` | 注册 | 文档路径 |
| POST | `/api/login` | 登录 | 文档路径 |
| GET | `/api/auth/me` | 当前登录用户信息 | **新增**（文档未定义） |
| GET | `/api/history` | 分页查询本人历史 | 文档路径 |
| DELETE | `/api/history/{history_id}` | 删除本人历史 | 文档路径 |
| POST | `/api/favorites` | 收藏本人历史 | **新增**（文档未定义） |
| DELETE | `/api/favorites/{history_id}` | 取消收藏 | **新增**（文档未定义） |
| GET | `/api/favorites` | 分页查询本人收藏 | **新增**（文档未定义） |
| GET | `/api/stats` | 统计看板取数（仅管理员） | 文档路径 |
| POST | `/api/plan` | **mock 翻译**（联调用，真实翻译不属本模块） | 文档路径 |

> 完整机器可读规范见 `docs/openapi.json`（启动服务后亦可在 `/docs` 查看 Swagger UI）。

## 通用约定

- 所有响应均为 JSON；字符编码 UTF-8。
- 除 `/api/register`、`/api/login`、`/api/plan` 外，接口需携带请求头：`Authorization: Bearer <token>`（token 由 `/api/login` 返回）。
- 分页参数：`page` 默认 `1`（≥1），`page_size` 默认 `20`（1–100，超出返回 422）。分页响应统一为 `{"items": [...], "total": <int>, "page": <int>, "page_size": <int>}`。
- 统一错误响应：`{"error": "<CODE>", "detail": <说明>}`，配合 HTTP 状态码：

| 状态码 | `error` | 触发场景 |
|---|---|---|
| 400 | `BAD_REQUEST` | `/api/plan` 空文本等 |
| 401 | `UNAUTHORIZED` | 未登录、令牌缺失/无效/过期、用户名或密码错误 |
| 403 | `FORBIDDEN` | 普通用户访问管理员接口 |
| 404 | `NOT_FOUND` | 历史/收藏不存在或非本人 |
| 409 | `CONFLICT` | 注册时用户名重复 |
| 422 | `VALIDATION_ERROR` | 参数校验失败（字段长度、分页越界等） |

- 角色：`users.role` 只区分 `user` 与 `admin`。游客（未登录）可用翻译与播放，历史仅本机暂存、服务端不落库、无收藏权限；注册用户可跨设备同步历史并收藏；管理员可访问统计看板。
- 口令：注册与登录均以明文提交（实际部署需 HTTPS），服务端使用 bcrypt 加盐哈希存储，绝不存明文、绝不返回 `password_hash`。
- 令牌：PyJWT 签发，`sub`=用户编号、`tv`=token_version、`exp`=过期时间；服务端比对 `users.token_version`，改密/退出后旧令牌失效。

---

## 1. 认证接口

### 1.1 POST /api/register（注册）

- 权限：公开。
- 请求体：

```json
{ "username": "alice", "password": "password123" }
```

| 字段 | 类型 | 约束 |
|---|---|---|
| username | string | 3–20 字符；唯一（不区分大小写查重，基于 `username_key`） |
| password | string | 6–72 字节 |

- 成功 200：

```json
{ "id": 1, "username": "alice", "role": "user", "created_at": "2026-12-22 10:00:00" }
```

- 错误：重复用户名（含大小写不同）→ 409 `CONFLICT`；字段不合法 → 422 `VALIDATION_ERROR`。
- 响应不含 `password_hash` / `username_key`。

### 1.2 POST /api/login（登录）

- 权限：公开。
- 请求体：`{ "username": "alice", "password": "password123" }`（用户名不区分大小写）。
- 成功 200：

```json
{
  "token": "<jwt>",
  "token_type": "bearer",
  "user": { "id": 1, "username": "alice", "role": "user", "created_at": "..." }
}
```

- 错误：用户名或密码错误 → 401 `UNAUTHORIZED`。

### 1.3 GET /api/auth/me（当前用户信息，新增）

- 权限：登录。
- 成功 200：`{ "id": 1, "username": "alice", "role": "user", "created_at": "..." }`
- 错误：未登录/令牌无效 → 401。

---

## 2. 历史接口

### 2.1 GET /api/history（分页查询本人历史）

- 权限：登录（游客 401）。
- 查询参数：`page`（默认 1）、`page_size`（默认 20，1–100）。
- 排序：`created_at` 倒序（同秒以 `id` 倒序稳定）。
- 成功 200：

```json
{
  "items": [
    {
      "id": 10,
      "user_id": 1,
      "source_text": "你好世界",
      "gloss_seq": ["你", "好", "世", "界"],
      "sigml": "<sigml><!-- mock gloss: 你 好 世 界 --></sigml>",
      "avatar": "luna",
      "direction": "forward",
      "status": "success",
      "error_code": null,
      "created_at": "2026-12-22 10:01:00"
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20
}
```

- 说明：翻译成功自动写入 `status=success`；失败也写入 `status=failed` 并带 `error_code`（如 `EMPTY_INPUT`）供失败率统计。游客翻译不写服务端历史。

### 2.2 DELETE /api/history/{history_id}（删除本人历史）

- 权限：登录。
- 成功 200：`{ "status": "ok" }`；物理删除，并级联删除该历史对应的收藏。
- 错误：记录不存在或非本人 → 404。

---

## 3. 收藏接口（文档未定义，新增）

权限：仅登录用户（user / admin）；游客访问返回 401。普通用户只能操作自己的收藏。

### 3.1 POST /api/favorites（收藏）

- 请求体：`{ "history_id": 10 }`
- 规则：只能收藏属于本人的历史记录；同一用户对同一历史唯一收藏。
- **重复收藏为幂等**：已收藏时直接返回已有收藏对象，状态码仍为 200（不返回冲突）。
- 成功 200：

```json
{ "id": 3, "user_id": 1, "history_id": 10, "created_at": "2026-12-22 10:02:00" }
```

- 错误：历史不存在或非本人 → 404。

### 3.2 DELETE /api/favorites/{history_id}（取消收藏）

- 成功 200：`{ "status": "ok" }`；未收藏该历史 → 404。

### 3.3 GET /api/favorites（分页查询本人收藏）

- 查询参数：`page`、`page_size`（同上）。
- 成功 200：`items` 每项嵌套 `history` 对象，按收藏时间倒序。

```json
{
  "items": [
    {
      "id": 3,
      "history_id": 10,
      "created_at": "2026-12-22 10:02:00",
      "history": { "id": 10, "source_text": "你好世界", "status": "success", "...": "..." }
    }
  ],
  "total": 1, "page": 1, "page_size": 20
}
```

---

## 4. 统计接口

### 4.1 GET /api/stats（统计看板取数）

- 权限：**仅 admin**。游客（未登录）→ 401；普通用户 → 403。
- 成功 200：

```json
{
  "translation_count": 2,
  "failed_count": 1,
  "failure_rate": 0.5,
  "top_words": [ { "word": "你", "count": 1 } ]
}
```

- **统计口径**（全站聚合，供数据看板取数）：
  - `translation_count`：`history` 表历史总记录数（含 success 与 failed）。
  - `failed_count`：`status='failed'` 的记录数。
  - `failure_rate`：`failed_count / translation_count`，`translation_count = 0` 时返回 `0`（保留 4 位小数）。
  - `top_words`：仅取 `status='success'` 的 `source_text` 分词统计，按词频降序取前 10，返回 `{word, count}`。
- **分词方式（轻量、无新增重依赖）**：中文按单字、英文/数字按单词提取，忽略标点与空白；词频相同按词字典序排序。未引入 jieba 等分词库。

---

## 5. 翻译接口（mock）

### 5.1 POST /api/plan（mock，联调用）

> **声明**：真实的语义解析 / 词序映射 / 动作映射 / DeepSeek 调用不属于本模块范围。此处仅按文档 §10.1 的请求与返回形状提供 **mock** 实现，用于端到端链路联调与测试。

- 权限：公开；携带有效令牌时视为登录用户，自动写 `history`。
- 请求体：

```json
{ "text": "你好世界", "language": "zh", "sign_language": "bsl", "reviewed_only": false }
```

- 成功 200：

```json
{
  "final": "你 好 世 界",
  "per_token_review": [ { "token": "你", "in_lexicon": true, "reviewed": true, "fallback": false } ],
  "language": "zh",
  "sign_language": "bsl"
}
```

- 行为：
  - 文本非空：返回占位 gloss 序列；登录用户写入 `history`（`status=success`，缓存 `gloss_seq` / `sigml`）；游客不写服务端历史。
  - 文本为空：返回 400 `BAD_REQUEST`；登录用户写入 `history`（`status=failed`，`error_code=EMPTY_INPUT`）供失败率统计。
