"""统计看板取数（M8 stats）：翻译次数、高频词 Top10、失败率。

口径（与接口文档一致）：
- translation_count = 历史总记录数
- failed_count      = status='failed' 的历史记录数
- failure_rate      = failed / total，total=0 返回 0
- top_words         = 从 status='success' 的 source_text 做轻量分词后统计 Top10

轻量分词：中文按单字、英文/数字按单词提取，忽略标点与空白，
不引入 jieba 等重依赖（项目当前无既有分词实现，故采用此确定性轻量口径）。
"""
from __future__ import annotations

import re
from collections import Counter

from . import db

_CJK_RE = re.compile(r"[一-鿿]")
_WORD_RE = re.compile(r"[A-Za-z0-9_]+")


def tokenize(text: str) -> list[str]:
    text = text or ""
    tokens = [w.lower() for w in _WORD_RE.findall(text)]
    tokens.extend(_CJK_RE.findall(text))
    return tokens


def compute_stats() -> dict:
    conn = db.get_conn()
    try:
        total = conn.execute("SELECT COUNT(*) AS c FROM history").fetchone()["c"]
        failed = conn.execute(
            "SELECT COUNT(*) AS c FROM history WHERE status = 'failed'"
        ).fetchone()["c"]
        rows = conn.execute(
            "SELECT source_text FROM history WHERE status = 'success'"
        ).fetchall()
    finally:
        conn.close()

    counter: Counter[str] = Counter()
    for row in rows:
        counter.update(tokenize(row["source_text"]))

    top = sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[:10]
    top_words = [{"word": word, "count": count} for word, count in top]
    failure_rate = round(failed / total, 4) if total else 0.0

    return {
        "translation_count": total,
        "failed_count": failed,
        "failure_rate": failure_rate,
        "top_words": top_words,
    }
