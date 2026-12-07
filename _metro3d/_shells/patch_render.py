#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""在 render.py 三处补 3 个新聚合壳：APP_ICONS 图标 + DIY_ARTICLES 卡片。

为什么必须三处同步（漏一处就出问题）：
  ① APP_ICONS：没有图标，`_card()` 走 else 分支只出 chip，卡片头部样式会与其它应用不一致；
  ② DIY_APP_CATS：`render_diy_all()` 第 558-559 行有硬断言
     `assert cat_urls == {a["url"] for a in primary}`，漏了直接构建失败；
     该数据已通过 patch_classify.py 写入 build_v2/diy_classify.json（唯一源），此处不再改；
  ③ DIY_ARTICLES：没有卡片条目，分类里有 url 但页面上根本不出卡 → 仍是孤岛。

图标风格：32×32 viewBox、fill=none、stroke=currentColor、stroke-width 1.8~1.9，
与既有 icons 完全一致（颜色随 accent 变量走，深浅主题自适应）。
"""
import re
import shutil
import sys
import time

PATH = "build_v2/render.py"

ICONS = {
    "/web/inquiry/": (
        "    # 假设检验场：靶环 + 探针尖 + 到期结算的对勾（可证伪三件套）\n"
        "    \"/web/inquiry/\": ('<svg viewBox=\"0 0 32 32\" fill=\"none\" stroke=\"currentColor\" '\n"
        "        'stroke-width=\"1.8\" stroke-linecap=\"round\" stroke-linejoin=\"round\">'\n"
        "        '<circle cx=\"15\" cy=\"11\" r=\"8\"/><circle cx=\"15\" cy=\"11\" r=\"3.2\" opacity=\"0.75\"/>'\n"
        "        '<path d=\"M9.6 16.4L4 27\"/><path d=\"M4 27l1.2-3.6M4 27l3.6-1.2\" opacity=\"0.85\"/>'\n"
        "        '<path d=\"M20.5 24.5l2.6 2.6 5-5.4\" stroke-width=\"2\"/>'\n"
        "        '</svg>'),\n"
    ),
    "/web/audit/": (
        "    # 人生审计台：仪表盘 + 指针 + 偏航夹角（摩擦/偏航/账本同台）\n"
        "    \"/web/audit/\": ('<svg viewBox=\"0 0 32 32\" fill=\"none\" stroke=\"currentColor\" '\n"
        "        'stroke-width=\"1.8\" stroke-linecap=\"round\" stroke-linejoin=\"round\">'\n"
        "        '<path d=\"M5 23a11 11 0 1 1 22 0\"/>'\n"
        "        '<path d=\"M16 23l6.5-7.5\" stroke-width=\"2\"/>'\n"
        "        '<circle cx=\"16\" cy=\"23\" r=\"2\" fill=\"currentColor\" stroke=\"none\"/>'\n"
        "        '<path d=\"M8 27h6M18 27h6\" opacity=\"0.6\"/>'\n"
        "        '</svg>'),\n"
    ),
    "/web/chronicle/": (
        "    # 叙事编年：书脊 + 章节折线 + 地层横纹（故事弧线与沉积同源）\n"
        "    \"/web/chronicle/\": ('<svg viewBox=\"0 0 32 32\" fill=\"none\" stroke=\"currentColor\" '\n"
        "        'stroke-width=\"1.8\" stroke-linecap=\"round\" stroke-linejoin=\"round\">'\n"
        "        '<path d=\"M7 4h13l5 5v19H7z\"/><path d=\"M20 4v5h5\" opacity=\"0.75\"/>'\n"
        "        '<path d=\"M11 14h9M11 18h6\" opacity=\"0.7\"/>'\n"
        "        '<path d=\"M10 23c2-1.4 4-1.4 6 0s4 1.4 6 0\" opacity=\"0.9\"/>\n"
        "        '</svg>'),\n"
    ),
}

CARDS = [
    ("inquiry", "假设检验场 INQUIRY：可证伪、敢结算，把信念放到实验台上",
     27.2,
     "把三台「验证信念」的仪器收进一处：<b>PROBE 探针</b>把「我应该能…」写成可证伪的实验，"
     "先定判据、到期解盲，专治事后找理由；<b>TRIAL 试</b>把生活疑问做成 N-of-1 个人随机试验，"
     "AB 双组随机分块，敢在证据不足时直接说「证据不足」；<b>HERESY 异端</b>给自己坚信的信条做尸检，"
     "算可证伪性评分与信念半衰期，指出哪些已经死了却仍在替你做决策。"
     "三者共用同一套判准——<b>可证伪、到期结算、允许被判负</b>。tab 切换、独立打开，"
     "零依赖单文件，数据只存本机浏览器。"),
    ("audit", "人生审计台 AUDIT：摩擦力、偏航角、人情账、影响力场，四台仪器同屏",
     27.3,
     "把四台「审计日常损耗」的仪器收进一处：<b>FRICTION 摩擦</b>给每一次「想做却没做」算摩擦系数，"
     "起动/执行/退出三型分离，算出涩点榜与润滑剂 ROI；<b>DRIFT 漂</b>把「当初要去的方向」与"
     "「实际在走的路」的夹角算出来，偏航角度化；<b>PACTS 协定</b>把借的钱、帮的忙、发过的誓记成"
     "可追踪账本，用双向清算与洛伦兹 Gini 判断这段关系是否单向消耗；<b>HALO 光环</b>把影响力当成"
     "可测量的场，光环半径 = 净能量流，谁在滋养你、谁在掏空你一图看完。"
     "四者共用双向记账与系数矩阵。tab 切换、独立打开，零依赖单文件，数据只存本机浏览器。"),
    ("chronicle", "叙事编年 CHRONICLE：你讲给自己听的那个故事，还成立吗",
     27.4,
     "把四台「审读自己的叙述」的引擎收进一处：<b>SAGA 传</b>把人生当一本书写，审计救赎/污染序列、"
     "连贯度四维与七种故事形状贴合度，并给一个可被打脸的下一章外推；<b>FOSSIL 化石</b>把人生错误"
     "按阶段沉积成地层，跨层做同模式指纹匹配——这个 bug 是否已在多个地层重演；<b>IDIOM 语纹</b>"
     "把你写下的每个字当成指纹，看用词与句法如何随状态漂移；<b>PROXY 替</b>审计指标本身，"
     "双值记账（替身 m 与真身 g）、腐化四型、叛变时刻与反指标处方。"
     "四者都在问同一件事：你用来解释自己的那套说法还站得住吗。"
     "tab 切换、独立打开，零依赖单文件，数据只存本机浏览器。"),
]


def main():
    src = open(PATH, encoding="utf-8").read()
    orig = src
    report = []

    # ---------- ① APP_ICONS ----------
    icon_anchor = '    # 频谱：谐振波纹 + 误差折线（双谱同台）\n'
    if icon_anchor not in src:
        print("ERROR: 找不到 APP_ICONS 锚点", file=sys.stderr)
        return 1
    add_icons = ""
    for url, blk in ICONS.items():
        if '"%s":' % url in src.split("DIY_ARTICLES")[0]:
            report.append("icon skip: %s" % url)
        else:
            add_icons += blk
    if add_icons:
        src = src.replace(icon_anchor, add_icons + icon_anchor, 1)
        report.append("icons added: 3")

    # ---------- ② DIY_ARTICLES 卡片 ----------
    card_anchor = '  {\n    "chip": "AI 应用",\n    "name": "频谱 SPECTRUM：人生节律与预测误差，同一台频谱仪里看",'
    if card_anchor not in src:
        print("ERROR: 找不到卡片锚点（频谱卡片）", file=sys.stderr)
        return 1

    add_cards = ""
    for slug, name, prio, desc in CARDS:
        url = "/web/%s/" % slug
        # 幂等：卡片区已含该 url 则跳过
        if '"url": "%s"' % url in src:
            report.append("card skip: %s" % url)
            continue
        add_cards += (
            '  {\n'
            '    "chip": "AI 应用",\n'
            '    "name": "%s",\n'
            '    "url": "%s",\n'
            '    "desc": "%s",\n'
            '    "priority": %s\n'
            '  },\n' % (name, url, desc, prio)
        )
    if add_cards:
        src = src.replace(card_anchor, add_cards + card_anchor, 1)
        report.append("cards added: 3")

    if src == orig:
        print("无需改动（已全部存在）")
        return 0

    shutil.copy2(PATH, "/root/render.py.bak-orphanfix-%s" % time.strftime("%Y%m%d-%H%M%S"))
    open(PATH, "w", encoding="utf-8").write(src)
    print("\n".join(report))

    import py_compile
    try:
        py_compile.compile(PATH, doraise=True)
        print("py_compile: OK")
    except Exception as e:
        print("py_compile FAILED: %s" % e, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())