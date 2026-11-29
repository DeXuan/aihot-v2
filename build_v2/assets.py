# -*- coding: utf-8 -*-
"""assets layer (P3-2 step3): static/subpage sync, PV and archive injection, cat report."""
from __future__ import annotations

import datetime
import io
import json
import os
import re
import shutil
import subprocess
import sys

from build_v2.config import OUT_DIR, SCHEMA, STATE_DIR, UPSTREAM_DIR, pg_connect
from build_v2.logutil import log

DEBUG_EXCLUDE = {"audio-debug.html", "article-template.html"}  # 模板占位符页，非文章，不上线（2026-10-26）


# 2026-10-21：v2 独有融合长文（上游 /var/www/aihot-daily 不存在）。
# 这些页此前既不在上游、也不在 STATIC_ASSETS，产物永不被覆盖 →
# ① 真源 web/ 的修改永远进不了产物（d11 内容更新丢失的真因）；
# ② PV 徽章幂等失效时每轮叠加一层，累积 489 个。
# 现纳入独立同步步骤（5.5a），使 web/ 真源成为唯一权威源：改真源 → 构建即生效。
# 注意：必须在 inject_pv_badges 之前同步，否则刚注入的徽章会被干净源冲掉。
V2_ONLY_SUBPAGES = (
    "mp-20261014-affairs-complete-guide.html",
    "mp-20261014-ai-office-guide.html",
    "mp-20261014-d11-complete-guide.html",
    "mp-20261014-digital-hygiene-guide.html",
    "mp-20261014-eldercare-guide.html",
    "mp-20261014-health-rhythm-guide.html",
    "mp-20261014-home-inventory-guide.html",
    "mp-20261014-workplace-guide.html",
    "mp-20261022-caolu-optical-guide.html",
    "mp-20261022-ai-super-app-missing.html",
    "mp-20261022-ai-super-app-missing-v1.html",
    "mp-20261022-ai-super-app-missing-v4.html",
)


STATIC_ASSETS = ("aihot-v2.css", "aihot-v2.js", "share.js", "qrcode-lite.js",
                 "sw.js", "bookmark.js", "bookmarks.html", "style-switch.js",
                 "rank.css", "rank.js", "rank_config.json",
                 "stats.css", "stats.js",
                 "search.css", "search.js",
                 # #478 P1-1（2026-11-12）按主题筛选模块。必须在此登记，
                 # 否则 sync_static_assets() 不会把它同步到产物目录 → 页面 404。
                 "topic-filter.js")

# #465 P2-C（2026-10-18）：功能 CSS 合并件。首页 4 link → 2 link。
# 源文件仍保留在 STATIC_ASSETS 同步（产物不删，validate_v2 逐个校验不断链），
# 但页面只引用合并件 → 首屏关键请求 4→2，减少连接竞争。
CSS_EXTRAS_SOURCES = ("stats.css", "rank.css", "search.css")
CSS_EXTRAS_NAME = "v2-extras.css"


