-- 账号与数据模块建表脚本
-- 依据《基于手语生成技术的文本驱动数字人系统 概要设计说明书 v1.6》§11.2
-- 三张表：users、history、favorites
-- 说明：此处为物理表；ER 概念图中的外键由联系隐含，物理表显式存储外键列。

PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------------------
-- 用户表（users）：账号隔离、凭证校验与角色区分
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    id             INTEGER  PRIMARY KEY AUTOINCREMENT,
    username       TEXT     NOT NULL UNIQUE,                 -- 用户名，长度 3-20，唯一
    username_key   TEXT     NOT NULL UNIQUE,                 -- 用户名规范键（小写去空格），查重与登录使用
    password_hash  TEXT     NOT NULL,                        -- 口令加盐哈希，不存明文
    role           TEXT     NOT NULL DEFAULT 'user'          -- 仅区分 user / admin
                            CHECK (role IN ('user', 'admin')),
    token_version  INTEGER  NOT NULL DEFAULT 0,              -- 令牌版本号；改密或退出时自增，使旧令牌失效
    created_at     DATETIME NOT NULL DEFAULT (datetime('now', 'localtime')),
    CHECK (length(username) BETWEEN 3 AND 20)
);

CREATE INDEX IF NOT EXISTS idx_users_role ON users(role);

-- ---------------------------------------------------------------------------
-- 翻译历史表（history）：历史检索、重播与统计
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS history (
    id          INTEGER  PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER  NULL                               -- 归属用户；游客不落服务端，可为空
                         REFERENCES users(id) ON DELETE SET NULL,
    source_text TEXT     NOT NULL,                          -- 原文或输入 gloss，非空
    gloss_seq   TEXT     NULL,                              -- gloss 序列（JSON 数组字符串，英文词序列）
    sigml       TEXT     NULL,                              -- 动作数据（SiGML），可复播
    avatar      TEXT     NULL DEFAULT 'luna',               -- 数字人形象，默认 luna
    direction   TEXT     NOT NULL DEFAULT 'forward'         -- 翻译方向：forward / reverse（reverse 预留）
                         CHECK (direction IN ('forward', 'reverse')),
    status      TEXT     NOT NULL DEFAULT 'success'         -- 翻译状态：success / failed
                         CHECK (status IN ('success', 'failed')),
    error_code  TEXT     NULL,                              -- 失败错误码，如 EMPTY_INPUT / LLM_TIMEOUT / VALIDATE_FAIL
    created_at  DATETIME NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_history_user_created ON history(user_id, created_at);
CREATE INDEX IF NOT EXISTS idx_history_created ON history(created_at);
CREATE INDEX IF NOT EXISTS idx_history_status ON history(status);

-- ---------------------------------------------------------------------------
-- 收藏表（favorites）：用户收藏历史记录
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS favorites (
    id         INTEGER  PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER  NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    history_id INTEGER  NOT NULL REFERENCES history(id) ON DELETE CASCADE,
    created_at DATETIME NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (user_id, history_id)                            -- 同一用户对同一历史只保留一条收藏
);

CREATE INDEX IF NOT EXISTS idx_favorites_user ON favorites(user_id);
CREATE INDEX IF NOT EXISTS idx_favorites_history ON favorites(history_id);
