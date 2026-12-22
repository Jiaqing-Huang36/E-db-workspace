# 账号与数据模块 ER 图说明

对应《概要设计说明书 v1.6》§11.1 与图 11-1。

## 概念模型

| 实体 | 说明 |
|---|---|
| `users` | 用户表，账号隔离、凭证校验与角色区分 |
| `history` | 翻译历史表，历史检索、重播与统计 |
| `favorites` | 收藏表，用户收藏历史记录 |

## 联系（菱形）

| 联系 | 基数 | 含义 |
|---|---|---|
| 拥有 | `users` 1 : N `history` | 一个用户拥有多条翻译历史 |
| 收藏 | `users` 1 : N `favorites` | 一个用户创建多条收藏 |
| 被收藏 | `history` 1 : N `favorites` | 一条历史可被多次收藏（不同用户/同一用户唯一约束） |

## 绘制原则

- 采用 **Chen 记法**：矩形表示实体，菱形表示联系，联系两端标注 `1` / `N`。
- **外键由联系隐含，不画物理外键箭头**（如 `history.user_id → users.id` 不在图中另画箭头）。
- 物理表在“多”端显式保留外键列：`history.user_id`、`favorites.user_id`、`favorites.history_id`。
- 同一用户对同一历史只保留一条收藏：`UNIQUE(user_id, history_id)`。

## 源文件与导出图

| 文件 | 说明 |
|---|---|
| `docs/er.mmd` | Mermaid 源文件（`flowchart TD`，菱形联系） |
| `docs/er.png` / `docs/er.svg` | 由 `scripts/render_er.py`（matplotlib，离线）导出的图 |

重新生成导出图：

```bash
cd backend
python scripts/render_er.py
```
