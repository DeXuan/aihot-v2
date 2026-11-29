# -*- coding: utf-8 -*-
"""render layer (P3-2 step5): DIY blocks, section helpers, day/source derivation, special report scan."""
from __future__ import annotations

import datetime
import os
import re

from build_v2.logutil import log
from build_v2.parse import _file_summary, parse_cards
from renderers import SITE_NAME, _link_attrs, esc, render_block_head, render_links
from taxonomy import classify_content
from build_v2.render_diy import (APP_ICONS, DIY_APP_BOUNDARY, DIY_APP_CATS,
                                DIY_APP_MERGES, DIY_ARTICLES, _rich_desc,
                                render_diy_all, render_diy_hero)

DAY_FROM_URL = re.compile(r'(\d{4})(\d{2})(\d{2})')


def _classify_summary(url, existing):
    """归类用的摘要：existing 够长就沿用，太短就用正文兜底。

    返回 existing 与正文的拼接（去重后截断），让关键词判定尽可能命中。
    正文兜底可能补到 existing 里没有的主题词。
    """
    if existing and len(existing) >= _SUMMARY_MIN:
        return existing
    extra = _file_summary(url)
    if not extra:
        return existing or ""
    if existing and existing not in extra:
        # 已有摘要不在正文前缀里（说明 parse_cards 抓的是别处段落），
        # 两段都喂进去，避免丢掉已有的有效信息。
        return (existing + " " + extra)[:260]
    return extra









def section_inner(section_html: str) -> str:
    """去掉最外层 <section> 标签，返回内部 HTML。"""
    if not section_html:
        return ""
    i = section_html.find(">")
    j = section_html.rfind("</section>")
    return section_html[i + 1:j] if 0 < i < j else section_html


def derive_day(url: str) -> str:
    """从链接/文件名派生日期 YYYY-MM-DD；取不到返回空串。"""
    m = DAY_FROM_URL.search(url or "")
    if not m:
        return ""
    y, mo, d = m.group(1), m.group(2), m.group(3)
    try:
        return datetime.date(int(y), int(mo), int(d)).isoformat()
    except ValueError:
        return ""


def classify_source_type(source_name: str) -> str:
    """source_name → source_type（P3 派生规则）。"""
    s = (source_name or "").lower()
    if s.startswith("公众号"):
        return "wechat"
    if s.startswith("x：") or s.startswith("x:") or "@" in s:
        return "x"
    if "rss" in s or "博客" in s or "newsroom" in s or "官网" in s:
        return "rss"
    if "hacker news" in s or "论坛" in s or "buzzing" in s:
        return "forum"
    return "other"


def scan_special_reports(upstream_dir: str) -> list:
    """专题报告收录（优化项4）：扫描上游目录中已知前缀的专题页，
    每个前缀取最新一期，收进「更多」区的专题报告区块（解决孤儿页无入口）。"""
    SPECIAL_PREFIX = [
        ("el-nino-impact-", "厄尔尼诺影响"),
        ("guoqing-", "国庆专题"),
        ("national-day-analysis-", "国庆分析"),
        ("fed-hike-analysis-", "美联储加息"),
        ("fund-group-", "基金群策分析"),
        ("devtop-", "DevTop 部署"),        ("01-北京国庆7日", "北京国庆 7 日"),
        ("02-欧洲意瑞自由行与跟团", "欧洲意瑞自由行与跟团"),
        ("03-杭州3天", "杭州 3 天"),
        ("04-沪苏杭3+7深度游", "沪苏杭 3+7 深度游"),
        ("05-上海周末行动清单", "上海周末行动清单"),
        ("06-太白山7天单人行", "太白山 7 天单人行"),
        ("07-曹路配眼镜指南", "曹路配眼镜指南"),
        ("08-云端容器体检报告", "云端容器体检报告"),
        ("09-全栈资源盘点与手机改造", "全栈资源盘点与手机改造"),
        ("10-魔盒极客改造手册", "魔盒极客改造手册"),
        ("11-Hermes9router热切换部署", "Hermes+9router 热切换部署"),
        ("12-AI工作台部署运维复盘", "AI 工作台部署运维复盘"),
        ("13-ClaudeHermes排障手册", "Claude+Hermes 排障手册"),
        # ↓ 补齐：这些页上游+本站都存在但白名单漏掉 → 无入口的孤儿页
        # 顺序要求：更长的 -selected- 前缀必须排在裸前缀之前（配合最长匹配）
        ("ai-news-monthly-selected-", "AI 月报精选", "月报"),
        ("ai-news-monthly-", "AI 月报", "月报"),
        ("ai-news-quarterly-selected-", "AI 季报精选", "季报"),
        ("ai-news-quarterly-", "AI 季报", "季报"),
        ("integrated-diagnosis-", "综合诊断", "诊断"),
        ("deep-diagnosis-", "深度诊断", "诊断"),
        ("fund-report-", "基金报告", "基金"),
    ]
    items = []
    if not os.path.isdir(upstream_dir):
        return items
    files = {}
    for name in os.listdir(upstream_dir):
        if not name.endswith(".html"):
            continue
        # 最长前缀优先：避免 xxx-selected-yyy.html 同时被裸前缀 xxx- 收录（重复两条）
        best = None
        for entry in SPECIAL_PREFIX:
            prefix = entry[0]
            if name.startswith(prefix) and (best is None or len(prefix) > len(best)):
                best = prefix
        if best:
            files.setdefault(best, []).append(name)
    for entry in SPECIAL_PREFIX:
        prefix, label = entry[0], entry[1]
        chip = entry[2] if len(entry) > 2 else "专题"
        cands = sorted(files.get(prefix, []), reverse=True)
        if cands:
            f = cands[0]
            ver = f[len(prefix):].replace(".html", "")
            items.append({
                "chip": chip,
                "name": f"{label} {ver}".strip(),
                "url": f"/web/{f}",
                "desc": "深度分析报告" if ver else "公众号精编版 · 实操教程",
            })
    return items


