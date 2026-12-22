"""初始化数据库：创建 users / history / favorites 三表（幂等）。"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config, db  # noqa: E402


def main() -> None:
    db.init_db()
    print(f"数据库已初始化: {config.get_db_path()}")


if __name__ == "__main__":
    main()
