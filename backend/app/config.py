"""运行配置：数据库路径、JWT 密钥、令牌有效期。

不硬编码任何密钥：密钥优先取自环境变量 APP_SECRET_KEY，其次读取/生成
data/secret.key。环境变量 APP_DB_PATH / APP_DATA_DIR 可用于测试隔离。
"""
from __future__ import annotations

import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent          # backend/
SCHEMA_PATH = BASE_DIR / "sql" / "schema.sql"

JWT_ALG = "HS256"
TOKEN_TTL_SECONDS = int(os.environ.get("TOKEN_TTL_SECONDS", str(7 * 24 * 3600)))


def get_data_dir() -> Path:
    d = Path(os.environ.get("APP_DATA_DIR", str(BASE_DIR / "data")))
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_db_path() -> Path:
    p = Path(os.environ.get("APP_DB_PATH", str(get_data_dir() / "app.db")))
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def get_secret_key() -> str:
    env = os.environ.get("APP_SECRET_KEY")
    if env:
        return env
    key_path = get_data_dir() / "secret.key"
    if key_path.exists():
        value = key_path.read_text(encoding="utf-8").strip()
        if value:
            return value
    value = secrets.token_hex(32)
    key_path.write_text(value, encoding="utf-8")
    return value
