"""SQLite 连接管理与建表（M8 db.py）。

使用标准库 sqlite3（与概要设计 §9.1 db.py 的 get_conn()/init_db() 一致）。
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from . import config


def get_conn() -> sqlite3.Connection:
    """新建连接，开启外键约束，返回可按列名取值的 Row。"""
    conn = sqlite3.connect(str(config.get_db_path()), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(schema_path: Path | None = None) -> None:
    """执行建表脚本（幂等，IF NOT EXISTS）。"""
    schema = (schema_path or config.SCHEMA_PATH).read_text(encoding="utf-8")
    conn = get_conn()
    try:
        conn.executescript(schema)
        conn.commit()
    finally:
        conn.close()
