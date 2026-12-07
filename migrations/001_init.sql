-- =====================================================================
-- aihot-v2 初始化迁移 · 001_init.sql
-- 目标库：soulquad（PostgreSQL），schema：aihot（独立隔离，不动既有表）
-- 幂等：全部 IF NOT EXISTS / ON CONFLICT，可重复执行
-- 依据：重构方案-v3.md §5.2（含四方审查裁决 A8/A9/A10/A11/A14）
-- =====================================================================

-- ---------- schema ----------
-- A11：独立 schema（已实测 soulquad_user 具备 database CREATE 权限）
-- 降级分支：若 CREATE SCHEMA 失败，改用 public + aihot_ 前缀（见文末注释）
CREATE SCHEMA IF NOT EXISTS aihot;

-- ---------- 0. 迁移版本记录 ----------
CREATE TABLE IF NOT EXISTS aihot.migration (
    version     text        PRIMARY KEY,
    applied_at  timestamptz NOT NULL DEFAULT now(),
    checksum    text
);

-- ---------- 1. 新闻条目 ----------
-- A8：唯一键 url_hash（sha256 of 规范化 url）；A10：不含 score/reason/cross_count
CREATE TABLE IF NOT EXISTS aihot.news_item (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    day           date        NOT NULL,
    title         text        NOT NULL,
    url           text        NOT NULL,
    url_hash      char(64)    NOT NULL,
    summary       text,
    source_name   text,
    source_type   text        NOT NULL DEFAULT 'other',
    section_key   text,
    published_at  timestamptz,
    created_at    timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_news_item_url_hash UNIQUE (url_hash)
);

CREATE INDEX IF NOT EXISTS idx_news_item_day
    ON aihot.news_item (day DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_news_item_section
    ON aihot.news_item (section_key) WHERE section_key IS NOT NULL;

-- ---------- 2. 每日元数据 ----------
CREATE TABLE IF NOT EXISTS aihot.daily_meta (
    day            date        PRIMARY KEY,
    item_count     integer     NOT NULL DEFAULT 0,
    hot_count      integer     NOT NULL DEFAULT 0,
    latest_count   integer     NOT NULL DEFAULT 0,
    archive_total  integer     NOT NULL DEFAULT 0,
    generated_at   timestamptz,
    snapshot_json  jsonb,
    updated_at     timestamptz NOT NULL DEFAULT now()
);

-- ---------- 3. 签到站点配置 ----------
-- A7：仅存配置；计数维持前端 localStorage（checkin_log 建表但不启用）
CREATE TABLE IF NOT EXISTS aihot.checkin_site (
    id          text        PRIMARY KEY,
    name        text        NOT NULL,
    initial     text,
    url         text        NOT NULL,
    reward      text,
    daily       integer     NOT NULL DEFAULT 0,
    unit        text,
    deadline    text,
    auto        boolean     NOT NULL DEFAULT false,
    note        text,
    sort_order  integer     NOT NULL DEFAULT 100,
    enabled     boolean     NOT NULL DEFAULT true,
    updated_at  timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_checkin_site_enabled
    ON aihot.checkin_site (sort_order) WHERE enabled;

-- ---------- 4. 签到记录（建表暂不启用） ----------
CREATE TABLE IF NOT EXISTS aihot.checkin_log (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    site_id       text        NOT NULL
                  REFERENCES aihot.checkin_site (id) ON DELETE CASCADE,
    checkin_date  date        NOT NULL,
    amount        integer     NOT NULL DEFAULT 0,
    created_at    timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_checkin_log_site_date UNIQUE (site_id, checkin_date)
);

-- ---------- 5. 友情链接 ----------
CREATE TABLE IF NOT EXISTS aihot.friendlink (
    id          text        PRIMARY KEY,
    name        text        NOT NULL,
    description text,
    url         text        NOT NULL,
    icon        text,
    chip        text,
    sort_order  integer     NOT NULL DEFAULT 100,
    enabled     boolean     NOT NULL DEFAULT true,
    updated_at  timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_friendlink_enabled
    ON aihot.friendlink (sort_order) WHERE enabled;

-- ---------- 6. 页面区块配置 ----------
CREATE TABLE IF NOT EXISTS aihot.page_block (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    block_key    text        NOT NULL,
    title        text,
    subtitle     text,
    pane         text        NOT NULL DEFAULT 'more',   -- timeline | more
    sort_order   integer     NOT NULL DEFAULT 100,
    enabled      boolean     NOT NULL DEFAULT true,
    config_json  jsonb,
    updated_at   timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_page_block_key UNIQUE (block_key)
);

CREATE INDEX IF NOT EXISTS idx_page_block_pane
    ON aihot.page_block (pane, sort_order) WHERE enabled;

-- ---------- 7. 记录本次迁移 ----------
INSERT INTO aihot.migration (version, checksum)
VALUES ('001_init', 'aihot-v2-schema-7tables')
ON CONFLICT (version) DO NOTHING;

-- =====================================================================
-- 降级分支（仅当 CREATE SCHEMA 失败时使用）：
--   将所有 aihot.<table> 替换为 public.aihot_<table>，并去掉 schema 创建语句。
--   表名、字段、索引、约束完全一致，脚本可用同一模板替换生成。
-- =====================================================================
