"""认证（M7 auth.py）：注册、登录、口令加盐哈希、令牌签发与校验。

- 口令使用 bcrypt 加盐哈希存储，绝不存明文、绝不返回 password_hash。
- 令牌使用 PyJWT 签发，claims：sub=用户编号、tv=token_version、exp=过期时间。
  校验时比对 users.token_version，不一致即判定令牌失效（改密/退出后旧令牌失效）。
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, Header, HTTPException

from . import config, db
from .models import User

BCRYPT_MAX_BYTES = 72


# ---------------------------------------------------------------------------
# 口令
# ---------------------------------------------------------------------------
def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


# ---------------------------------------------------------------------------
# 令牌
# ---------------------------------------------------------------------------
def issue_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),  # PyJWT 2.x 要求 sub 为字符串
        "tv": user.token_version,
        "iat": now,
        "exp": now + timedelta(seconds=config.TOKEN_TTL_SECONDS),
    }
    return jwt.encode(payload, config.get_secret_key(), algorithm=config.JWT_ALG)


def decode_token(token: str) -> dict:
    return jwt.decode(token, config.get_secret_key(), algorithms=[config.JWT_ALG])


def _row_to_user(row) -> User:
    return User(
        id=row["id"],
        username=row["username"],
        role=row["role"],
        created_at=row["created_at"],
        token_version=row["token_version"],
    )


# ---------------------------------------------------------------------------
# 注册 / 登录
# ---------------------------------------------------------------------------
def register_user(username: str, password: str) -> User:
    username = username.strip()
    username_key = username.strip().lower()

    if len(password.encode("utf-8")) > BCRYPT_MAX_BYTES:
        raise HTTPException(status_code=422, detail="口令长度超过 72 字节上限")

    conn = db.get_conn()
    try:
        dup = conn.execute(
            "SELECT id FROM users WHERE username_key = ?", (username_key,)
        ).fetchone()
        if dup is not None:
            raise HTTPException(status_code=409, detail="用户名已存在")
        try:
            cur = conn.execute(
                "INSERT INTO users (username, username_key, password_hash, role, token_version)"
                " VALUES (?, ?, ?, 'user', 0)",
                (username, username_key, hash_password(password)),
            )
            conn.commit()
        except sqlite3.IntegrityError:
            conn.rollback()
            raise HTTPException(status_code=409, detail="用户名已存在")
        row = conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
        return _row_to_user(row)
    finally:
        conn.close()


def authenticate(username: str, password: str) -> User | None:
    """按用户名（不区分大小写）校验口令；失败返回 None。"""
    username_key = username.strip().lower()
    conn = db.get_conn()
    try:
        row = conn.execute(
            "SELECT * FROM users WHERE username_key = ?", (username_key,)
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        return None
    if not verify_password(password, row["password_hash"]):
        return None
    return _row_to_user(row)


# ---------------------------------------------------------------------------
# FastAPI 依赖：鉴权
# ---------------------------------------------------------------------------
def _parse_bearer(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.split()
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1]
    return None


def _resolve_user_from_token(token: str) -> User | None:
    """解析并校验令牌；失败返回 None（由调用方决定 401 还是按游客处理）。"""
    try:
        payload = decode_token(token)
        user_id = int(payload["sub"])
        token_version = payload.get("tv")
    except (jwt.PyJWTError, KeyError, TypeError, ValueError):
        return None

    conn = db.get_conn()
    try:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    finally:
        conn.close()
    if row is None or row["token_version"] != token_version:
        return None
    return _row_to_user(row)


def get_current_user(authorization: str | None = Header(default=None)) -> User:
    """需要登录的接口使用：未登录 / 令牌无效 / 已失效 -> 401。"""
    token = _parse_bearer(authorization)
    if not token:
        raise HTTPException(status_code=401, detail="未登录或缺少凭证")
    try:
        jwt.decode(token, config.get_secret_key(), algorithms=[config.JWT_ALG])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="令牌已过期")
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="令牌无效")
    user = _resolve_user_from_token(token)
    if user is None:
        raise HTTPException(status_code=401, detail="令牌已失效")
    return user


def get_optional_user(authorization: str | None = Header(default=None)) -> User | None:
    """公开接口可选登录使用：未登录 / 令牌无效按游客处理（返回 None）。"""
    token = _parse_bearer(authorization)
    if not token:
        return None
    return _resolve_user_from_token(token)


def require_admin(user: User = Depends(get_current_user)) -> User:
    """管理类接口使用：未登录由 get_current_user 返回 401；非管理员返回 403。"""
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="需要管理员权限")
    return user
