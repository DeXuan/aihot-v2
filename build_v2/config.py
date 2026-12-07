# -*- coding: utf-8 -*-
"""配置层（P3-2 第1步迁自 build_v2.py）：路径常量 / PG 连接 /
load_pg_env / pg_load_config / 三级降级 load_config / 内置兜底数据。
零流程依赖，可独立单测。"""
from __future__ import annotations

import io
import json
import os

from build_v2.logutil import log
from renderers import OLD_SITE_URL


UPSTREAM_DIR = os.environ.get("AIHOT_UPSTREAM_DIR", "/var/www/aihot-daily")


OUT_DIR = os.environ.get("AIHOT_V2_OUT_DIR", "/var/www/aihot-v2")


STATE_DIR = os.environ.get("AIHOT_V2_STATE_DIR", "/var/lib/aihot-v2")


SCHEMA = os.environ.get("AIHOT_PG_SCHEMA", "aihot")


DEFAULT_FRIENDLINKS = [
    ("srmon", "服务器资源监控", "机队 9 台设备资源看板 · 每 2 分钟自动采集", "https://恭喜发财888.cn:9004/srmon/", "监", "看板"),
    ("fund-v2", "个人基金数据看板（重构版）", "基金持仓实时看板 · 2026-08 重构", "https://恭喜发财888.cn:9003/web", "基", "看板"),
    ("fund-v1", "个人基金数据看板（旧版）", "早期版本 · 存档对照", "https://恭喜发财888.cn:8686/web", "旧", "看板"),
    ("aihot-old", "AI 每日晨报（旧版）", "9004 并行保留版 · 单页合页入口", OLD_SITE_URL, "旧", "本站"),
    ("shihui", "拾惠 · 省钱情报", "外卖比价 · 优惠情报站", "https://恭喜发财888.cn:9004/shihui/", "惠", "本站"),
    ("gov-new", "政企履约平台（新）", "履约相关业务平台", "https://恭喜发财888.cn:5173/web", "履", "平台"),
    ("gov-old", "政企履约平台（旧）", "东区项目汇总看板", "https://恭喜发财888.cn:9999/web", "东", "看板"),
    ("photovault", "PhotoVault图片管理系统", "设备群健康巡检报告 · 照片管理", "https://恭喜发财888.cn:9001/web", "图", "看板"),
    ("study", "学习乐园", "学习资源平台", "https://恭喜发财888.cn:9002/web", "学", "平台"),
    ("soulquad", "灵魂象限", "灵魂象限分析", "https://恭喜发财888.cn:9006/soulquad/web", "灵", "分析"),
    ("exam", "考试宝题库", "考试题库", "https://恭喜发财888.cn:9006/exam/web", "题", "平台"),
    ("wiznote", "wiznote 为知笔记", "笔记管理", "https://恭喜发财888.cn:9006/wiznote/web", "笔", "平台"),
]


DEFAULT_CHECKIN = [
    {"id": "modelscope", "name": "ModelScope 魔方", "initial": "模",
     "url": "https://www.modelscope.cn/magicube/usage?tab=earn",
     "reward": "每日签到得魔粒（约 10/天，连续递增）", "daily": 10, "unit": "魔粒",
     "deadline": "长期活动", "auto": False, "note": "连续签到奖励递增，具体额度以官网为准"},
    {"id": "monkeycode", "name": "MonkeyCode 长亭", "initial": "M",
     "url": "https://monkeycode-ai.com/console/task/d693e75e-c017-4782-8535-c2ade4ba57bf",
     "reward": "每日签到 100 积分", "daily": 100, "unit": "积分",
     "deadline": "永久免费档（长期有效）", "auto": False, "note": "免费档另含 30M Token/天"},
    {"id": "sensenova", "name": "SenseNova 商汤", "initial": "商",
     "url": "https://platform.sensenova.cn/console",
     "reward": "每日签到领 Token（以平台为准）", "daily": 0, "unit": "Token",
     "deadline": "平台活动长期", "auto": False, "note": "商汤日日新平台 · 每日签到/任务可领 Token"},
    {"id": "workbuddy", "name": "WorkBuddy 成长中心", "initial": "W",
     "url": "https://www.workbuddy.cn/profile/growth-center",
     "reward": "每日签到领成长积分（以平台为准）", "daily": 0, "unit": "积分",
     "deadline": "平台活动长期", "auto": False, "note": "成长中心每日任务/签到可领积分"},
]