MERGED_MP_CARDS = [
    {
        "url": "/web/mp-20261014-d11-complete-guide.html",
        "title": "2026 双11 全品类决策指南：从领国补到开价保，六步把钱花明白",
        "summary": "双11 最大的成本不是花钱，是决策成本——同一台机器四个平台四个价，"
                   "同一叠券不知道能不能叠加。这篇把散在十几个页面的信息合成一条主线："
                   "先定品类 → 再比价 → 再定顺序 → 最后开价保。方法论优先，"
                   "不写死价格（大促价按小时变，写死即过期）。",
        "source": "2026-10-14 · 融合 14 篇双11 碎片 · 约 20 分钟",
        "chip": "双11 决策",
        "day": "2026-10-14",
        "is_feature": True,
    },
    {
        "url": "/web/mp-20261014-affairs-complete-guide.html",
        "title": "证件、公积金、征信、报销、账单一张表管完：五类「办事焦虑」的标准流程",
        "summary": "身份证到期、公积金沉睡、征信有逾期、发票没人报、月底不知道钱花哪了——"
                   "这五件事的共性是都有 deadline，而且只有一件有人提醒你。"
                   "统一解法：先建一张到期日历把所有 deadline 管起来，"
                   "再按五类事项的标准流程逐个清掉。",
        "source": "2026-10-14 · 融合 5 篇办事攻略 · 约 25 分钟",
        "chip": "办事流程",
        "day": "2026-10-14",
        "is_feature": True,
    },
    {
        "url": "/web/mp-20261014-ai-office-guide.html",
        "title": "AI 办公提效的八件事：PPT、长文档、周报、知识库、字幕、年终述职……哪些真省时间",
        "summary": "AI 的收益在「从 0 到 60 分」，不在「从 60 到 100 分」。"
                   "先给一个判断框架筛掉不该交的任务，再逐个拆解八个高频办公场景的"
                   "流程、省在哪、以及必须人工核的地方，附交付前必查清单与避坑。",
        "source": "2026-10-14 · 融合 8 篇 AI 办公攻略 · 约 25 分钟",
        "chip": "AI 提效",
        "day": "2026-10-14",
        "is_feature": True,
    },
    {
        "url": "/web/mp-20261014-eldercare-guide.html",
        "title": "家里有老人的，这五件事一年必须盘一次：照护、体检、防寒、视力、数字遗产",
        "summary": "老人照护的典型失败不是没做，是没人明确负责 + 想起来才做。"
                   "本文把日常照护、体检陪诊、视力年检、过冬安全、数字遗产五件事"
                   "统一到一年一次的节奏，并给出一张把责任落到具体人的分工表。",
        "source": "2026-10-14 · 融合 5 篇照护攻略 · 约 25 分钟",
        "chip": "家庭照护",
        "day": "2026-10-14",
        "is_feature": True,
    },
    {
        "url": "/web/mp-20261014-home-inventory-guide.html",
        "title": "家电、衣柜、合同保单、老照片、冰箱剩菜：用 AI 把家里「看不见的资产」盘一遍",
        "summary": "家里最值钱的东西往往看不见：空调该洗没洗、衣服一堆却没得穿、"
                   "合同保单找不到、老照片在泛黄、冰箱深处的菜在烂。"
                   "这五件事共用同一套三步盘点法：列清单、拍照、归档。"
                   "其中老照片数字化是唯一不可逆、优先级最高的一件。",
        "source": "2026-10-14 · 融合 5 篇整理攻略 · 约 25 分钟",
        "chip": "家庭整理",
        "day": "2026-10-14",
        "is_feature": True,
    },
    {
        "url": "/web/mp-20261014-workplace-guide.html",
        "title": "被催、被面试、被替代：AI 时代的职场沟通与职业风险，普通人怎么应对",
        "summary": "被催进度靠沟通结构，AI 面试靠表达结构，岗位替代靠风险分层判断。"
                   "本文逐个拆开三个场景的底层逻辑与标准流程："
                   "沟通用「确认-现状-选项-决定」，表达用「背景-任务-行动-结果」，"
                   "风险按任务类型分三层判断。不引用任何比例统计。",
        "source": "2026-10-14 · 融合 3 篇职场攻略 · 约 20 分钟",
        "chip": "职场应对",
        "day": "2026-10-14",
        "is_feature": True,
    },
    {
        "url": "/web/mp-20261014-digital-shopping-guide.html",
        "title": "手机、手表、闲置：买之前和卖之前都要做的同一件事——先定用途再定预算",
        "summary": "10 月是换机窗口，也是出闲置的好时机。买手机看国补和双11，买手表先看你用什么手机，"
                   "卖闲置先让 AI 帮你估价写文案。三件事的共同方法论：先定用途，再定预算，最后才看参数和价格。"
                   "保留三档机型清单、国补叠加顺序、跨品牌避坑与闲鱼费率算账，均标注来源与时效。",
        "source": "2026-10-14 · 融合 4 篇数码攻略 · 约 20 分钟",
        "chip": "数码选购",
        "day": "2026-10-14",
        "is_feature": True,
    },
    {
        "url": "/web/mp-20261014-health-rhythm-guide.html",
        "title": "秋敏、作息、寒假表：季节切换时，家庭健康日程该怎么排",
        "summary": "10 月进入秋敏高发期，假期又打乱了全家生物钟，寒假还要提前排期。三件事的共同逻辑："
                   "先建立客观记录，再定锚点，最后排节奏。AI 能把准备工作从 2 小时压到 5 分钟，"
                   "但诊断、处方、陪伴它替不了——本文保留具体数据、表格与可直接复制的 Prompt。",
        "source": "2026-10-14 · 融合 3 篇健康攻略 · 约 20 分钟",
        "chip": "健康生活",
        "day": "2026-10-14",
        "is_feature": True,
    },
    {
        "url": "/web/mp-20261014-digital-hygiene-guide.html",
        "title": "Wi-Fi、137 个 App、微信收藏夹：三件「数字环境」家务，一年做一次就够",
        "summary": "家里 Wi-Fi 满格却没网、手机装了 137 个 App 九成吃灰、微信收藏 3000 条从没回看过——"
                   "三件数字家务的解法是同一个：先盘现状，再定锚点，最后按清单执行。"
                   "AI 负责跑腿整理，你负责拍板。保留测速判断表、密码管理器横评与收藏救活三步法。",
        "source": "2026-10-14 · 融合 3 篇数字攻略 · 约 20 分钟",
        "chip": "数字环境",
        "day": "2026-10-14",
        "is_feature": True,
    },
    {
        "url": "/web/mp-20261022-caolu-optical-guide.html",
        "title": "曹路配眼镜全攻略：700-800 度高度近视怎么配最省钱",
        "summary": "曹路镇及周边 3km 的配镜实战：连锁品牌店、本地老字号、医院视光中心三类渠道横向对比，"
                   "附程序员专属指标、镜片价格梯度、四套推荐方案与避坑清单，高度近视别再被推销。",
        "source": "2026-10-22 · 曹路配镜专题 · 约 15 分钟",
        "chip": "配镜指南",
        "day": "2026-10-22",
        "is_feature": True,
    },
]


_TITLE_OF_URL = {c['url']: c['title'] for c in MERGED_MP_CARDS}


