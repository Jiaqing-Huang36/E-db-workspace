"""mock /api/plan：仅用于端到端链路联调与测试。

真实语义解析 / 词序映射 / 动作映射不属于本模块范围；此处按文档 §10.1 的
请求/返回形状返回占位结果，并在登录用户翻译时把记录写入 history：
- 空文本 -> 400（EMPTY_INPUT），登录用户写入 status=failed 供失败率统计
- 非空文本 -> 200，登录用户写入 status=success 并缓存 gloss/sigml
- 游客 -> 不写服务端历史（历史仅本机暂存）
"""
from __future__ import annotations

from fastapi import HTTPException

from . import history
from .models import User
from .stats import tokenize


def handle_plan(
    text: str,
    language: str,
    sign_language: str,
    reviewed_only: bool,
    user: User | None,
) -> dict:
    clean = (text or "").strip()
    if not clean:
        if user is not None:
            history.save(
                user_id=user.id,
                source_text=text or "",
                status="failed",
                error_code="EMPTY_INPUT",
            )
        raise HTTPException(status_code=400, detail="输入文本不能为空")

    tokens = tokenize(clean)
    gloss = tokens  # mock：占位 gloss 序列，非真实语义解析结果
    final = " ".join(gloss)
    per_token_review = [
        {"token": t, "in_lexicon": True, "reviewed": True, "fallback": False}
        for t in gloss
    ]
    sigml = f'<sigml><!-- mock gloss: {final} --></sigml>'

    if user is not None:
        history.save(
            user_id=user.id,
            source_text=clean,
            gloss_seq=gloss,
            sigml=sigml,
            status="success",
            error_code=None,
        )

    return {
        "final": final,
        "per_token_review": per_token_review,
        "language": language,
        "sign_language": sign_language,
    }
