"""收藏（M7 history.py 收藏维护）：新增、取消、分页列表。

- 仅登录用户（user / admin）可操作。
- 只能收藏自己的历史记录；同一用户对同一历史唯一收藏（重复收藏幂等）。
"""
from __future__ import annotations

from fastapi import HTTPException

from . import db
from .models import Favorite, HistoryItem


def add(user_id: int, history_id: int) -> Favorite:
    """收藏本人历史；已存在则直接返回已有收藏（幂等）。"""
    conn = db.get_conn()
    try:
        hist = conn.execute(
            "SELECT id, user_id FROM history WHERE id = ?", (history_id,)
        ).fetchone()
        if hist is None or hist["user_id"] != user_id:
            raise HTTPException(status_code=404, detail="历史记录不存在")

        existing = conn.execute(
            "SELECT * FROM favorites WHERE user_id = ? AND history_id = ?",
            (user_id, history_id),
        ).fetchone()
        if existing is not None:
            return Favorite.from_row(existing)

        cur = conn.execute(
            "INSERT INTO favorites (user_id, history_id) VALUES (?, ?)",
            (user_id, history_id),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM favorites WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
        return Favorite.from_row(row)
    finally:
        conn.close()


def remove(user_id: int, history_id: int) -> bool:
    """取消本人收藏；不存在返回 False。"""
    conn = db.get_conn()
    try:
        row = conn.execute(
            "SELECT id FROM favorites WHERE user_id = ? AND history_id = ?",
            (user_id, history_id),
        ).fetchone()
        if row is None:
            return False
        conn.execute("DELETE FROM favorites WHERE id = ?", (row["id"],))
        conn.commit()
        return True
    finally:
        conn.close()


def list_by_user(
    user_id: int, page: int = 1, page_size: int = 20
) -> tuple[list[dict], int]:
    """返回 (收藏列表项, 总数)，每项含嵌套的 history 对象，按收藏时间倒序。"""
    offset = (page - 1) * page_size
    conn = db.get_conn()
    try:
        total = conn.execute(
            "SELECT COUNT(*) AS c FROM favorites WHERE user_id = ?", (user_id,)
        ).fetchone()["c"]
        rows = conn.execute(
            "SELECT f.id AS fav_id, f.history_id AS fav_history_id,"
            " f.created_at AS fav_created_at, h.*"
            " FROM favorites f JOIN history h ON h.id = f.history_id"
            " WHERE f.user_id = ?"
            " ORDER BY f.created_at DESC, f.id DESC LIMIT ? OFFSET ?",
            (user_id, page_size, offset),
        ).fetchall()
        items = [
            {
                "id": row["fav_id"],
                "history_id": row["fav_history_id"],
                "created_at": row["fav_created_at"],
                "history": HistoryItem.from_row(row).to_dict(),
            }
            for row in rows
        ]
        return items, total
    finally:
        conn.close()