ARCHIVED_MP_TITLES = {
    "/web/mp-20261007-ai-appliance-cleanup.html": "换季大扫除别只擦灰：用 AI 15 分钟给家里 8 台家电排个清洗保养 SOP",
    "/web/mp-20261007-ai-credit-report.html": "征信报告看不懂？AI 帮你 20 分钟逐条读一遍，还能算出那条逾期什么时候消失",
    "/web/mp-20261007-ai-double-eleven.html": "双 11 前最后一周，用 AI 当你的私人比价参谋，别把\"越算越买\"的钱交出去",
    "/web/mp-20261007-ai-family-docs.html": "一份 2019 年的合同，救回过 6000 块押金",
    "/web/mp-20261007-ai-wardrobe-season.html": "换季衣柜整理：胶囊衣橱 33 件目标与 AI 分类的边界",
    "/web/mp-20261007-ai-year-review.html": "12 月才熬夜写年终述职？用 AI 提前 3 个月开始攒证据",
    "/web/mp-20261008-ai-digital-legacy.html": "人走了，微信里的钱和回忆怎么办——用 AI 30 分钟给全家立一份\"数字遗产清单\"",
    "/web/mp-20261008-ai-double-11-guide.html": "双11 别被\"官方立减\"忽悠：AI 30 分钟摸清 8 年最低价，比大促早一步出手",
    "/web/mp-20261008-ai-efficiency-tools.html": "3款普通人必备的AI效率工具：零门槛上手，立竿见影",
    "/web/mp-20261008-ai-eye-checkup.html": "世界视觉日｜用 AI 5 分钟给全家三代人的眼睛做一次\"年检\"",
    "/web/mp-20261008-ai-housing-fund.html": "每月扣掉的那笔钱，正以 1.5% 利息睡觉——用 AI 30 分钟把公积金盘明白",
    "/web/mp-20261008-ai-idcard-renew.html": "2006 年办的身份证，今年集中到期：我用 AI 15 分钟给全家排了一张换证日历",
    "/web/mp-20261008-ai-invoice-reimbursement.html": "假期回来先别贴票：用 AI 10 分钟把发票盘成一张能交的报销单",
    "/web/mp-20261008-ai-photo-restore.html": "家里泛黄老照片别急着扔：用 AI 5 分钟免费修复成高清",
    "/web/mp-20261008-ai-ppt.html": "周一要交 40 页 PPT？用 AI 1 小时搞定，但发布前必须查这 5 个地方",
    "/web/mp-20261008-ai-read-long-pdf.html": "AI 读长 PDF 会漏页：我用 90 页合同实测它的盲区",
    "/web/mp-20261008-ai-winter-safety.html": "天一冷就出事：用 AI 30 分钟给全家做一次「过冬安全体检」，燃气、热水器、取暖器、插线板一次盘清",
    "/web/mp-20261009-ai-article-deai.html": "公众号文章 AI 味太重？我把检测器扫出来的雷，一个一个排掉了",
    "/web/mp-20261009-ai-chongyang-plan.html": "重阳节陪父母清单：礼物、体检与陪诊的提前规划",
    "/web/mp-20261009-ai-eldercare-watch.html": "我妈 72 岁一个人在家：我把 AI 请进来当「第二双眼睛」的 30 天",
    "/web/mp-20261009-ai-eq-scripts.html": "被催、被塞活、被甲方坑——AI 5 秒帮你写好「高情商话术」，5 个日常尴尬场景一次搞定",
    "/web/mp-20261009-ai-fridge-menu.html": "冰箱剩菜吃三天，用 AI 半小时把它变成四顿饭",
    "/web/mp-20261009-ai-interview-mock.html": "下个面试官可能不是人：10 个求职者 7 个收到过 AI 面试链接",
    "/web/mp-20261009-ai-knowledge-base.html": "用 AI 10 分钟搭一个个人知识库，提升记忆与效率",
    "/web/mp-20261009-ai-monthly-billing.html": "月底钱去哪了？用 AI 30 分钟把微信支付宝账单盘成明白账",
    "/web/mp-20261009-ai-replace-jobs.html": "未来 3、5、10 年，哪些工作会被 AI 拿走？年轻人该怎么接这一招",
    "/web/mp-20261009-ai-subtitle.html": "口播视频字幕：AI 识别与人工校对的分工",
    "/web/mp-20261009-ai-weekly-report.html": "周报写法的核心是整理不是写作：三件事原则与素材记录",
    "/web/mp-20261013-d11-android-phone.html": "2026 双11 安卓手机实测：我算了三台手机的真实到手价，1300 元到 5399 元怎么挑不踩坑",
    "/web/mp-20261013-d11-crosscheck.html": "同一个 iPhone 17 我在四个平台查到四种价，双11 到手价必须交叉校验才敢下单",
    "/web/mp-20261013-d11-full-guide.html": "2026 双十一全平台作战图：京东今晚 8 点开抢，我把时间表、国补、券和下单顺序都替你算好了",
    "/web/mp-20261013-d11-gaming-laptop.html": "「满血 115W」是个半真半假的说法：我把 NVIDIA 官方功率表翻出来后，RTX 5060/5070 游戏本这么挑",
    "/web/mp-20261013-d11-iphone.html": "iPhone 17 双11 到手价实测：我算了四台 iPhone 的真实价格，标准版 5299 起、Pro 叠券省 1600 元",
    "/web/mp-20261013-d11-order-sequence.html": "双11 下单顺序我实测了三年：从领国补到开价保，六步走完比原价省 2000 元以上",
    "/web/mp-20261013-d11-platform-compare.html": "京东、天猫、拼多多、抖音四个双11 我实测了同一台 iPhone 17：能算出四套到手价，差 300 元全在细节里",
    "/web/mp-20261013-d11-sh-worklife-guide.html": "2026年双十一购物节活动抢购好物攻略",
    "/web/mp-20261013-d11-shoes-boots.html": "双11 鞋类实测：雪地靴、短靴、运动鞋三类 300 到 2500 元，我踩过的坑全记在里面",
    "/web/mp-20261013-d11-student-deal.html": "学生党双11 省钱实录：我用教育优惠+国补+免息三重叠加，一台笔记本真省了 2143 元",
    "/web/mp-20261013-d11-thin-notebook.html": "双11 轻薄办公本怎么选：别按价位选，按负载选——能效门槛、电池长周期、性能拐点全拆解",
    "/web/mp-20261013-d11-winter-clothing.html": "双11 冬装实测：我把羽绒服充绒量、雪地靴、保暖内衣的价格带全摊开算了",
    "/web/mp-20261008-ai-phone-buy-guide.html": "买手机差 2 元，到手差 502 元：我把 2026 年国补的账算了一遍",
    "/web/mp-20261008-ai-kphone-compare.html": "2026 年 10 月千元机横评：按使用场景选机的三步方法",
    "/web/mp-20261008-ai-smartwatch-guide.html": "我妈说要买测心电的手表，我先去药监局查了 3 组数字",
    "/web/mp-20261008-ai-idle-resale.html": "国庆收拾屋子，我又把闲置塞回了柜子：这次用 AI，一个下午出掉了五件",
    "/web/mp-20261008-ai-sleep-reset.html": "节后第一周我 8 点起不来床：用 AI 3 天把生物钟调回班表",
    "/web/mp-20261009-ai-winter-break-plan.html": "用 AI 给娃排 30 天寒假表，我把踩过的坑都写出来了",
    "/web/mp-20261007-ai-wifi-optimize.html": "家里 Wi-Fi 满格却没网：我把路由器从电视柜里挪出来，十分钟好了",
    "/web/mp-20261007-ai-phone-account-cleanup.html": "手机号注销 90 天后就归别人了：换号前我花半小时做的三件事",
    "/web/mp-20261009-ai-wechat-collection.html": "微信「收藏」清单清理：3000 条留下 300 条的筛选流程",
}


