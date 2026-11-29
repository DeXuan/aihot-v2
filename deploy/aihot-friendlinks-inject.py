#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""aihot-friendlinks-inject.py
把「友情链接」（个人项目站点群）注入 AI 每日晨报站两个页面：
  - /var/www/aihot-daily/home.html  （/web/ 主入口，SPA，复用 .hub/.hub-tile 样式）
  - /var/www/aihot-daily/index.html （归档门户页，复用 .section/.money-grid/.card 样式）
幂等（以 id="friendlinks" 为标记），由 systemd path 单元在页面重建后自动触发。
2026-09-21 更新：机队体检→PhotoVault；删 openclaw9 巡检；政企履约平台→（新）；东区项目总览→（旧）；新增「AI 每日晨报（新版 · 预览）」→ 9006
"""
import io
import os
import html as _html
import datetime

WEB = os.environ.get("AIHOT_WEB_ROOT", "/var/www/aihot-daily")
MARK = 'id="friendlinks"'

# (名称, 说明, 链接, 图标字, 分类chip)
LINKS = [
    ("服务器资源监控", "机队 9 台设备资源看板 · 每 2 分钟自动采集", "https://恭喜发财888.cn:9004/srmon/", "监", "看板"),
    ("个人基金数据看板（重构版）", "基金持仓实时看板 · 2026-08 重构", "https://恭喜发财888.cn:9003/web", "基", "看板"),
    ("个人基金数据看板（旧版）", "早期版本 · 存档对照", "https://恭喜发财888.cn:8686/web", "旧", "看板"),
    ("AI 每日晨报", "本站 · AI 资讯每日汇总 + 专题报告", "https://恭喜发财888.cn:9004/web", "报", "本站"),
    ("AI 每日晨报（新版 · 预览）", "9006 重构版 · 时间线布局", "https://恭喜发财888.cn:9006/web", "新", "本站"),
    ("拾惠 · 省钱情报", "外卖比价 · 优惠情报站", "https://恭喜发财888.cn:9004/shihui/", "惠", "本站"),
    ("政企履约平台（新）", "履约相关业务平台", "https://恭喜发财888.cn:5174/web", "履", "平台"),
    ("政企履约平台（旧）", "东区项目汇总看板", "https://恭喜发财888.cn:9999/web", "东", "看板"),
    ("PhotoVault图片管理系统", "设备群健康巡检报告 · 照片管理", "https://恭喜发财888.cn:9001/web", "图", "看板"),
    ("学习乐园", "学习资源平台", "https://恭喜发财888.cn:9002/web", "学", "平台"),
    ("灵魂象限", "灵魂象限分析", "http://111.229.32.106:9005/web", "灵", "分析"),
    ("考试宝题库", "考试题库", "http://111.229.32.106:9007/web", "题", "平台"),
    ("wiznote 为知笔记", "笔记管理", "http://111.229.32.106:9008/web", "笔", "平台"),
]


def home_section():
    tiles = []
    for name, desc, url, ico, _chip in LINKS:
        # 站点原有 CSS 给 .h-name/.h-desc 设了 white-space:nowrap（原磁贴名都短），
        # 内置长标题会撑宽网格造成移动端横向溢出 → 用内联样式覆盖，不动站点 CSS
        wrap = ' style="white-space:normal;overflow-wrap:anywhere;"'
        tiles.append(
            '<a class="hub-tile" href="%s" target="_blank" rel="noopener noreferrer">'
            '<span class="h-ico" aria-hidden="true">%s</span>'
            '<span class="h-tx"><span class="h-name"%s>%s</span><span class="h-desc"%s>%s</span></span></a>'
            % (_html.escape(url), _html.escape(ico), wrap, _html.escape(name), wrap, _html.escape(desc)))
    return (
        '\n  <section class="hub" %s aria-label="友情链接">\n'
        '    <div class="hub-head">\n'
        '      <span class="hub-title">友情链接</span>\n'
        '      <span class="hub-sub">我的个人项目 · 同机部署的兄弟站点 · 点击直达</span>\n'
        '    </div>\n'
        '    <div class="hub-grid">\n      %s\n    </div>\n'
        '  </section>\n' % (MARK, "\n      ".join(tiles)))


def index_section():
    cards = []
    for name, desc, url, _ico, chip in LINKS:
        cards.append(
            '<article class="card"><span class="chip">%s</span>'
            '<h3><a href="%s" target="_blank" rel="noopener noreferrer">%s</a></h3>'
            '<div class="m-meta">%s</div>'
            '<div class="foot"><a class="read" href="%s" target="_blank" rel="noopener noreferrer">打开 ↗</a></div>'
            '</article>' % (_html.escape(chip), _html.escape(url), _html.escape(name),
                            _html.escape(desc), _html.escape(url)))
    return (
        '<section class="section" %s><h2><span class="dot" style="background:var(--s1)"></span>友情链接'
        '<span class="cnt">我的个人项目 · 共 %d 个</span></h2><div class="rule"></div>'
        '<div class="money-grid">%s</div></section>' % (MARK, len(LINKS), "".join(cards)))


def _strip(doc):
    """移除旧的友情链接版块（便于脚本改动后覆盖更新）。"""
    i = doc.find(MARK)
    if i < 0:
        return doc
    start = doc.rfind("<section", 0, i)
    end = doc.find("</section>", i)
    if start < 0 or end < 0:
        return doc
    return doc[:start] + doc[end + len("</section>"):]


def patch_home():
    p = os.path.join(WEB, "home.html")
    if not os.path.exists(p):
        return "home.html missing"
    doc = _strip(io.open(p, encoding="utf-8").read())
    btn = doc.find('<button class="to-top"')
    if btn < 0:
        return "home.html: to-top anchor not found"
    close = doc.rfind("</div>", 0, btn)          # .wrap 的收尾
    if close < 0:
        return "home.html: wrap close not found"
    doc = doc[:close] + home_section() + doc[close:]
    _atomic(p, doc)
    return "home.html: injected"


def patch_index():
    p = os.path.join(WEB, "index.html")
    if not os.path.exists(p):
        return "index.html missing"
    doc = _strip(io.open(p, encoding="utf-8").read())
    end = doc.find("</main>")
    if end < 0:
        return "index.html: </main> not found"
    doc = doc[:end] + index_section() + doc[end:]
    _atomic(p, doc)
    return "index.html: injected"


def _atomic(p, doc):
    try:
        io.open(p + ".bak-links", "w", encoding="utf-8").write(io.open(p, encoding="utf-8").read())
    except OSError:
        pass
    tmp = p + ".tmp"
    io.open(tmp, "w", encoding="utf-8").write(doc)
    os.replace(tmp, p)


def main():
    msgs = [patch_home(), patch_index()]
    print(" | ".join(msgs), "@", datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


if __name__ == "__main__":
    main()
