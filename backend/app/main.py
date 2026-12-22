"""FastAPI 入口与接口层（M7 账号与历史 / M8 统计取数）。

接口路径约定（与用户确认：沿用设计文档 §10.1 路径）：
- 文档已定义：POST /api/register、POST /api/login、GET /api/history、
  DELETE /api/history/{id}、GET /api/stats、POST /api/plan
- 文档未定义（本模块新增，已在 docs/API.md 标注）：
  GET /api/auth/me、POST /api/favorites、DELETE /api/favorites/{history_id}、
  GET /api/favorites
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from . import auth, db, favorites, history, plan_mock, stats
from .models import User

_STATUS_ERROR_CODES = {
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    409: "CONFLICT",
    422: "VALIDATION_ERROR",
    500: "INTERNAL_ERROR",
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield


app = FastAPI(
    title="账号与数据后端模块（M7 账号与历史 / M8 统计取数）",
    version="1.6",
    description=(
        "围绕 users / history / favorites 三张表的认证、历史、收藏与统计接口。"
        " /api/plan 为 mock 实现，仅用于端到端链路联调与测试。"
    ),
    lifespan=lifespan,
)


# ---------------------------------------------------------------------------
# 统一错误响应：{"error": <code>, "detail": <正文明细>}
# ---------------------------------------------------------------------------
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    code = _STATUS_ERROR_CODES.get(exc.status_code, "ERROR")
    return JSONResponse(
        status_code=exc.status_code, content={"error": code, "detail": exc.detail}
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={"error": "VALIDATION_ERROR", "detail": jsonable_encoder(exc.errors())},
    )


# ---------------------------------------------------------------------------
# 请求体模型
# ---------------------------------------------------------------------------
class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=20)
    password: str = Field(min_length=6, max_length=72)

    @field_validator("username")
    @classmethod
    def _strip_username(cls, v: str) -> str:
        v = v.strip()
        if not (3 <= len(v) <= 20):
            raise ValueError("用户名长度需为 3-20 个字符")
        return v


class LoginRequest(BaseModel):
    username: str
    password: str


class FavoriteRequest(BaseModel):
    history_id: int = Field(ge=1)


class PlanRequest(BaseModel):
    text: str = ""
    language: str = "en"
    sign_language: str = "bsl"
    reviewed_only: bool = False


# ---------------------------------------------------------------------------
# 认证接口
# ---------------------------------------------------------------------------
@app.post("/api/register", summary="注册（用户名唯一，重复返回 409）")
def register(body: RegisterRequest):
    user = auth.register_user(body.username, body.password)
    return user.to_public_dict()


@app.post("/api/login", summary="登录，返回令牌与用户信息")
def login(body: LoginRequest):
    user = auth.authenticate(body.username, body.password)
    if user is None:
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    token = auth.issue_token(user)
    return {"token": token, "token_type": "bearer", "user": user.to_public_dict()}


@app.get("/api/auth/me", summary="当前登录用户信息（新增路径）")
def me(user: User = Depends(auth.get_current_user)):
    return user.to_public_dict()


# ---------------------------------------------------------------------------
# 历史接口
# ---------------------------------------------------------------------------
@app.get("/api/history", summary="分页查询当前登录用户历史（created_at 倒序）")
def get_history(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: User = Depends(auth.get_current_user),
):
    items, total = history.list_by_user(user.id, page, page_size)
    return {
        "items": [it.to_dict() for it in items],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@app.delete("/api/history/{history_id}", summary="删除本人历史记录（物理删除）")
def delete_history(history_id: int, user: User = Depends(auth.get_current_user)):
    if not history.delete(user.id, history_id):
        raise HTTPException(status_code=404, detail="历史记录不存在")
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# 收藏接口（文档未定义，新增路径）
# ---------------------------------------------------------------------------
@app.post("/api/favorites", summary="收藏本人历史（幂等）")
def add_favorite(body: FavoriteRequest, user: User = Depends(auth.get_current_user)):
    fav = favorites.add(user.id, body.history_id)
    return fav.to_dict()


@app.delete("/api/favorites/{history_id}", summary="取消收藏")
def remove_favorite(history_id: int, user: User = Depends(auth.get_current_user)):
    if not favorites.remove(user.id, history_id):
        raise HTTPException(status_code=404, detail="收藏不存在")
    return {"status": "ok"}


@app.get("/api/favorites", summary="分页查询本人收藏列表")
def list_favorites(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: User = Depends(auth.get_current_user),
):
    items, total = favorites.list_by_user(user.id, page, page_size)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


# ---------------------------------------------------------------------------
# 统计接口（仅 admin；普通用户 403，游客 401）
# ---------------------------------------------------------------------------
@app.get("/api/stats", summary="统计看板取数（仅管理员）")
def get_stats(admin: User = Depends(auth.require_admin)):
    return stats.compute_stats()


# ---------------------------------------------------------------------------
# mock 翻译接口（真实翻译不在本模块范围）
# ---------------------------------------------------------------------------
@app.post("/api/plan", summary="mock 翻译（联调用；登录用户写 history）")
def plan(body: PlanRequest, user: User | None = Depends(auth.get_optional_user)):
    return plan_mock.handle_plan(
        body.text, body.language, body.sign_language, body.reviewed_only, user
    )
