-- =====================================================================
-- aihot-v2 回滚 · rollback_001.sql
-- 仅删除本方案新建的 schema（aihot）及其对象；不触碰 soulquad 既有任何表。
-- 依据：重构方案-v3.md §6 P1（回滚）
-- =====================================================================

-- 安全前置检查：确认 aihot schema 存在，且其下仅含本方案的 7 张表
-- （若 schema 内出现非预期对象，请先人工确认再执行 DROP）
SELECT
    n.nspname AS schema_name,
    count(c.oid) FILTER (WHERE c.relkind = 'r') AS table_count,
    string_agg(c.relname, ', ' ORDER BY c.relname) AS tables
FROM pg_namespace n
LEFT JOIN pg_class c ON c.relnamespace = n.oid
WHERE n.nspname = 'aihot'
GROUP BY n.nspname;

-- 回滚（删除整个 schema 级联其表/索引/序列；均为本方案新建对象）
DROP SCHEMA IF EXISTS aihot CASCADE;

-- 降级分支回滚（若当初落在 public + aihot_ 前缀）：
-- DROP TABLE IF EXISTS public.aihot_checkin_log;
-- DROP TABLE IF EXISTS public.aihot_checkin_site;
-- DROP TABLE IF EXISTS public.aihot_friendlink;
-- DROP TABLE IF EXISTS public.aihot_page_block;
-- DROP TABLE IF EXISTS public.aihot_daily_meta;
-- DROP TABLE IF EXISTS public.aihot_news_item;
-- DROP TABLE IF EXISTS public.aihot_migration;
