# -*- coding: utf-8 -*-
"""N8 部署补丁：给远程 build_v2.py 追加 3 条新卡 + 10 条归档映射。
用法：python3 patch_build_v2_n8.py <build_v2.py路径>
先本地对下载的副本执行 + ast.parse 校验，再对远程执行。
"""
import sys, ast

def patch(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()

    # ---- 1) MERGED_MP_CARDS 末尾追加 3 条 ----
    anchor_cards = """        "day": "2026-10-14",
        "is_feature": True,
    },
]"""
    new_cards = """        "day": "2026-10-14",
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
]"""
    assert anchor_cards in text, "anchor_cards not found"
    text = text.replace(anchor_cards, new_cards, 1)

    # ---- 2) ARCHIVED_MP_TITLES 末尾追加 10 条 ----
    # 用 N9 组的最后一条做锚点
    anchor_titles = """    "/web/mp-20261009-ai-replace-jobs.html":
        "/web/mp-20261014-workplace-guide.html",
}"""
    # 但 titles dict 的锚点用最后一条标题条目
    anchor_titles_end = """    "/web/mp-20261013-d11-winter-clothing.html": "双11 冬装怎么买：羽绒服充绒量、雪地靴、保暖内衣的价格带我都摊开了",
}"""
    new_titles = """    "/web/mp-20261013-d11-winter-clothing.html": "双11 冬装怎么买：羽绒服充绒量、雪地靴、保暖内衣的价格带我都摊开了",
    "/web/mp-20261008-ai-phone-buy-guide.html": "2026年10月买手机：三档预算 12 款闭眼入清单，国补+双11还能再省 500",
    "/web/mp-20261008-ai-kphone-compare.html": "用 AI 横评 2026 年 10 月千元机：4 款闭眼入名单，别再瞎买了",
    "/web/mp-20261008-ai-smartwatch-guide.html": "2026年10月买手表手环：三档预算 10 款闭眼入清单，先看你用什么手机再掏钱",
    "/web/mp-20261008-ai-idle-resale.html": "别再把闲置白送人了：用 AI 10 分钟估价、写文案，挂上去就回血",
    "/web/mp-20261007-ai-autumn-allergy.html": "10 月秋敏季别硬扛：用 AI 5 分钟做一份「秋敏档案」——症状、用药、挂科一次盘清",
    "/web/mp-20261008-ai-sleep-reset.html": "假期把生物钟搞乱了？用 AI 3 天把它「调回班表」",
    "/web/mp-20261009-ai-winter-break-plan.html": "用 AI 给娃排 30 天寒假表，我把踩过的坑都写出来了",
    "/web/mp-20261007-ai-wifi-optimize.html": "家里 Wi-Fi 老卡老掉线？用 AI 10 分钟把全屋网络盘明白",
    "/web/mp-20261007-ai-phone-account-cleanup.html": "手机装了 137 个 App，90% 都在吃灰——用 AI 10 分钟给全家账号做一次「体检」",
    "/web/mp-20261009-ai-wechat-collection.html": "微信收藏夹就是个「数字坟场」——用 AI 半天把它救活：能用的留，该扔的扔",
}"""
    assert anchor_titles_end in text, "anchor_titles_end not found"
    text = text.replace(anchor_titles_end, new_titles, 1)

    # ---- 3) ARCHIVED_MP_URLS 末尾追加 10 条 ----
    anchor_urls_end = """    "/web/mp-20261009-ai-replace-jobs.html":
        "/web/mp-20261014-workplace-guide.html",
}"""
    new_urls = """    "/web/mp-20261009-ai-replace-jobs.html":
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
    "/web/mp-20261007-ai-autumn-allergy.html":
        "/web/mp-20261014-health-rhythm-guide.html",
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
}"""
    assert anchor_urls_end in text, "anchor_urls_end not found"
    text = text.replace(anchor_urls_end, new_urls, 1)

    # ast 校验
    ast.parse(text)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("PATCH OK:", path)
    print("merged cards:", text.count('"/web/mp-20261014-'))
    print("archived titles:", text.count('"/web/mp-202610'))
    return True

if __name__ == "__main__":
    patch(sys.argv[1])
