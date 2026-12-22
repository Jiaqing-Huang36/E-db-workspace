# 账号与数据后端模块（M7 账号与历史 / M8 统计取数）

《基于手语生成技术的文本驱动数字人系统》概要设计说明书 v1.6 的「账号与数据」后端模块。
围绕 `users / history / favorites` 三张表实现认证、历史、收藏与统计取数接口，
并贯通「登录 → 翻译 → 历史可见 → 收藏 → 统计看板取数」端到端链路。

## 目录结构

```
backend/
├── app/
│   ├── main.py        # FastAPI 入口与路由、统一错误响应
│   ├── config.py      # 数据库路径、JWT 密钥、令牌有效期（不硬编码密钥）
│   ├── db.py          # get_conn() / init_db()（stdlib sqlite3）
│   ├── models.py      # User / HistoryItem / Favorite 与序列化
│   ├── auth.py        # bcrypt 哈希、JWT 令牌、注册/登录、鉴权依赖
│   ├── history.py     # 历史写入 / 分页 / 删除
│   ├── favorites.py   # 收藏新增 / 取消 / 分页
│   ├── stats.py       # 统计口径与轻量分词
│   └── plan_mock.py   # mock /api/plan（仅联调/测试用）
├── scripts/
│   ├── init_db.py        # 建库建表
│   ├── seed_admin.py     # 安全创建管理员（读环境变量或交互输入，不硬编码明文密码）
│   ├── render_er.py      # 渲染 ER 图 → docs/er.png、er.svg（matplotlib，离线）
│   └── export_openapi.py # 导出 docs/openapi.json
├── sql/schema.sql     # 三表建表 SQL（含约束/唯一索引）
├── tests/             # pytest 端到端与边界用例
├── docs/              # 接口文档、ER 图源文件与导出图、OpenAPI
├── requirements.txt
└── README.md
```

## 环境说明

设计约束要求 Python 3.10+ 与 FastAPI。本机 PATH 中的 `python` 为微软商店占位符（不可用），
请使用 Anaconda 环境解释器：

```bash
# 例：Anaconda base 环境（Python 3.13.5）
PY="D:/Anaconda3-2025.06/APP/python.exe"
```

该环境已预装 fastapi / uvicorn / pydantic / bcrypt / PyJWT / pytest / httpx / matplotlib。

## 快速开始

```bash
cd backend

# 1) 初始化数据库（data/app.db）
$PY scripts/init_db.py

# 2) 创建管理员（不硬编码明文密码；可用环境变量或交互输入）
ADMIN_USERNAME=admin ADMIN_PASSWORD='<你的口令>' $PY scripts/seed_admin.py
# 或交互式：
$PY scripts/seed_admin.py

# 3) 启动服务
$PY -m uvicorn app.main:app --host 0.0.0.0 --port 8000
# Swagger UI: http://127.0.0.1:8000/docs
```

## 测试

```bash
cd backend
$PY -m pytest tests/ -v
```

端到端验收链覆盖：注册 → 重复注册 409 → 登录 → `/api/plan` → `/api/history` 可见 →
收藏 → `/api/favorites` 可见 → 普通用户 `/api/stats` 403 → admin `/api/stats` 200 →
失败记录影响 `failure_rate`。测试记录见 `docs/测试记录.md`。

## 交付物

| 交付物 | 位置 |
|---|---|
| 建表 SQL | `sql/schema.sql` |
| 接口文档 | `docs/API.md` |
| OpenAPI | `docs/openapi.json` |
| ER 图源文件 | `docs/er.mmd` |
| ER 图导出图 | `docs/er.png`、`docs/er.svg` |
| ER 图说明 | `docs/ER.md` |
| 测试记录 | `docs/测试记录.md` |
| 变更说明 | 本文件「变更说明」 |

## 接口路径说明

沿用设计文档 §10.1 已定义路径；文档未定义路径在 `docs/API.md` 标注为「新增」：

- 文档已定义：`/api/register`、`/api/login`、`/api/history`、`/api/history/{id}`、`/api/stats`、`/api/plan`
- 本模块新增：`/api/auth/me`、`/api/favorites`、`/api/favorites/{history_id}`

## 范围边界

本模块只做账号与数据后端及统计看板取数。**不**实现：语义解析、词序映射、动作映射、
三维渲染、词库 CSV 维护、反向翻译、DeepSeek 调用。`POST /api/plan` 为 mock 实现，
仅用于端到端链路联调与测试。

## 变更说明

- 依据概要设计 v1.6 §11.2 建立 `users / history / favorites` 三表（含约束与唯一索引）。
- 新增认证（bcrypt 加盐哈希 + PyJWT 令牌，`token_version` 支持旧令牌失效）、
  历史自动落库与分页、收藏、统计取数接口。
- 新增概念 ER 图（Chen 记法，菱形联系、不画物理外键箭头）及其导出图。
- 新增端到端测试与测试记录。
- 接口路径沿用文档 §10.1；文档未定义的 `/api/auth/me`、`/api/favorites` 已标注为新增。
- 游客历史仅本机暂存、不写服务端；收藏仅登录用户可用；统计接口仅 admin 可访问。
