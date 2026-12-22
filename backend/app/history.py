"""翻译历史（M7 history.py）：写入、按时间倒序分页检索、删除。

仅登录用户的历史落服务端；游客历史由前端本机暂存，不写入本表。
"""
from __future__ import annotations

import json
from typing import Any, Optional

from . import db
from .models import HistoryItem


def save(
    user_id: Optional[int],
    source_text: str,
    gloss_seq: Any = None,
    sigml: Optional[str] = None,
    avatar: Optional[str] = "luna",
    direction: str = "forward",
    status: str = "success",
    error_code: Optional[str] = None,
) -> HistoryItem:
    if isinstance(gloss_seq, (list, dict)):
        gloss_json: Optional[str] = json.dumps(gloss_seq, ensure_ascii=False)
    else:
        gloss_json = gloss_seq

    conn = db.get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO history"
            " (user_id, source_text, gloss_seq, sigml, avatar, direction, status, error_code)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (user_id, source_text, gloss_json, sigml, avatar, direction, status, error_code),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM history WHERE id = ?", (cur.lastrowid,)).fetchone()
        return HistoryItem.from_row(row)
    finally:
        conn.close()


def list_by_user(
    user_id: int, page: int = 1, page_size: int = 20
) -> tuple[list[HistoryItem], int]:
    """返回 (当前页记录, 总数)，按 created_at 倒序（同秒用 id 倒序保证稳定）。"""
    offset = (page - 1) * page_size
    conn = db.get_conn()
    try:
        total = conn.execute(
            "SELECT COUNT(*) AS c FROM history WHERE user_id = ?", (user_id,)
        ).fetchone()["c"]
        rows = conn.execute(
            "SELECT * FROM history WHERE user_id = ?"
            " ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?",
            (user_id, page_size, offset),
        ).fetchall()
        return [HistoryItem.from_row(r) for r in rows], total
    finally:
        conn.close()


def delete(user_id: int, history_id: int) -> bool:
    """物理删除且仅限本人记录；不存在或非本人返回 False。"""
    conn = db.get_conn()
    try:
        row = conn.execute(
            "SELECT id FROM history WHERE id = ? AND user_id = ?", (history_id, user_id)
        ).fetchone()
        if row is None:
            return False
        conn.execute("DELETE FROM history WHERE id = ? AND user_id = ?", (history_id, user_id))
        conn.commit()
        return True
    finally:
        conn.close()