ARCHIVED_MP_URLS = {
    "/web/mp-20261013-d11-thin-notebook.html":
        "/web/mp-20261014-d11-complete-guide.html",
    "/web/mp-20261013-d11-android-phone.html":
        "/web/mp-20261014-d11-complete-guide.html",
    "/web/mp-20261013-d11-crosscheck.html":
        "/web/mp-20261014-d11-complete-guide.html",
    "/web/mp-20261013-d11-gaming-laptop.html":
        "/web/mp-20261014-d11-complete-guide.html",
    "/web/mp-20261013-d11-iphone.html":
        "/web/mp-20261014-d11-complete-guide.html",
    "/web/mp-20261013-d11-order-sequence.html":
        "/web/mp-20261014-d11-complete-guide.html",
    "/web/mp-20261013-d11-student-deal.html":
        "/web/mp-20261014-d11-complete-guide.html",
    "/web/mp-20261013-d11-shoes-boots.html":
        "/web/mp-20261014-d11-complete-guide.html",
    "/web/mp-20261013-d11-winter-clothing.html":
        "/web/mp-20261014-d11-complete-guide.html",
    "/web/mp-20261013-d11-platform-compare.html":
        "/web/mp-20261014-d11-complete-guide.html",
    "/web/mp-20261013-d11-full-guide.html":
        "/web/mp-20261014-d11-complete-guide.html",
    "/web/mp-20261013-d11-sh-worklife-guide.html":
        "/web/mp-20261014-d11-complete-guide.html",
    "/web/mp-20261008-ai-double-11-guide.html":
        "/web/mp-20261014-d11-complete-guide.html",
    "/web/mp-20261007-ai-double-eleven.html":
        "/web/mp-20261014-d11-complete-guide.html",
    # ---- N2 办事流程组（5 篇 → 1 篇）----
    "/web/mp-20261007-ai-credit-report.html":
        "/web/mp-20261014-affairs-complete-guide.html",
    "/web/mp-20261008-ai-housing-fund.html":
        "/web/mp-20261014-affairs-complete-guide.html",
    "/web/mp-20261008-ai-idcard-renew.html":
        "/web/mp-20261014-affairs-complete-guide.html",
    "/web/mp-20261008-ai-invoice-reimbursement.html":
        "/web/mp-20261014-affairs-complete-guide.html",
    "/web/mp-20261009-ai-monthly-billing.html":
        "/web/mp-20261014-affairs-complete-guide.html",
    # ---- N6 AI 办公提效组（8 篇 → 1 篇）----
    "/web/mp-20261008-ai-ppt.html":
        "/web/mp-20261014-ai-office-guide.html",
    "/web/mp-20261008-ai-read-long-pdf.html":
        "/web/mp-20261014-ai-office-guide.html",
    "/web/mp-20261008-ai-efficiency-tools.html":
        "/web/mp-20261014-ai-office-guide.html",
    "/web/mp-20261009-ai-weekly-report.html":
        "/web/mp-20261014-ai-office-guide.html",
    "/web/mp-20261009-ai-knowledge-base.html":
        "/web/mp-20261014-ai-office-guide.html",
    "/web/mp-20261009-ai-article-deai.html":
        "/web/mp-20261014-ai-office-guide.html",
    "/web/mp-20261009-ai-subtitle.html":
        "/web/mp-20261014-ai-office-guide.html",
    "/web/mp-20261007-ai-year-review.html":
        "/web/mp-20261014-ai-office-guide.html",
    # ---- N3 适老与家庭照护组（5 篇 → 1 篇）----
    "/web/mp-20261009-ai-eldercare-watch.html":
        "/web/mp-20261014-eldercare-guide.html",
    "/web/mp-20261009-ai-chongyang-plan.html":
        "/web/mp-20261014-eldercare-guide.html",
    "/web/mp-20261008-ai-digital-legacy.html":
        "/web/mp-20261014-eldercare-guide.html",
    "/web/mp-20261008-ai-winter-safety.html":
        "/web/mp-20261014-eldercare-guide.html",
    "/web/mp-20261008-ai-eye-checkup.html":
        "/web/mp-20261014-eldercare-guide.html",
    # ---- N5 家庭整理与影像组（5 篇 → 1 篇）----
    "/web/mp-20261007-ai-appliance-cleanup.html":
        "/web/mp-20261014-home-inventory-guide.html",
    "/web/mp-20261007-ai-wardrobe-season.html":
        "/web/mp-20261014-home-inventory-guide.html",
    "/web/mp-20261007-ai-family-docs.html":
        "/web/mp-20261014-home-inventory-guide.html",
    "/web/mp-20261008-ai-photo-restore.html":
        "/web/mp-20261014-home-inventory-guide.html",
    "/web/mp-20261009-ai-fridge-menu.html":
        "/web/mp-20261014-home-inventory-guide.html",
    # ---- N9 职场沟通与职业风险组（3 篇 → 1 篇）----
    "/web/mp-20261009-ai-eq-scripts.html":
        "/web/mp-20261014-workplace-guide.html",
    "/web/mp-20261009-ai-interview-mock.html":
        "/web/mp-20261014-workplace-guide.html",
    "/web/mp-20261009-ai-replace-jobs.html":
        "/web/mp-20261014-workplace-guide.html",
    # ---- N4 数码选购组（4 篇 → 1 篇）----
    "/web/mp-20261008-ai-phone-buy-guide.html":
        "/web/mp-20261014-digital-shopping-guide.html",
    "/web/mp-20261008-ai-kphone-compare.html":
        "/web/mp-20261014-digital-shopping-guide.html",
    "/web/mp-20261008-ai-smartwatch-guide.html":
        "/web/mp-20261014-digital-shopping-guide.html",
    "/web/mp-20261008-ai-idle-resale.html":
        "/web/mp-20261014-digital-shopping-guide.html",
    # ---- N7 健康与生活节律组（3 篇 → 1 篇）----
    "/web/mp-20261008-ai-sleep-reset.html":
        "/web/mp-20261014-health-rhythm-guide.html",
    "/web/mp-20261009-ai-winter-break-plan.html":
        "/web/mp-20261014-health-rhythm-guide.html",
    # ---- N8 网络·账号·收藏组（3 篇 → 1 篇）----
    "/web/mp-20261007-ai-wifi-optimize.html":
        "/web/mp-20261014-digital-hygiene-guide.html",
    "/web/mp-20261007-ai-phone-account-cleanup.html":
        "/web/mp-20261014-digital-hygiene-guide.html",
    "/web/mp-20261009-ai-wechat-collection.html":
        "/web/mp-20261014-digital-hygiene-guide.html",
}


