"""端到端冒烟脚本：对运行中的服务执行完整链路（真实 HTTP + UTF-8 中文）。

等价于 curl 手工链路，但使用 HTTP 客户端发送 UTF-8 请求体，规避 Windows
shell 传递中文时的编码问题。

用法:
    python scripts/smoke_test.py [base_url] [admin_username] [admin_password]
管理员账号也可用环境变量 SMOKE_ADMIN_USER / SMOKE_ADMIN_PASS 提供。
"""
from __future__ import annotations

import os
import sys
import time

import requests


def main() -> int:
    base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
    admin_user = os.environ.get(
        "SMOKE_ADMIN_USER", sys.argv[2] if len(sys.argv) > 2 else ""
    )
    admin_pass = os.environ.get(
        "SMOKE_ADMIN_PASS", sys.argv[3] if len(sys.argv) > 3 else ""
    )
    if not admin_user or not admin_pass:
        print("缺少管理员账号：请传入或设置 SMOKE_ADMIN_USER / SMOKE_ADMIN_PASS")
        return 2

    username = f"smoke{int(time.time())}"
    password = "password123"
    failures = 0

    def check(name: str, cond: bool, extra: str = "") -> None:
        nonlocal failures
        if not cond:
            failures += 1
        print(f"[{'PASS' if cond else 'FAIL'}] {name} {extra}")

    # 1. 注册
    r = requests.post(f"{base}/api/register", json={"username": username, "password": password})
    check("register 200", r.status_code == 200, f"-> {r.status_code}")
    # 2. 重复注册（大小写不敏感）-> 409
    r = requests.post(
        f"{base}/api/register", json={"username": username.upper(), "password": password}
    )
    check("duplicate register 409", r.status_code == 409, f"-> {r.status_code}")
    # 3. 登录
    r = requests.post(f"{base}/api/login", json={"username": username, "password": password})
    check("login 200", r.status_code == 200, f"-> {r.status_code}")
    token = r.json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    # 当前用户
    r = requests.get(f"{base}/api/auth/me", headers=h)
    check("me 200", r.status_code == 200 and r.json()["username"] == username)
    # 4. 翻译（mock）
    r = requests.post(
        f"{base}/api/plan",
        headers=h,
        json={"text": "你好世界", "language": "zh", "sign_language": "bsl"},
    )
    check("plan 200", r.status_code == 200, f"-> {r.status_code}")
    # 5. 历史可见
    r = requests.get(f"{base}/api/history", headers=h)
    data = r.json()
    ok = (
        r.status_code == 200
        and data["total"] == 1
        and data["items"][0]["source_text"] == "你好世界"
    )
    check("history visible", ok, f"-> total={data.get('total')}")
    hid = data["items"][0]["id"]
    # 6. 收藏
    r = requests.post(f"{base}/api/favorites", headers=h, json={"history_id": hid})
    check("favorite 200", r.status_code == 200, f"-> {r.status_code}")
    # 7. 收藏可见
    r = requests.get(f"{base}/api/favorites", headers=h)
    check(
        "favorites visible",
        r.status_code == 200 and r.json()["total"] == 1,
        f"-> total={r.json().get('total')}",
    )
    # 8. 普通用户访问统计 -> 403；游客访问历史 -> 401
    r = requests.get(f"{base}/api/stats", headers=h)
    check("user stats 403", r.status_code == 403, f"-> {r.status_code}")
    r = requests.get(f"{base}/api/history")
    check("guest history 401", r.status_code == 401, f"-> {r.status_code}")

    # 9. admin 登录 -> 统计 200
    r = requests.post(
        f"{base}/api/login", json={"username": admin_user, "password": admin_pass}
    )
    check("admin login 200", r.status_code == 200, f"-> {r.status_code}")
    ah = {"Authorization": f"Bearer {r.json()['token']}"}
    s = requests.get(f"{base}/api/stats", headers=ah).json()
    check("admin stats 200", s.get("translation_count", 0) >= 1, f"-> {s}")

    # 10. 失败记录影响 failure_rate
    r = requests.post(f"{base}/api/plan", headers=h, json={"text": "   "})
    check("empty plan 400", r.status_code == 400, f"-> {r.status_code}")
    s = requests.get(f"{base}/api/stats", headers=ah).json()
    check(
        "failure_rate updated",
        s.get("failed_count", 0) >= 1 and s.get("failure_rate", 0) > 0,
        f"-> {s}",
    )

    print(f"\n结果: {'全部通过' if failures == 0 else f'{failures} 项失败'}")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
