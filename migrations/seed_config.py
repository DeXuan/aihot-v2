#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""seed_config.py — 配置数据种子（幂等 upsert）

把「友情链接 / 签到站点 / 页面区块」三类配置灌入 PG schema aihot。
依据：重构方案-v3.md §5.2；新代码零硬编码口令（S1 约束）。

用法：
    python3 seed_config.py            # 应用
    python3 seed_config.py --dry-run  # 仅打印将写入的行

凭据来源（优先级）：
    1) 环境变量 AIHOT_PG_DSN（完整 DSN，最高优先）
    2) AIHOT_PG_HOST/PORT/DB/USER/PASSWORD
    3) /etc/aihot/pg.env（KEY=VALUE 行，由 shell 预先 source 亦可）
"""
from __future__ import annotations

import argparse
import os
import sys

SCHEMA = os.environ.get("AIHOT_PG_SCHEMA", "aihot")

# --------------------------------------------------------------------------
# 配置数据
# --------------------------------------------------------------------------

# (id, name, description, url, icon, chip, sort_order)
# 站点自身条目指向「旧版」，与老站上的「新版预览」互为镜像，便于两版并存互跳
FRIENDLINKS = [
    ("srmon",      "服务器资源监控",              "机队 9 台设备资源看板 · 每 2 分钟自动采集", "https://恭喜发财888.cn:9004/srmon/",  "监", "看板", 10),
    ("fund-v2",    "个人基金数据看板（重构版）",   "基金持仓实时看板 · 2026-08 重构",           "https://恭喜发财888.cn:9003/web",     "基", "看板", 20),
    ("fund-v1",    "个人基金数据看板（旧版）",     "早期版本 · 存档对照",                       "https://恭喜发财888.cn:8686/web",     "旧", "看板", 30),
    ("aihot-old",  "AI 每日晨报（旧版）",         "9004 并行保留版 · 单页合页入口",             "https://恭喜发财888.cn:9004/web",     "旧", "本站", 40),
    ("shihui",     "拾惠 · 省钱情报",             "外卖比价 · 优惠情报站",                     "https://恭喜发财888.cn:9004/shihui/", "惠", "本站", 50),
    ("gov-new",    "政企履约平台（新）",           "履约相关业务平台",                           "https://恭喜发财888.cn:5174/web",     "履", "平台", 60),
    ("gov-old",    "政企履约平台（旧）",           "东区项目汇总看板",                           "https://恭喜发财888.cn:9999/web",     "东", "看板", 70),
    ("photovault", "PhotoVault图片管理系统",      "设备群健康巡检报告 · 照片管理",              "https://恭喜发财888.cn:9001/web",     "图", "看板", 80),
    ("study",      "学习乐园",                    "学习资源平台",                               "https://恭喜发财888.cn:9002/web",     "学", "平台", 90),
    ("soulquad",   "灵魂象限",                    "灵魂象限分析",                               "http://111.229.32.106:9005/web",      "灵", "分析", 100),
    ("exam",       "考试宝题库",                  "考试题库",                                   "http://111.229.32.106:9007/web",      "题", "平台", 110),
    ("wiznote",    "wiznote 为知笔记",            "笔记管理",                                   "http://111.229.32.106:9008/web",      "笔", "平台", 120),
]

# (id, name, initial, url, reward, daily, unit, deadline, auto, note, sort_order)
CHECKIN_SITES = [
    ("modelscope", "ModelScope 魔方", "模",
     "https://www.modelscope.cn/magicube/usage?tab=earn",
     "每日签到得魔粒（约 10/天，连续递增）", 10, "魔粒", "长期活动", False,
     "连续签到奖励递增，具体额度以官网为准", 10),
    ("monkeycode", "MonkeyCode 长亭", "M",
     "https://monkeycode-ai.com/console/task/d693e75e-c017-4782-8535-c2ade4ba57bf",
     "每日签到 100 积分", 100, "积分", "永久免费档（长期有效）", False,
     "免费档另含 30M Token/天；邀请好友 +5000 积分", 20),
    ("sensenova", "SenseNova 商汤", "商",
     "https://platform.sensenova.cn/console",
     "每日签到领 Token（以平台为准）", 0, "Token", "平台活动长期", False,
     "商汤日日新平台 · 每日签到/任务可领 Token", 30),
    ("workbuddy", "WorkBuddy 成长中心", "W",
     "https://www.workbuddy.cn/profile/growth-center",
     "每日签到领成长积分（以平台为准）", 0, "积分", "平台活动长期", False,
     "成长中心每日任务/签到可领积分", 40),
]

# (block_key, title, subtitle, pane, sort_order)
PAGE_BLOCKS = [
    ("today",      "今日要闻",     "当日精选 · 分类速览",        "timeline", 10),
    ("archive",    "AI 日报归档",  "按天分组 · 点击展开",        "timeline", 20),
    ("mp",         "公众号爆款",   "长文精选",                   "more",     30),
    ("fund",       "基金日报",     "日报与群策分析",             "more",     40),
    ("money",      "AI 赚钱",      "真实案例 / 可实践路径",      "more",     50),
    ("games",      "休闲游戏",     "纯前端零依赖",               "more",     60),
    ("checkin",    "每日签到",     "免费积分 / Token 收割",      "more",     70),
    ("tools",      "更多内容",     "同机部署的兄弟站点与工具",    "more",     80),
    ("friendlinks", "友情链接",    "我的个人项目",               "more",     90),
]


# --------------------------------------------------------------------------
# 连接与执行
# --------------------------------------------------------------------------

def load_pg_env(path: str = "/etc/aihot/pg.env") -> None:
    """从 env 文件补齐缺失的环境变量（不覆盖已存在的）。"""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, val = line.partition("=")
            key, val = key.strip(), val.strip().strip('"').strip("'")
            os.environ.setdefault(key, val)


def connect():
    """建立连接：优先 DSN，其次分项拼接。凭据缺失即 fail-fast（不落任何默认口令）。"""
    try:
        import psycopg2  # type: ignore
    except ImportError:
        sys.exit("缺少依赖 psycopg2：pip install psycopg2-binary")

    load_pg_env()

    dsn = os.environ.get("AIHOT_PG_DSN")
    if dsn:
        return psycopg2.connect(dsn)

    host = os.environ.get("AIHOT_PG_HOST")
    user = os.environ.get("AIHOT_PG_USER")
    pwd = os.environ.get("AIHOT_PG_PASSWORD")
    db = os.environ.get("AIHOT_PG_DATABASE", "soulquad")
    port = os.environ.get("AIHOT_PG_PORT", "5432")

    missing = [k for k, v in (("AIHOT_PG_HOST", host), ("AIHOT_PG_USER", user),
                              ("AIHOT_PG_PASSWORD", pwd)) if not v]
    if missing:
        sys.exit("缺少必要的 PG 凭据环境变量（不得硬编码）：" + ", ".join(missing))

    return psycopg2.connect(host=host, port=port, dbname=db, user=user, password=pwd)


def apply(cur, dry_run: bool) -> None:
    q = f"{SCHEMA}"
    print(f"[schema] {q}")

    n_fl = 0
    for cid, name, desc, url, icon, chip, order in FRIENDLINKS:
        cur.execute(
            f"""INSERT INTO {q}.friendlink
                    (id, name, description, url, icon, chip, sort_order, enabled, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, true, now())
                ON CONFLICT (id) DO UPDATE SET
                    name = EXCLUDED.name, description = EXCLUDED.description,
                    url = EXCLUDED.url, icon = EXCLUDED.icon, chip = EXCLUDED.chip,
                    sort_order = EXCLUDED.sort_order, enabled = true, updated_at = now()""",
            (cid, name, desc, url, icon, chip, order))
        n_fl += 1

    n_ck = 0
    for row in CHECKIN_SITES:
        sid, name, initial, url, reward, daily, unit, deadline, auto, note, order = row
        cur.execute(
            f"""INSERT INTO {q}.checkin_site
                    (id, name, initial, url, reward, daily, unit, deadline, auto, note,
                     sort_order, enabled, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, true, now())
                ON CONFLICT (id) DO UPDATE SET
                    name = EXCLUDED.name, initial = EXCLUDED.initial, url = EXCLUDED.url,
                    reward = EXCLUDED.reward, daily = EXCLUDED.daily, unit = EXCLUDED.unit,
                    deadline = EXCLUDED.deadline, auto = EXCLUDED.auto, note = EXCLUDED.note,
                    sort_order = EXCLUDED.sort_order, enabled = true, updated_at = now()""",
            (sid, name, initial, url, reward, daily, unit, deadline, auto, note, order))
        n_ck += 1

    n_pb = 0
    for key, title, sub, pane, order in PAGE_BLOCKS:
        cur.execute(
            f"""INSERT INTO {q}.page_block
                    (block_key, title, subtitle, pane, sort_order, enabled, updated_at)
                VALUES (%s, %s, %s, %s, %s, true, now())
                ON CONFLICT (block_key) DO UPDATE SET
                    title = EXCLUDED.title, subtitle = EXCLUDED.subtitle, pane = EXCLUDED.pane,
                    sort_order = EXCLUDED.sort_order, enabled = true, updated_at = now()""",
            (key, title, sub, pane, order))
        n_pb += 1

    print(f"[seed] friendlink={n_fl}  checkin_site={n_ck}  page_block={n_pb}"
          f"{'  (dry-run, 已回滚)' if dry_run else ''}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="写入后回滚，仅验证语句")
    args = ap.parse_args()

    conn = connect()
    try:
        with conn.cursor() as cur:
            apply(cur, args.dry_run)
        if args.dry_run:
            conn.rollback()
        else:
            conn.commit()
        print("[ok] seed 完成")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