def _attach_pv_to_cards(cards, conn, url_to_pv):
    """把 url_to_pv 里的 PV 值写入每张 card。card 里有 url 字段即可。"""
    if not url_to_pv:
        return
    from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
    STRIP = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "from", "sn"}
    def norm(u):
        try:
            p = urlsplit(u)
            q = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if k not in STRIP]
            return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path, urlencode(q), ""))
        except Exception:
            return u
    norm_pv = {norm(u): n for u, n in url_to_pv.items()}
    for c in cards:
        u = c.get("url") or ""
        if u:
            c["pv"] = norm_pv.get(norm(u), 0)


def inject_archive_banners(out_dir: str, dry_run: bool = False) -> int:
    """给已归档的公众号碎片页顶部插入归档提示，指向融合后的新文。

    幂等：已含 ARCHIVE_FLAG 的页直接跳过。
    必须在 sync_subpages() 之后调用 —— sync 会用上游原始版覆盖本站产物。
    失败不阻断构建。
    """
    import re as _re

    ARCHIVE_FLAG = "v2-archive-banner"
    BANNER_RE = _re.compile(r'<div class="v2-archive-banner".*?</div>', _re.S)

    # 横幅标题按目标文动态取，避免文案写死。
    # ⚠️ 必须在函数内构建：MERGED_MP_CARDS 定义在文件更下方，模块级引用会 NameError。
    _TITLE_BY_URL = {c["url"]: "《" + c["title"] + "》" for c in MERGED_MP_CARDS}

    if not ARCHIVED_MP_URLS or not os.path.isdir(out_dir):
        return 0
    done = skipped = 0
    for url, target in ARCHIVED_MP_URLS.items():
        name = url.rsplit("/", 1)[-1]
        fpath = os.path.join(out_dir, name)
        if not os.path.isfile(fpath):
            continue
        try:
            with open(fpath, "r", encoding="utf-8") as fh:
                html = fh.read()
        except Exception:                                        # noqa: BLE001
            continue
        if ARCHIVE_FLAG in html:
            skipped += 1
            continue
        # 去重：清掉旧 banner 后重建
        html = BANNER_RE.sub("", html)
        banner = (
            '<div class="v2-archive-banner" style="'
            'max-width:860px;margin:14px auto 0;padding:10px 14px;'
            'border-radius:10px;font-size:13px;line-height:1.7;'
            'background:color-mix(in srgb, var(--v2-amber) 12%, transparent);'
            'border:1px solid color-mix(in srgb, var(--v2-amber) 34%, transparent);'
            'color:var(--v2-ink);">'
            '<b>本文已归档</b>：内容已合并进 '
            '<a href="' + target + '" style="color:var(--v2-accent);'
            'text-decoration:underline;">'
            + _TITLE_BY_URL.get(target, "合并后的完整版") + '</a>，'
            '建议直接阅读合并后的完整版。'
            '</div>'
        )
        if "<body" not in html:
            continue
        new_html = _re.sub(r"(<body[^>]*>)", r"\1" + banner, html, count=1)
        if new_html == html:
            continue
        if dry_run:
            done += 1
            continue
        try:
            tmp = fpath + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.write(new_html)
            os.replace(tmp, fpath)
            done += 1
        except Exception as _e:                                 # noqa: BLE001
            log("warn: 归档横幅注入失败 %s（%s）" % (name, type(_e).__name__))
    log("归档横幅：注入 %d，跳过已有 %d" % (done, skipped))
    return done


