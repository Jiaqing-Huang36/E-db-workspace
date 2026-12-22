"""pytest 夹具：每个用例使用独立的临时 SQLite 库，并预置一个 admin。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# 测试专用口令（仅存在于测试夹具中，不用于生产）
ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "admin123"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("APP_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("APP_DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("APP_SECRET_KEY", "test-secret-key-not-for-production")

    from app import auth, db
    from app.main import app

    db.init_db()
    conn = db.get_conn()
    try:
        conn.execute(
            "INSERT INTO users (username, username_key, password_hash, role, token_version)"
            " VALUES (?, ?, ?, 'admin', 0)",
            (ADMIN_USERNAME, ADMIN_USERNAME, auth.hash_password(ADMIN_PASSWORD)),
        )
        conn.commit()
    finally:
        conn.close()

    with TestClient(app) as c:
        yield c


def bear(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}