def load_pg_env(path: str = "/etc/aihot/pg.env") -> None:
    if not os.path.exists(path):
        return
    try:
        with io.open(path, encoding="utf-8") as fh:
            for raw in fh:
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, _, v = line.partition("=")
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    except OSError:
        pass


def pg_connect():
    """返回 connection 或 None（不可用时不抛异常，交由调用方降级）。"""
    try:
        import psycopg2  # type: ignore
    except ImportError:
        log("warn: psycopg2 未安装，跳过 PG")
        return None

    load_pg_env()

    dsn = os.environ.get("AIHOT_PG_DSN")
    try:
        if dsn:
            return psycopg2.connect(dsn, connect_timeout=5)
        host = os.environ.get("AIHOT_PG_HOST")
        user = os.environ.get("AIHOT_PG_USER")
        pwd = os.environ.get("AIHOT_PG_PASSWORD")
        if not (host and user and pwd):
            log("warn: PG 凭据环境变量缺失，跳过 PG")
            return None
        return psycopg2.connect(
            host=host, port=os.environ.get("AIHOT_PG_PORT", "5432"),
            dbname=os.environ.get("AIHOT_PG_DATABASE", "soulquad"),
            user=user, password=pwd, connect_timeout=5)
    except Exception as exc:                                    # noqa: BLE001
        log(f"warn: PG 连接失败（{type(exc).__name__}），降级到缓存/内置配置")
        return None


def pg_load_config(conn):
    """读取配置；任何异常返回 None 交由降级链处理。"""
    if conn is None:
        return None
    try:
        with conn.cursor() as cur:
            cur.execute(f"""SELECT id,name,initial,url,reward,daily,unit,deadline,auto,note
                            FROM {SCHEMA}.checkin_site
                            WHERE enabled ORDER BY sort_order, id""")
            sites = [{"id": r[0], "name": r[1], "initial": r[2], "url": r[3],
                      "reward": r[4], "daily": r[5], "unit": r[6],
                      "deadline": r[7], "auto": r[8], "note": r[9]} for r in cur.fetchall()]

            cur.execute(f"""SELECT id,name,description,url,icon,chip
                            FROM {SCHEMA}.friendlink
                            WHERE enabled ORDER BY sort_order, id""")
            links = [{"id": r[0], "name": r[1], "desc": r[2], "url": r[3],
                      "icon": r[4], "chip": r[5]} for r in cur.fetchall()]
        return {"sites": sites, "links": links}
    except Exception as exc:                                    # noqa: BLE001
        log(f"warn: 读取 PG 配置失败（{type(exc).__name__}），降级")
        try:
            conn.rollback()
        except Exception:                                       # noqa: BLE001
            pass
        return None


def load_config(conn):
    """配置三级降级：PG → 本地缓存 → 内置默认。"""
    cfg = pg_load_config(conn)
    cache_path = os.path.join(OUT_DIR, "data", "config-cache.json")
    if cfg and (cfg["sites"] or cfg["links"]):
        try:
            os.makedirs(os.path.dirname(cache_path), exist_ok=True)
            tmp = cache_path + ".tmp"
            with io.open(tmp, "w", encoding="utf-8") as fh:
                json.dump(cfg, fh, ensure_ascii=False, indent=1)
            os.replace(tmp, cache_path)
        except OSError:
            pass
        return cfg
    if os.path.exists(cache_path):
        try:
            with io.open(cache_path, encoding="utf-8") as fh:
                cfg = json.load(fh)
            log("配置来源：本地缓存")
            return cfg
        except Exception:                                       # noqa: BLE001
            pass
    log("配置来源：内置默认")
    return {
        "sites": DEFAULT_CHECKIN,
        "links": [{"id": i, "name": n, "desc": d, "url": u, "icon": c, "chip": ch}
                  for i, n, d, u, c, ch in DEFAULT_FRIENDLINKS],
    }