def inject_pv_badges(out_dir: str, dry_run: bool = False) -> int:
    """在子页 <head> 尾插入 <div class="v2-pv-badge">👁 N</div>（幂等）。

    数据源：aihot.news_stat SUM(pv) JOIN news_item，按 url 建 dict。
    构建时一次性查完。未查到 PV 的文章不注入（保持原样）。
    失败不阻断构建：任何异常仅 log warn 并返回 0。
    """
    import hashlib
    import os as _os
    import re as _re
    from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

    # ---- 从 PG 查 PV ----
    pv_by_url = {}
    conn = None
    try:
        conn = pg_connect()
        if conn is not None:
            with conn.cursor() as cur:
                cur.execute(f"""
                    SELECT ni.url, SUM(ns.pv)
                    FROM {SCHEMA}.news_stat ns
                    JOIN {SCHEMA}.news_item ni ON ni.url_hash = ns.url_hash
                    GROUP BY ni.url
                    HAVING SUM(ns.pv) > 0
                """)
                for u, pv in cur.fetchall():
                    pv_by_url[u] = int(pv or 0)
    except Exception as exc:                                    # noqa: BLE001
        log("warn: PV 徽章查询失败 %s（跳过注入）" % type(exc).__name__)
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:                                    # noqa: BLE001
                pass

    if not pv_by_url:
        log("PV 徽章：无 PV 数据，跳过注入")
        return 0

    # ---- 归一化 URL 查表 ----
    STRIP = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "from", "sn"}
    def norm(u: str) -> str:
        try:
            p = urlsplit(u)
            q = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if k not in STRIP]
            return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path, urlencode(q), ""))
        except Exception:                                        # noqa: BLE001
            return u
    norm_pv = {norm(u): n for u, n in pv_by_url.items()}

    # 2026-10-21 修复：原正则 r'<div class="v2-pv-badge">[^<]*</div>' 只匹配
    # 「无属性」徽章，而实际注入的徽章带 style="..."（见下方 badge 变量），
    # 导致幂等判据永不命中。上游存在的页每轮被 sync_subpages 覆盖回干净态
    # 所以无害；但 8 篇 mp-20261014-*-guide 融合长文上游不存在、产物永不被
    # 覆盖，于是每轮构建叠加一次，累积到 489 个徽章（体积 513-543KB）。
    # 现放宽为匹配 class 后跟任意属性，并把内联样式一并吃掉。
    BADGE_RE = _re.compile(
        r'<div class="v2-pv-badge"[^>]*>.*?</div>', _re.S)
    injected = skipped = cleaned = 0

    if not _os.path.isdir(out_dir):
        return 0

    for name in sorted(_os.listdir(out_dir)):
        if not name.endswith(".html") or name == "index.html":
            continue
        fpath = _os.path.join(out_dir, name)
        if not _os.path.isfile(fpath):
            continue
        # URL 是 /web/<filename>
        url = "/web/" + name
        pv = norm_pv.get(url)
        if not pv:
            continue
        try:
            with open(fpath, "r", encoding="utf-8") as fh:
                html = fh.read()
        except Exception:                                        # noqa: BLE001
            continue
        # 幂等：已有则跳过（2026-10-21：若历史累积了多个，先全部剥掉再注入 1 个）
        _found = BADGE_RE.findall(html)
        if _found:
            if len(_found) > 1:
                html = BADGE_RE.sub('', html)      # 清掉全部历史累积
                cleaned += 1
            else:
                skipped += 1
                continue
        # 徽章（右上角固定定位，深浅主题都可用）
        badge = (
            '<div class="v2-pv-badge" style="position:fixed;top:64px;right:12px;'
            'z-index:99;font-size:12px;padding:4px 10px;border-radius:12px;'
            'background:rgba(30,41,59,.72);color:#f1f5f9;'
            'border:1px solid rgba(99,102,241,.4);backdrop-filter:blur(6px);'
            'font-variant-numeric:tabular-nums;pointer-events:none;">'
            '&#x1f441; ' + str(pv) + '</div>'
        )
        # 在 </head> 之前插入
        if "</head>" not in html:
            continue
        new_html = html.replace("</head>", badge + "</head>", 1)
        if dry_run:
            injected += 1
            continue
        try:
            tmp = fpath + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.write(new_html)
            _os.replace(tmp, fpath)
            injected += 1
        except Exception as exc:                                 # noqa: BLE001
            log("warn: 注入 pv 徽章失败 %s（%s）" % (name, type(exc).__name__))

    log("PV 徽章：注入 %d，跳过已有 %d，清理重复 %d"
        % (injected, skipped, cleaned))
    return injected


def _build_css_extras(web_dir: str, out_dir: str, dry_run: bool = False) -> int:
    """生成 v2-extras.css（#465）：stats.css + rank.css + search.css 拼接，各段带页眉。

    幂等：源文件 mtime/size 未变且产物存在则跳过（返回 0）；
    首次或源变则重写（返回 1）。失败返回 None（调用方记 WARN，不阻断构建）。
    src 为 None 时（调用方已把 out_dir 当 web_dir）返回 None 跳过。
    """
    import shutil as _sh
    parts = []
    for name in CSS_EXTRAS_SOURCES:
        src = os.path.join(web_dir, name)
        if not os.path.isfile(src):
            log(f"WARN CSS 合并件缺源 {name}——v2-extras.css 跳过")
            return None
        try:
            with open(src, "r", encoding="utf-8") as fh:
                body = fh.read()
        except OSError as exc:
            log(f"WARN CSS 合并件读源失败 {name}（{type(exc).__name__}）")
            return None
        parts.append(f"/* ===== {name}  合并自 /web/{name}（#465 P2-C）===== */\n" + body)
    merged = "\n\n".join(parts) + "\n"
    dst = os.path.join(out_dir, CSS_EXTRAS_NAME)
    changed = True
    if os.path.isfile(dst):
        try:
            with open(dst, "r", encoding="utf-8") as fh:
                if fh.read() == merged:
                    changed = False
        except OSError:
            changed = True
    if changed and not dry_run:
        tmp = dst + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(merged)
        os.replace(tmp, dst)
    return 1 if changed else 0


