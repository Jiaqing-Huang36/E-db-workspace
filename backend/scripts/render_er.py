"""渲染账号与数据模块概念 ER 图（Chen 记法）并导出 PNG / SVG。

- 三个实体（矩形）：users、history、favorites
- 三个联系（菱形）：拥有(users 1:N history)、收藏(users 1:N favorites)、
  被收藏(history 1:N favorites)
- 外键由联系隐含：图中只画联系线与 1/N 基数，不画物理外键箭头。

离线运行（matplotlib 为环境既有依赖）：
    python scripts/render_er.py
输出：docs/er.png、docs/er.svg
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Polygon, Rectangle  # noqa: E402

# 中文字体（Windows 常见字体，缺省回退）
matplotlib.rcParams["font.sans-serif"] = [
    "Microsoft YaHei",
    "SimHei",
    "Arial Unicode MS",
    "DejaVu Sans",
]
matplotlib.rcParams["axes.unicode_minus"] = False

DOCS_DIR = Path(__file__).resolve().parent.parent / "docs"

ENTITY_FILL = "#dbeafe"
ENTITY_EDGE = "#1e40af"
REL_FILL = "#fef3c7"
REL_EDGE = "#b45309"
LINE_COLOR = "#334155"


def _entity(ax, cx, cy, w, h, title, attrs):
    ax.add_patch(
        FancyBboxPatch(
            (cx - w / 2, cy - h / 2), w, h,
            boxstyle="round,pad=0.02,rounding_size=0.12",
            linewidth=1.6, edgecolor=ENTITY_EDGE, facecolor=ENTITY_FILL, zorder=3,
        )
    )
    ax.text(cx, cy + h * 0.28, title, ha="center", va="center",
            fontsize=14, fontweight="bold", color="#0f172a", zorder=4)
    ax.text(cx, cy - h * 0.12, attrs, ha="center", va="center",
            fontsize=6.9, color="#1f2937", zorder=4, linespacing=1.35)


def _diamond(ax, cx, cy, hw, hh, label):
    pts = [(cx, cy + hh), (cx + hw, cy), (cx, cy - hh), (cx - hw, cy)]
    ax.add_patch(
        Polygon(pts, closed=True, linewidth=1.6,
                edgecolor=REL_EDGE, facecolor=REL_FILL, zorder=3)
    )
    ax.text(cx, cy, label, ha="center", va="center",
            fontsize=10.5, fontweight="bold", color="#78350f", zorder=4)


def _line(ax, p1, p2):
    ax.plot([p1[0], p2[0]], [p1[1], p2[1]], color=LINE_COLOR, linewidth=1.4, zorder=1)


def render() -> None:
    fig, ax = plt.subplots(figsize=(12, 8.2))
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 8.4)
    ax.axis("off")

    # 实体中心点
    users = (6.0, 6.4)
    history = (2.1, 2.1)
    favorites = (9.9, 2.1)

    # 联系（菱形）中心点
    r_own = (4.05, 4.25)       # 拥有：users - history
    r_fav = (7.95, 4.25)       # 收藏：users - favorites
    r_saved = (6.0, 2.1)       # 被收藏：history - favorites

    # 联系线与菱形
    for p, r in [(users, r_own), (history, r_own),
                 (users, r_fav), (favorites, r_fav),
                 (history, r_saved), (favorites, r_saved)]:
        _line(ax, p, r)
    _diamond(ax, *r_own, 1.15, 0.55, "拥有")
    _diamond(ax, *r_fav, 1.15, 0.55, "收藏")
    _diamond(ax, *r_saved, 1.15, 0.55, "被收藏")

    # 实体矩形
    _entity(
        ax, *users, 4.0, 2.0, "users",
        "id (PK) · username (唯一) · username_key (唯一)\n"
        "password_hash · role · token_version · created_at",
    )
    _entity(
        ax, *history, 4.0, 2.0, "history",
        "id (PK) · user_id · source_text · gloss_seq · sigml\n"
        "avatar · direction · status · error_code · created_at",
    )
    _entity(
        ax, *favorites, 4.0, 2.0, "favorites",
        "id (PK) · user_id · history_id · created_at\n"
        "UNIQUE (user_id, history_id)",
    )

    # 基数标注（1 / N）
    ax.text(4.69, 4.95, "1", ha="center", va="center", fontsize=13, fontweight="bold", color=ENTITY_EDGE, zorder=5)
    ax.text(3.41, 3.55, "N", ha="center", va="center", fontsize=13, fontweight="bold", color=ENTITY_EDGE, zorder=5)
    ax.text(7.31, 4.95, "1", ha="center", va="center", fontsize=13, fontweight="bold", color=ENTITY_EDGE, zorder=5)
    ax.text(8.59, 3.55, "N", ha="center", va="center", fontsize=13, fontweight="bold", color=ENTITY_EDGE, zorder=5)
    ax.text(4.55, 2.5, "1", ha="center", va="center", fontsize=13, fontweight="bold", color=ENTITY_EDGE, zorder=5)
    ax.text(7.45, 2.5, "N", ha="center", va="center", fontsize=13, fontweight="bold", color=ENTITY_EDGE, zorder=5)

    ax.set_title("图 11-1  账号与数据模块实体联系图（概念模型 · Chen 记法）",
                 fontsize=15, pad=14)

    note = (
        "说明：菱形表示实体间联系并标注 1 / N 基数；外键由联系隐含，"
        "图中不画物理外键箭头。物理表在“多”端保留外键列：\n"
        "history.user_id → users.id；favorites.user_id → users.id；favorites.history_id → history.id。"
    )
    fig.text(0.5, 0.025, note, ha="center", va="bottom", fontsize=8.6, color="#475569")

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(DOCS_DIR / "er.png", dpi=200, bbox_inches="tight")
    fig.savefig(DOCS_DIR / "er.svg", bbox_inches="tight")
    plt.close(fig)
    print(f"已导出: {DOCS_DIR / 'er.png'}")
    print(f"已导出: {DOCS_DIR / 'er.svg'}")


if __name__ == "__main__":
    render()
