"""安全创建 / 提升管理员账号。

不硬编码任何明文口令：优先读取环境变量 ADMIN_USERNAME / ADMIN_PASSWORD，
未提供时以交互方式输入（getpass 不回显）。口令以 bcrypt 加盐哈希入库。
"""
from __future__ import annotations

import getpass
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import auth, db  # noqa: E402


def main() -> None:
    db.init_db()

    username = os.environ.get("ADMIN_USERNAME") or input("管理员用户名（3-20 字符）: ").strip()
    password = os.environ.get("ADMIN_PASSWORD")
    if not password:
        password = getpass.getpass("管理员密码（6-72 字节）: ")
        confirm = getpass.getpass("再次输入确认: ")
        if password != confirm:
            print("两次输入不一致，已取消。")
            sys.exit(1)

    if not (3 <= len(username) <= 20):
        print("用户名长度需为 3-20 个字符。")
        sys.exit(1)
    if len(password) < 6 or len(password.encode("utf-8")) > 72:
        print("密码长度需为 6-72 字节。")
        sys.exit(1)

    username_key = username.strip().lower()
    password_hash = auth.hash_password(password)

    conn = db.get_conn()
    try:
        row = conn.execute(
            "SELECT id FROM users WHERE username_key = ?", (username_key,)
        ).fetchone()
        if row is not None:
            conn.execute(
                "UPDATE users SET role = 'admin', password_hash = ?,"
                " token_version = token_version + 1 WHERE id = ?",
                (password_hash, row["id"]),
            )
            conn.commit()
            print(f"已更新为管理员: {username} (id={row['id']})")
        else:
            cur = conn.execute(
                "INSERT INTO users (username, username_key, password_hash, role, token_version)"
                " VALUES (?, ?, ?, 'admin', 0)",
                (username, username_key, password_hash),
            )
            conn.commit()
            print(f"已创建管理员: {username} (id={cur.lastrowid})")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
