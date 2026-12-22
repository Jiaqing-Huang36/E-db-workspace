"""端到端验收链 + 权限/边界用例。

核心验收线：
注册 -> 重复注册 409 -> 登录 -> /api/plan 翻译 -> /api/history 可见
-> 收藏 -> /api/favorites 可见 -> 普通用户统计 403 -> admin 统计 200
-> 失败记录影响 failure_rate。
"""
from __future__ import annotations

from conftest import ADMIN_PASSWORD, ADMIN_USERNAME, bear


def _register_and_login(client, username, password="password123"):
    r = client.post("/api/register", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    r = client.post("/api/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["token"], r.json()["user"]


def _admin_headers(client):
    r = client.post(
        "/api/login", json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD}
    )
    assert r.status_code == 200, r.text
    return bear(r.json()["token"])


def test_e2e_chain(client):
    # 1. 注册
    r = client.post("/api/register", json={"username": "Alice", "password": "password123"})
    assert r.status_code == 200
    body = r.json()
    assert body["username"] == "Alice" and body["role"] == "user"
    assert "password_hash" not in body and "username_key" not in body

    # 2. 重复注册（大小写不敏感）-> 409
    r = client.post("/api/register", json={"username": "alice", "password": "password123"})
    assert r.status_code == 409
    assert r.json()["error"] == "CONFLICT"

    # 3. 登录
    r = client.post("/api/login", json={"username": "alice", "password": "password123"})
    assert r.status_code == 200
    token = r.json()["token"]
    headers = bear(token)
    assert r.json()["user"]["role"] == "user"

    # 当前用户信息（新增路径）
    r = client.get("/api/auth/me", headers=headers)
    assert r.status_code == 200
    assert r.json()["username"] == "Alice"

    # 4. 翻译（mock /api/plan）-> 自动写 history
    r = client.post(
        "/api/plan",
        headers=headers,
        json={"text": "你好世界", "language": "zh", "sign_language": "bsl"},
    )
    assert r.status_code == 200
    assert "final" in r.json() and "per_token_review" in r.json()

    # 5. 历史里可见
    r = client.get("/api/history", headers=headers)
    assert r.status_code == 200
    data = r.json()
    assert data["total"] == 1
    assert data["page"] == 1 and data["page_size"] == 20
    item = data["items"][0]
    assert item["source_text"] == "你好世界" and item["status"] == "success"
    history_id = item["id"]

    # 6. 收藏（重复收藏幂等）
    r = client.post("/api/favorites", headers=headers, json={"history_id": history_id})
    assert r.status_code == 200
    fav_id = r.json()["id"]
    r2 = client.post("/api/favorites", headers=headers, json={"history_id": history_id})
    assert r2.status_code == 200 and r2.json()["id"] == fav_id

    # 7. 收藏列表可见
    r = client.get("/api/favorites", headers=headers)
    assert r.status_code == 200
    assert r.json()["total"] == 1
    fav = r.json()["items"][0]
    assert fav["history_id"] == history_id
    assert fav["history"]["source_text"] == "你好世界"

    # 8. 普通用户访问统计 -> 403；游客 -> 401
    assert client.get("/api/stats", headers=headers).status_code == 403
    assert client.get("/api/history").status_code == 401
    assert client.get("/api/favorites").status_code == 401
    assert client.get("/api/stats").status_code == 401

    # 9. admin 访问统计 -> 200
    admin_headers = _admin_headers(client)
    r = client.get("/api/stats", headers=admin_headers)
    assert r.status_code == 200
    s = r.json()
    assert s["translation_count"] == 1
    assert s["failure_rate"] == 0
    assert {"word": "你", "count": 1} in s["top_words"]

    # 10. 失败记录影响 failure_rate
    r = client.post("/api/plan", headers=headers, json={"text": "   "})
    assert r.status_code == 400
    assert r.json()["error"] == "BAD_REQUEST"

    r = client.get("/api/history", headers=headers)
    assert r.json()["total"] == 2
    assert any(
        it["status"] == "failed" and it["error_code"] == "EMPTY_INPUT"
        for it in r.json()["items"]
    )

    r = client.get("/api/stats", headers=admin_headers)
    s = r.json()
    assert s["translation_count"] == 2
    assert s["failed_count"] == 1
    assert s["failure_rate"] == 0.5


def test_guest_plan_not_persisted(client):
    r = client.post("/api/plan", json={"text": "游客翻译"})
    assert r.status_code == 200
    admin_headers = _admin_headers(client)
    s = client.get("/api/stats", headers=admin_headers).json()
    assert s["translation_count"] == 0


def test_validation_errors(client):
    # 用户名过短 -> 422
    r = client.post("/api/register", json={"username": "ab", "password": "password123"})
    assert r.status_code == 422
    assert r.json()["error"] == "VALIDATION_ERROR"
    # 口令过短 -> 422
    r = client.post("/api/register", json={"username": "bobby", "password": "123"})
    assert r.status_code == 422
    # page_size 超过上限 -> 422
    token, _ = _register_and_login(client, "carol")
    r = client.get("/api/history?page_size=101", headers=bear(token))
    assert r.status_code == 422


def test_login_failures_and_token(client):
    token, _ = _register_and_login(client, "dave")
    # 错误口令 -> 401
    assert client.post(
        "/api/login", json={"username": "dave", "password": "wrongpass"}
    ).status_code == 401
    # 无令牌 -> 401
    assert client.get("/api/auth/me").status_code == 401
    # 伪造令牌 -> 401
    assert client.get("/api/auth/me", headers=bear("not-a-token")).status_code == 401
    # 正常令牌 -> 200
    assert client.get("/api/auth/me", headers=bear(token)).status_code == 200


def test_favorites_ownership_and_delete(client):
    t1, u1 = _register_and_login(client, "erin")
    t2, u2 = _register_and_login(client, "frank")
    # erin 产生一条历史
    client.post("/api/plan", headers=bear(t1), json={"text": "收藏测试"})
    hid = client.get("/api/history", headers=bear(t1)).json()["items"][0]["id"]

    # frank 不能收藏 erin 的历史 -> 404
    r = client.post("/api/favorites", headers=bear(t2), json={"history_id": hid})
    assert r.status_code == 404

    # erin 收藏后，删除历史应级联删除收藏
    assert client.post(
        "/api/favorites", headers=bear(t1), json={"history_id": hid}
    ).status_code == 200
    assert client.get("/api/favorites", headers=bear(t1)).json()["total"] == 1
    assert client.delete(f"/api/history/{hid}", headers=bear(t1)).status_code == 200
    assert client.get("/api/favorites", headers=bear(t1)).json()["total"] == 0

    # 取消不存在的收藏 -> 404
    assert client.delete(f"/api/favorites/{hid}", headers=bear(t1)).status_code == 404


def test_password_is_hashed_not_plaintext(client):
    from app import db

    _register_and_login(client, "grace", "supersecret1")
    conn = db.get_conn()
    try:
        row = conn.execute(
            "SELECT password_hash FROM users WHERE username_key = 'grace'"
        ).fetchone()
    finally:
        conn.close()
    assert row is not None
    assert row["password_hash"] != "supersecret1"
    assert row["password_hash"].startswith("$2")  # bcrypt 哈希前缀


def test_history_pagination_order(client):
    token, _ = _register_and_login(client, "heidi")
    for i in range(3):
        assert client.post(
            "/api/plan", headers=bear(token), json={"text": f"句子{i}"}
        ).status_code == 200

    page1 = client.get("/api/history?page=1&page_size=2", headers=bear(token)).json()
    assert page1["total"] == 3 and len(page1["items"]) == 2
    assert page1["items"][0]["source_text"] == "句子2"  # 倒序
    page2 = client.get("/api/history?page=2&page_size=2", headers=bear(token)).json()
    assert len(page2["items"]) == 1
    assert page2["items"][0]["source_text"] == "句子0"
