-- =====================================================================
-- aihot-v2 推荐榜模块 · 回滚 002
-- ⚠️ 会永久删除榜单快照与降级日志，不可逆。执行前确认：
--      psql -d soulquad -c "SELECT count(*) FROM aihot.rank_snapshot;"
-- =====================================================================

BEGIN;

DROP TABLE IF EXISTS aihot.rank_degrade_log CASCADE;
DROP TABLE IF EXISTS aihot.rank_snapshot     CASCADE;
DROP TABLE IF EXISTS aihot.rank_board       CASCADE;
DROP TABLE IF EXISTS aihot.editorial_pick   CASCADE;
DROP TABLE IF EXISTS aihot.news_stat        CASCADE;

-- 仅删迁移记录，保留 001_init 的记录行（001 的表不动）
DELETE FROM aihot.migration WHERE version = '002_rank';

COMMIT;

-- 回滚后校验（应全部为 0）
-- SELECT count(*) FROM pg_tables
--  WHERE schemaname='aihot' AND tablename IN
--        ('news_stat','editorial_pick','rank_board','rank_snapshot','rank_degrade_log');