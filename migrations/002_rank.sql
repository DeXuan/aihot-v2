-- =====================================================================
-- aihot-v2 推荐榜模块 · 迁移 002
-- 目标库：soulquad（PostgreSQL），schema：aihot
-- 幂等：全部 IF NOT EXISTS / ON CONFLICT，可重复执行
-- 依赖：001_init.sql（news_item 表已存在，本迁移用 url_hash 关联，不加外键
--       —— news_item.url_hash 是 char(64)，加外键会在每日 upsert 时带来
--       锁竞争，且 build_v2 的 ingest 允许部分失败，故只做应用层关联）
-- =====================================================================

-- ---------- 8. 内容统计（PV / 点击 / 收藏） ----------
-- 数据来源：tools/parse_access_log.py 解析 nginx access_log 离线入库。
-- 为什么离线解析而不是 JS beacon：站点纯静态，beacon 需要新增接收端服务
-- （引入新故障点），且会被 adblock / 隐私模式拦截导致丢失率高。
-- ⚠️ 本表首日必然为空 →榜单走 L2 降级（纯质量分排序），不空窗。
CREATE TABLE IF NOT EXISTS aihot.news_stat (
    url_hash      char(64)    NOT NULL,
    day           date        NOT NULL,
    pv            integer     NOT NULL DEFAULT 0,   -- 当日 PV（仅 status 200 的 HTML 请求）
    click         integer     NOT NULL DEFAULT 0,   -- 当日「阅读原文」外跳点击
    bookmark      integer     NOT NULL DEFAULT 0,   -- 当日收藏（bookmark.js sync 上报）
    source        text        NOT NULL DEFAULT 'log', -- log | client | manual
    updated_at    timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_news_stat PRIMARY KEY (url_hash, day),
    CONSTRAINT ck_news_stat_nonneg CHECK (pv >= 0 AND click >= 0 AND bookmark >= 0)
);

-- 榜单计算主查询：按时间窗口聚合 PV
CREATE INDEX IF NOT EXISTS idx_news_stat_day
    ON aihot.news_stat (day DESC);
CREATE INDEX IF NOT EXISTS idx_news_stat_hash_day
    ON aihot.news_stat (url_hash, day DESC);

-- ---------- 9. 人工标记（编辑推荐 / 质量分） ----------
-- featured=true → 引擎 M=1.0；quality 0~5 → 引擎 Q 的人工分项（缺省 3）
CREATE TABLE IF NOT EXISTS aihot.editorial_pick (
    url_hash    char(64)    NOT NULL PRIMARY KEY,
    featured    boolean     NOT NULL DEFAULT false,
    quality     smallint    NOT NULL DEFAULT 3,
    editor      text,
    reason      text,                               -- 推荐理由（前端 tooltip 展示）
    created_at  timestamptz  NOT NULL DEFAULT now(),
    updated_at  timestamptz  NOT NULL DEFAULT now(),
    CONSTRAINT ck_editorial_quality CHECK (quality BETWEEN 0 AND 5)
);

CREATE INDEX IF NOT EXISTS idx_editorial_featured
    ON aihot.editorial_pick (featured) WHERE featured;

-- ---------- 10. 榜单配置（PG 覆盖 web/rank_config.json） ----------
-- 优先级：PG 有记录 → 用 PG；否则回落到 JSON 文件。
-- 这样「临时调权重」可在PG 改（留历史），「长期配置」在 Git 里（可review）。
-- ⚠️ weights 是 jsonb，构建时由 tools/rank_engine.validate_weights 强校验；
--    和不为 1.0 → 构建失败（宁可站点不更新也不出错误榜单）。
CREATE TABLE IF NOT EXISTS aihot.rank_board (
    key          text        NOT NULL PRIMARY KEY,
    title        text        NOT NULL,
    subtitle     text,
    limit_n      integer     NOT NULL DEFAULT 10,
    window_days  integer     NOT NULL DEFAULT 7,
    weights      jsonb       NOT NULL,     -- {"H":0.3,"Q":0.35,"F":0.1,"E":0.2,"M":0.05}
    tau_hours    numeric(10,2) NOT NULL DEFAULT 24,
    min_pv       integer     NOT NULL DEFAULT 0,
    fallback     text        NOT NULL DEFAULT 'quality',  -- quality | editorial | recent
    sort_order   integer     NOT NULL DEFAULT 100,
    enabled      boolean     NOT NULL DEFAULT true,
    updated_at   timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_rank_board_limit   CHECK (limit_n BETWEEN 1 AND 100),
    CONSTRAINT ck_rank_board_window  CHECK (window_days >= 0),
    CONSTRAINT ck_rank_board_tau     CHECK (tau_hours >= 0),
    CONSTRAINT ck_rank_board_minpv   CHECK (min_pv >= 0),
    -- fallback 白名单：与 tools/rank_engine.FALLBACK_CHAIN 对齐，
    -- 避免拼错导致构建期才发现（那时已经浪费了一整轮构建）
    CONSTRAINT ck_rank_board_fallback CHECK (fallback IN ('quality', 'editorial', 'recent'))
);

CREATE INDEX IF NOT EXISTS idx_rank_board_enabled
    ON aihot.rank_board (sort_order) WHERE enabled;

-- ---------- 11. 榜单快照（构建产物，可回溯排名波动） ----------
-- 数据量：4 榜 × 10 条 × 365 天 ≈ 1.5 万行/年，可无限期保留。
-- 用途：① 事后诊断「为什么昨天那篇突然掉出榜单」
--       ② 验证排序稳定性（同输入跑两次名次必须一致）
CREATE TABLE IF NOT EXISTS aihot.rank_snapshot (
    board_key    text        NOT NULL,
    day          date        NOT NULL,
    rank         smallint    NOT NULL,
    url_hash     char(64)    NOT NULL,
    score        numeric(6,2) NOT NULL,   -- 0~1 的加权分（不是 0~100 展示分）
    components   jsonb       NOT NULL,    -- {"H":0.72,"Q":0.55,"F":1.0,"E":0.4,"M":0}
    generated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_rank_snapshot UNIQUE (board_key, day, url_hash),
    CONSTRAINT ck_rank_snapshot_rank CHECK (rank BETWEEN 1 AND 100)
);

CREATE INDEX IF NOT EXISTS idx_rank_snapshot_day
    ON aihot.rank_snapshot (day DESC);
CREATE INDEX IF NOT EXISTS idx_rank_snapshot_board_day
    ON aihot.rank_snapshot (board_key, day DESC);

-- ---------- 12. 降级审计（冷启动/兜底留痕，便于事后调权重） ----------
-- 没有这张表，降级是「看不见的」：榜单悄悄按质量分排，
-- 运维以为在看热度榜，实际看的是质量榜 → 权重永远调不对。
CREATE TABLE IF NOT EXISTS aihot.rank_degrade_log (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    day         date    NOT NULL,
    board_key   text    NOT NULL,
    reason      text    NOT NULL,   -- no_pv | insufficient_items | config_missing | empty_pool
    detail      jsonb,
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_rank_degrade_day
    ON aihot.rank_degrade_log (day DESC);
CREATE INDEX IF NOT EXISTS idx_rank_degrade_board
    ON aihot.rank_degrade_log (board_key, day DESC);

-- ---------- 13. 记录本次迁移 ----------
INSERT INTO aihot.migration (version, checksum)
VALUES ('002_rank', 'aihot-v2-rank-5tables')
ON CONFLICT (version) DO NOTHING;