def sync_v2_only_subpages(out_dir: str, dry_run: bool = False) -> int:
    """把 web/ 下「v2 独有融合长文」同步到产物（2026-10-21 新增）。

    这 8 篇 mp-20261014-*-guide 是本站独有的融合长文，上游
    /var/www/aihot-daily 不存在 → sync_subpages() 永远不碰它们。
    此前它们既不在上游、也不在 STATIC_ASSETS，产物永不被覆盖，导致：
      ① 真源 web/ 的修改永远进不了产物（双11 内容更新丢失的真因）；
      ② PV 徽章幂等判据失效时，每轮构建叠加一层徽章，累积到 489 个。

    调用时机必须在 inject_pv_badges() 之前，否则刚注入的徽章会被
    这里的干净真源覆盖掉。

    判据说明（关键）：产物 = 真源 + 注入层，所以「产物 size 更大、
    mtime 更新」是常态，不能用 size/mtime 直接比较。这里用 manifest
    记录上次同步时真源的 mtime_ns+size 指纹，只有指纹变化才同步。
    manifest 放仓库目录而非产物目录，避免被公网下载。
    """
    import json
    import shutil

    web_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")
    if not os.path.isdir(web_dir):
        log("WARN v2 独有子页源目录缺失：%s" % web_dir)
        return 0

    manifest_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        ".v2only_sync_manifest.json")
    manifest = {}
    if os.path.isfile(manifest_path):
        try:
            with io.open(manifest_path, encoding="utf-8") as fh:
                manifest = json.load(fh)
        except (ValueError, OSError):
            manifest = {}

    os.makedirs(out_dir, exist_ok=True)
    copied = skipped = 0
    for name in V2_ONLY_SUBPAGES:
        src = os.path.join(web_dir, name)
        dst = os.path.join(out_dir, name)
        if not os.path.isfile(src):
            log("WARN v2 独有子页源缺失：%s" % name)
            continue
        try:
            ss = os.stat(src)
            fp = "%d:%d" % (ss.st_mtime_ns, ss.st_size)
            # 真源指纹未变且产物存在 → 跳过
            if manifest.get(name) == fp and os.path.isfile(dst):
                skipped += 1
                continue
            if dry_run:
                copied += 1
                continue
            tmp = dst + ".tmp"
            shutil.copy2(src, tmp)
            os.replace(tmp, dst)
            manifest[name] = fp
            copied += 1
        except OSError as exc:                                  # noqa: BLE001
            log("WARN v2 独有子页同步失败 %s（%s）" % (name, type(exc).__name__))
    if not dry_run and copied:
        try:
            tmpm = manifest_path + ".tmp"
            with io.open(tmpm, "w", encoding="utf-8") as fh:
                fh.write(json.dumps(manifest, ensure_ascii=False,
                                    indent=2, sort_keys=True))
            os.replace(tmpm, manifest_path)
        except OSError as exc:                                  # noqa: BLE001
            log("WARN manifest 写入失败（%s）" % type(exc).__name__)
    log("v2 独有子页同步：新增/更新 %d，跳过未变 %d（共 %d）"
        % (copied, skipped, len(V2_ONLY_SUBPAGES)))
    return copied

def sync_static_assets(out_dir: str, dry_run: bool = False) -> int:
    """把 web/ 下的站点静态资源同步到 OUT_DIR（幂等、原子替换）。"""
    import shutil

    web_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")
    if not os.path.isdir(web_dir):
        log(f"WARN 静态资源目录缺失：{web_dir}")
        return 0
    os.makedirs(out_dir, exist_ok=True)
    copied = skipped = 0
    for name in STATIC_ASSETS:
        src = os.path.join(web_dir, name)
        dst = os.path.join(out_dir, name)
        if not os.path.isfile(src):
            log(f"WARN 静态资源缺失：{name}")
            continue
        try:
            ss = os.stat(src)
            if os.path.exists(dst):
                ds = os.stat(dst)
                if ds.st_size == ss.st_size and ds.st_mtime >= ss.st_mtime:
                    skipped += 1
                    continue
            if dry_run:
                copied += 1
                continue
            tmp = dst + ".tmp"
            shutil.copy2(src, tmp)
            os.replace(tmp, dst)
            copied += 1
        except OSError as exc:                                   # noqa: BLE001
            log(f"WARN 静态资源同步失败 {name}（{type(exc).__name__}）")
    if copied or skipped:
        log(f"静态资源同步：新增/更新 {copied}，跳过未变 {skipped}（共 {len(STATIC_ASSETS)}）")
    # #465 P2-C：合并功能 CSS → v2-extras.css（幂等：源文件未变则不重写）
    _merged = _build_css_extras(web_dir, out_dir, dry_run=dry_run)
    if _merged is not None:
        log(f"CSS 合并件：{'生成' if _merged else '未变'} {CSS_EXTRAS_NAME}（{CSS_EXTRAS_SOURCES}）")
    # SW 版本号注入：源文件 web/sw.js 里 SW_VER = '__VER__' 是占位符，
    # 构建产物目录里的 sw.js 必须替换成当天戳，才能触发 activate 清旧缓存。
    # 不替换则 SW_CACHE 恒为 'aihot-v2-__VER__'，用户永远拿到首装时的缓存快照。
    # ⚠️ 必须用 datetime.now()：date.today() 无时分，%H%M 恒为 0000，
    # SW_VER 永不变化 → SW 缓存名不变 → 用户端永远拿旧 ASSETS。
    _stamp = datetime.datetime.now().strftime("%Y%m%d%H%M")
    _sw_dst = os.path.join(out_dir, "sw.js")
    if os.path.isfile(_sw_dst):
        try:
            with open(_sw_dst, "r", encoding="utf-8") as _f:
                _sw = _f.read()
            if "__VER__" in _sw:
                _new = _sw.replace("__VER__", _stamp)
                with open(_sw_dst, "w", encoding="utf-8") as _f:
                    _f.write(_new)
                log(f"sw.js __VER__ 已替换为 {_stamp}")
        except OSError as _e:
            log(f"WARN sw.js __VER__ 替换失败: {_e}")
    return copied


