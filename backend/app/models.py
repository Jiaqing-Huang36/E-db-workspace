"""数据模型与序列化（M8 models.py）。

字段与概要设计 §11.2 三张表一一对应。
User 序列化绝不包含 password_hash / username_key。
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from typing import Any, Optional


@dataclass
class User:
    id: int
    username: str
    role: str
    created_at: str
    token_version: int = 0

    def to_public_dict(self) -> dict:
        """对外的用户信息：不含 password_hash、username_key。"""
        return {
            "id": self.id,
            "username": self.username,
            "role": self.role,
            "created_at": self.created_at,
        }


@dataclass
class HistoryItem:
    id: int
    user_id: Optional[int]
    source_text: str
    gloss_seq: Any
    sigml: Optional[str]
    avatar: Optional[str]
    direction: str
    status: str
    error_code: Optional[str]
    created_at: str

    @classmethod
    def from_row(cls, row) -> "HistoryItem":
        raw = row["gloss_seq"]
        gloss: Any = None
        if raw not in (None, ""):
            try:
                gloss = json.loads(raw)
            except (ValueError, TypeError):
                gloss = raw
        return cls(
            id=row["id"],
            user_id=row["user_id"],
            source_text=row["source_text"],
            gloss_seq=gloss,
            sigml=row["sigml"],
            avatar=row["avatar"],
            direction=row["direction"],
            status=row["status"],
            error_code=row["error_code"],
            created_at=row["created_at"],
        )

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Favorite:
    id: int
    user_id: int
    history_id: int
    created_at: str

    @classmethod
    def from_row(cls, row) -> "Favorite":
        return cls(
            id=row["id"],
            user_id=row["user_id"],
            history_id=row["history_id"],
            created_at=row["created_at"],
        )

    def to_dict(self) -> dict:
        return asdict(self)