TODAY_SECTION_IDS = ["sec-0", "sec-1", "sec-3"]


ARCHIVE_SECTION_ID = "ainews"


LATEST_FLAT_IN_TIMELINE = 24


TEASER_PER_BLOCK = 4


_SUMMARY_MIN = 120



# ---------------------------------------------------------------------------
# DIY 专栏 AI 应用归类（2026-11-10）
# 按「核心功能 → 典型使用场景」分 9 类；11 篇介绍同名应用的专栏文章
# 合并到对应应用（作为「延伸阅读」链接保留，文章页仍可访问、不死链）。
# 数据唯一源：build_v2/diy_classify.json（改动请改该文件后重跑补丁）。
# 校验：DIY_APP_CATS 覆盖全部 primary 应用、无专栏外名称、合并后的文章不再单列。
# ---------------------------------------------------------------------------



BM_LINK = [
    {"chip": "收藏", "name": "我的收藏",
     "url": "/web/bookmarks.html",
     "desc": "本地书签 · 支持导出与同步"},
]


SITE_SPECIAL = [
    {"chip": "专题", "name": "小白相亲实战圣经",
     "url": "/web/dating-guide-20260928.html",
     "desc": "行业级完整版 · 实操指南"},
    {"chip": "AI 观察", "name": "AI 智能体元年：为什么「会聊天」的天花板是「会动手」",
     "url": "/web/mp-20261022-ai-agent-economy.html",
     "desc": "2026 智能体一瞥：Claude Duet 主动式 Agent 拿到代付通道、沃尔玛 Agent Gateway 代客下单、Opus 5.5 领队多模型编排 —— 从工具变入口的五个标志事件",
     "priority": 22},
    {"chip": "AI 观察", "name": "500 个卓越级、15 家领航、201 座灯塔工厂：两套体系为什么不能相加",
     "url": "/web/mp-20261022-ai-factory-twin.html",
     "desc": "工信部卓越级/领航级与 WEF 灯塔工厂是两套口径：一个看本地推进深度、一个看全球标杆，衡量维度不同，不能相加 —— 附完整数字对照",
     "priority": 23},
    {"chip": "AI 观察", "name": "220 万晶体预测、38 万稳定、实验合成 736 个：AI 预测材料，卡在哪一步",
     "url": "/web/mp-20261022-ai-materials-gap.html",
     "desc": "GNoME 预测 220 万晶体、38 万稳定，实验只合成 736 个；自主实验 17 天 41 种且判定有争议 —— 材料发现瓶颈在合成不在预测",
     "priority": 24},
    {"chip": "AI 观察", "name": "HBM4 量产年：AI 把存储产能抢走之后，你的手机、笔记本和个人电脑先涨",
     "url": "/web/mp-20261022-ai-memory-wall.html",
     "desc": "内存条从 200 到 1400 元的真相：HBM 抢走高端产能、接口带宽翻倍、Rubin 每卡 288GB —— 把存储这轮涨价的账算一遍",
     "priority": 25},
    {"chip": "AI 观察", "name": "为什么还没出现「AI 超级应用」：ChatGPT 周活数亿 vs 微信月活 13 亿",
     "url": "/web/mp-20261022-ai-opportunity-2027.html",
     "desc": "答案不在模型能力在需求结构：AI 用完即走没嵌入日常；另两条曲线 —— 中美治理八点共识、太空算力与商业航天进入工程阶段",
     "priority": 26},
    {"chip": "AI 观察", "name": "AI 制药的 215 和 394：两个口径，两种叙事，一个真相",
     "url": "/web/mp-20261022-ai-pharma-truth.html",
     "desc": "AI 原生分子进临床 215 个 vs AI 参与分子 394 个口径被混用；一期 80-90%、全程 18-21%，「90% 失败率」旧账没变 —— 把口径讲清楚",
     "priority": 27},
    {"chip": "AI 观察", "name": "数据中心正在吃掉电网：AI 服务器用电 2026 年 175TWh，2027 年 258TWh",
     "url": "/web/mp-20261022-ai-power-bottleneck.html",
     "desc": "全球数据中心 565TWh +26%，AI 服务器 95→175TWh +84%。这不是环保议题，是电网交付、电价与算力重新定价的商业问题",
     "priority": 28},
    {"chip": "AI 观察", "name": "机器人金字塔：协作机器人 4.95 万台 +45.59%，移动机器人 261 亿 +18.10%，人形机器人还在 PPT 里",
     "url": "/web/mp-20261022-ai-robot-pyramid.html",
     "desc": "两个已落地数字 vs 还在 PPT 的人形：底座最稳利润、中间卡位移动、顶端高估争议 —— 别喊空话，直接化成可执行路线图",
     "priority": 29},
]