def write_cat_report(report: dict, dry_run: bool = False) -> None:
    """F5 归类报表（build_v2.py 内新增，2026-10-15）。

    输出未归类清单 / 各子类分布 / 主次主题映射到
    /opt/aihot-v2/build-reports/cat-report.json（**站点根之外**，不对外可访问；
    与 STATE_DIR 同理——报表含内链与统计细节，绝不进 Web 根）。

    原子写：tmp + os.replace；任一步异常只记 WARN，不影响主构建（报表是
    运维辅助产物，不是站点可用性的一部分）。
    """
    if dry_run:
        log("（dry-run）归类报表未写出；未归类 %d 篇 / 子类 %d 个"
            % (len(report.get("unmatched") or []), len(report.get("sub_counts") or {})))
        return
    try:
        rdir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "build-reports")
        os.makedirs(rdir, exist_ok=True)
        dst = os.path.join(rdir, "cat-report.json")
        tmp = dst + ".tmp"
        with io.open(tmp, "w", encoding="utf-8") as fh:
            json.dump(report, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, dst)
        log("归类报表写出 %s" % dst)
    except OSError as exc:                                       # noqa: BLE001
        log("WARN 归类报表写出失败 %s" % type(exc).__name__)


def sync_subpages(upstream_dir: str, out_dir: str, dry_run: bool = False) -> int:
    import shutil

    if not os.path.isdir(upstream_dir):
        return 0
    os.makedirs(out_dir, exist_ok=True)
    copied = skipped = 0
    # 上游工作副本里的 _bak_* 等以下划线开头的文件属于构建备份，
    # 不进入 Web 根：既不污染线上目录，也不会被主题注入/搜索索引误收。
    # 2026-10-20：跳过 URL 编码文件名（%E4%B8%AD文名的重复副本，如
    # 10-%E9%AD%94...html）——它们与中文名正式页完全重复，
    # 同时会让 sitemap 产生两个互相竞争的 loc。
    names = [n for n in os.listdir(upstream_dir)
             if (n.endswith(".html") and n not in ("index.html", "home.html")
                 and n not in DEBUG_EXCLUDE and n[0] != "_" and "%" not in n)
             or n == "favicon.ico"]
    for name in names:
        src = os.path.join(upstream_dir, name)
        dst = os.path.join(out_dir, name)
        if not os.path.isfile(src):
            continue
        try:
            ss = os.stat(src)
            if os.path.exists(dst):
                ds = os.stat(dst)
                # 增量：大小一致且不比上游旧则跳过
                if ds.st_size == ss.st_size and ds.st_mtime >= ss.st_mtime:
                    skipped += 1
                    continue
            if dry_run:
                copied += 1
                continue
            tmp = dst + ".tmp"
            shutil.copy2(src, tmp)
            os.replace(tmp, dst)
            copied += 1
        except OSError as exc:                                   # noqa: BLE001
            log(f"warn: 同步子页失败 {name}（{type(exc).__name__}）")
    log(f"子页同步：新增/更新 {copied}，跳过未变 {skipped}（候选 {len(names)}）")
    return copied


def _ensure_subpage_theme(out_dir: str, dry_run: bool = False, force: bool = False) -> None:
    """子页同步后立即重注入主题层（topbar / FAB / 主题切换）。

    必要性：sync_subpages() 用上游原始版覆盖本站产物，被覆盖的页
    data-v2-topbar 与 <!--v2themelayer--> 都会丢失。若只依赖
    aihot-theme-inject.timer（10 分钟一轮）补注入，则每次 build 后
    存在最长 10 分钟的窗口：子页无返回栏/FAB，QA 的 I1 判据会
    在这期间抽到 tb0/fab0 而误报。此处在同一构建内立即补齐。
    """
    if dry_run:
        return
    import subprocess
    patcher = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           'patch_subpages_theme.py')
    if not os.path.isfile(patcher):
        log('warn: 找不到 patch_subpages_theme.py，跳过子页主题注入')
        return
    try:
        # 2026-10-20：彻底规避 .pyc 同秒失效坑——同一秒内改源码时 mtime+size 判据失效，
        # 子进程静默加载旧字节码（现象：源码 grep 有规则、页面注入层 grep 没有）。
        # 注入前先删目标模块的 .pyc，并以 -B 运行（不再产生新 .pyc）。
        try:
            _pyc = os.path.join(os.path.dirname(patcher), '__pycache__')
            if os.path.isdir(_pyc):
                for _f in os.listdir(_pyc):
                    if _f.startswith('patch_subpages_theme') and _f.endswith('.pyc'):
                        try:
                            os.remove(os.path.join(_pyc, _f))
                        except OSError:
                            pass
        except OSError:
            pass
        _cmd = [sys.executable, '-B', patcher, out_dir]
        if force:
            _cmd.append('--force')
        r = subprocess.run(_cmd,
                           capture_output=True, text=True, timeout=300)
        tail = (r.stdout or '').strip().splitlines()
        log('子页主题注入：' + (tail[-1] if tail else '无输出'))
        if r.returncode != 0:
            log('warn: 子页主题注入返回 %s：%s'
                % (r.returncode, (r.stderr or '').strip()[:200]))
    except Exception as exc:                                # noqa: BLE001
        # 注入失败不阻断构建：index.html 已产出，站点仍可用，
        # timer 会在下一轮补注入。
        log('warn: 子页主题注入异常（%s），不阻断构建' % type(exc).__name__)
