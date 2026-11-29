#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_theme_layer.py — 主题风格层（data-style）生成器 · 单一数据源

背景
----
站点原本只有「明暗」一个维度（html[data-theme=dark|light]），配色写死在 :root 里。
本轮新增**第二个正交维度**：html[data-style=tech|minimal|warm|pro]（主题风格），
形成 4 风格 × 2 明暗 = 8 套令牌。

为什么用生成器而不是手写 CSS
----------------------------
8 套 × 每套 30+ 令牌 × 2 套命名空间（主站 --v2-* / 子页 --bg-*）≈ 500 个值，
手写必然出现漏项与错色；且「对比度达标」必须逐值实测。
本脚本是**唯一数据源**：
    1. 定义调色板（STYLES）
    2. 逐项做 WCAG 2.1 相对亮度/对比度实测（含 alpha 合成），不达标直接报错退出
    3. 生成主站覆盖层 CSS，按标记幂等写入 web/aihot-v2.css
    4. 生成子页覆盖层 CSS，写入 patch_subpages_theme.py 的 STYLE_LAYER 常量

设计契约（改动前必读）
----------------------
* **只追加、不改原规则**：产物全部写在文件末尾的标记区间内，重复运行幂等。
* **布局令牌全局唯一**：--v2-maxw / --v2-col-w / --v2-block-gap / --v2-day-gap /
  --v2-hero-pad-* / --v2-main-pad-t / --v2-head-h / --v2-sum-lh / --v2-title-fs
  只在 :root 定义，主题层**禁止覆盖** —— 否则风格切换会改变栅格与间距，
  违反「布局结构、组件层级、交互逻辑保持不变」的要求。
  允许随主题变化的只有 `--v2-gap` / `--v2-card-pad`（信息密度），
  且只在 ≥641px 视口生效，移动端密度仍由原有媒体查询控制。
* **tech = 现状**：默认风格取值与原 :root 完全一致，升级零视觉变化。

用法
----
    python tools/gen_theme_layer.py            # 校验 + 写入
    python tools/gen_theme_layer.py --check    # 只校验不写入
"""
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSS_PATH = os.path.join(ROOT, "web", "aihot-v2.css")
PATCH_PATH = os.path.join(ROOT, "patch_subpages_theme.py")

BEGIN = "/* ===== THEME-STYLE-LAYER-BEGIN（由 tools/gen_theme_layer.py 生成，勿手改）===== */"
END = "/* ===== THEME-STYLE-LAYER-END ===== */"

# ---------------------------------------------------------------------------
# 调色板（唯一数据源）
# ---------------------------------------------------------------------------
# 每个 style 含 dark / light 两套。键名对应主站令牌（去掉 --v2- 前缀、连字符改驼峰/下划线）。
# 语义色 4 组（cyan/amber/rose/ok）必须都在各自 -bg 透明底上达标，
# 因为 chip / tag 是「文字色 + 12% 透明底叠在 card 上」，直接拿 card 当底会算错。

SANS = ('-apple-system,BlinkMacSystemFont,"SF Pro Text","PingFang SC",'
        '"HarmonyOS Sans SC","Microsoft YaHei",sans-serif')
MONO = ('ui-monospace,"SF Mono","JetBrains Mono",Menlo,Consolas,monospace')
SERIF = ('"Noto Serif SC","Source Han Serif SC","Songti SC",Georgia,'
         '"Times New Roman",serif')
PRO_SANS = ('"IBM Plex Sans","Inter",-apple-system,BlinkMacSystemFont,'
            '"PingFang SC","Microsoft YaHei",sans-serif')

STYLES = {
    # ---------------------------------------------------------------- 1. tech
    "tech": {
        "name": "科技渐变", "icon": "🟣",
        "desc": "蓝紫渐变 · 玻璃质感 · 光晕阴影",
        "github": "radix-ui/themes（Radix Themes）+ shadcn-ui",
        "scene": "默认风格。科技/AI 内容站、产品官网、需要「未来感」与强品牌识别的场景。",
        "dark": dict(
            bg="#101418", bg2="#15191f", card="#171c22", cardhover="#1c222a",
            surface="rgba(255,255,255,.035)", surface2="rgba(255,255,255,.06)",
            ink="#e8ecf1", ink2="#98a3b1", ink3="#7d8899", ink2os="#a8b3c0",
            line="rgba(255,255,255,.09)", linestrong="rgba(255,255,255,.16)",
            accent="#4f8cff",
            # brand 色是按钮/渐变底色，白字在其上必须 ≥4.5。
            # 原 #3b82f6 只有 3.68（14px/600 属小字，阈值 4.5）→ 加深到 blue-600/violet-600
            brand1="#2563eb", brand2="#7c3aed",
            grad="linear-gradient(135deg,#2563eb,#7c3aed)", onaccent="#ffffff",
            cyan="#22d3ee", amber="#e0b055", rose="#f26d6d", ok="#34d399",
            cyanbg="rgba(34,211,238,.12)", cyanline="rgba(34,211,238,.34)",
            amberbg="rgba(224,176,85,.14)", amberline="rgba(224,176,85,.38)",
            rosebg="rgba(242,109,109,.13)", roseline="rgba(242,109,109,.38)",
            okbg="rgba(52,211,153,.12)", okline="rgba(52,211,153,.35)",
            radius="12px", radiussm="8px",
            shadowcard="none", shadowpop="0 16px 40px rgba(0,0,0,.45)",
            headbg="rgba(16,20,24,.72)", codebg="#1a2027",
            # 分类标识色：需与 --v2-on-accent 对比 ≥4.5（tab 选中态文字压在色块上）
            catblue="#2563eb",catviolet="#6d28d9",catamber="#a16207",catgreen="#047857",catcyan="#0e7490",
            font=SANS, fontdisplay="var(--v2-font)",
            h1fs="30px", h2fs="27px", gap="16px", cardpad="16px 16px 14px",
        ),
        "light": dict(
            bg="#f7f8fa", bg2="#eef0f3", card="#ffffff", cardhover="#fbfcfe",
            surface="rgba(0,0,0,.035)", surface2="rgba(0,0,0,.05)",
            ink="#14181d", ink2="#5b6472", ink3="#666f7d", ink2os="#4e5764",
            line="rgba(0,0,0,.08)", linestrong="rgba(0,0,0,.15)",
            accent="#1d4ed8",
            brand1="#2563eb", brand2="#7c3aed",
            grad="linear-gradient(135deg,#2563eb,#7c3aed)", onaccent="#ffffff",
            # chip 真实底色是「10% 语义色叠在白卡上」的浅色片，
            # 直接拿白底算会偏乐观 → 实测后 cyan/rose 需再压深
            cyan="#075e69", amber="#8a5f14", rose="#b52b2b", ok="#0b7a54",
            cyanbg="rgba(7,94,105,.10)", cyanline="rgba(7,94,105,.34)",
            amberbg="rgba(138,95,20,.12)", amberline="rgba(138,95,20,.36)",
            rosebg="rgba(181,43,43,.10)", roseline="rgba(181,43,43,.34)",
            okbg="rgba(11,122,84,.10)", okline="rgba(11,122,84,.34)",
            radius="12px", radiussm="8px",
            shadowcard="none", shadowpop="0 16px 40px rgba(0,0,0,.18)",
            headbg="rgba(247,248,250,.72)", codebg="#f1f3f6",
            # 分类标识色：需与 --v2-on-accent 对比 ≥4.5（tab 选中态文字压在色块上）
            catblue="#1d4ed8",catviolet="#6d28d9",catamber="#92400e",catgreen="#047857",catcyan="#0e7490",
            font=SANS, fontdisplay="var(--v2-font)",
            h1fs="30px", h2fs="27px", gap="16px", cardpad="16px 16px 14px",
        ),
    },
    # ------------------------------------------------------------- 2. minimal
    "minimal": {
        "name": "极简黑白", "icon": "⚪",
        "desc": "近单色 · 零渐变 · 锐利直角 · 大留白",
        "github": "primer/react（GitHub Primer）+ open-props/open-props（Open Props）",
        "scene": "长文阅读、文档/知识库、极客向内容。强调内容本身，去装饰化，印刷品感。",
        "dark": dict(
            bg="#0a0b0c", bg2="#101113", card="#131517", cardhover="#191b1e",
            surface="rgba(255,255,255,.045)", surface2="rgba(255,255,255,.08)",
            ink="#f4f5f7", ink2="#adb3bd", ink3="#8b929d", ink2os="#b6bcc6",
            line="rgba(255,255,255,.13)", linestrong="rgba(255,255,255,.30)",
            accent="#8fb3ea",
            brand1="#e6e9ee", brand2="#b8bfc9",
            grad="linear-gradient(135deg,#e6e9ee,#b8bfc9)", onaccent="#0a0b0c",
            cyan="#8fb8cf", amber="#d8b57e", rose="#e08e8e", ok="#8dc9a8",
            cyanbg="rgba(143,184,207,.14)", cyanline="rgba(143,184,207,.36)",
            amberbg="rgba(216,181,126,.14)", amberline="rgba(216,181,126,.38)",
            rosebg="rgba(224,142,142,.13)", roseline="rgba(224,142,142,.38)",
            okbg="rgba(141,201,168,.13)", okline="rgba(141,201,168,.36)",
            radius="3px", radiussm="2px",
            shadowcard="none", shadowpop="0 14px 34px rgba(0,0,0,.5)",
            headbg="rgba(10,11,12,.82)", codebg="#191b1e",
            # 分类标识色：需与 --v2-on-accent 对比 ≥4.5（tab 选中态文字压在色块上）
            catblue="#7d9ccc",catviolet="#a08fc4",catamber="#c9a86a",catgreen="#7fae94",catcyan="#7fa8b8",
            font=SANS, fontdisplay="var(--v2-font)",
            h1fs="30px", h2fs="26px", gap="18px", cardpad="18px 18px 16px",
        ),
        "light": dict(
            bg="#ffffff", bg2="#f4f5f6", card="#ffffff", cardhover="#fafbfc",
            surface="rgba(0,0,0,.04)", surface2="rgba(0,0,0,.07)",
            ink="#0d0f11", ink2="#4b5158", ink3="#63696f", ink2os="#454b52",
            line="rgba(0,0,0,.13)", linestrong="rgba(0,0,0,.30)",
            accent="#0b5cad",
            brand1="#17191c", brand2="#454b52",
            grad="linear-gradient(135deg,#17191c,#454b52)", onaccent="#ffffff",
            cyan="#0a6572", amber="#7a5310", rose="#a92d26", ok="#0c6b48",
            cyanbg="rgba(10,101,114,.10)", cyanline="rgba(10,101,114,.32)",
            amberbg="rgba(122,83,16,.11)", amberline="rgba(122,83,16,.34)",
            rosebg="rgba(169,45,38,.10)", roseline="rgba(169,45,38,.32)",
            okbg="rgba(12,107,72,.10)", okline="rgba(12,107,72,.32)",
            radius="3px", radiussm="2px",
            shadowcard="none", shadowpop="0 14px 34px rgba(0,0,0,.14)",
            headbg="rgba(255,255,255,.85)", codebg="#f1f2f4",
            # 分类标识色：需与 --v2-on-accent 对比 ≥4.5（tab 选中态文字压在色块上）
            catblue="#2f4858",catviolet="#4a3f63",catamber="#7a5c22",catgreen="#2f5540",catcyan="#26545e",
            font=SANS, fontdisplay="var(--v2-font)",
            h1fs="30px", h2fs="26px", gap="18px", cardpad="18px 18px 16px",
        ),
    },
    # ---------------------------------------------------------------- 3. warm
    "warm": {
        "name": "暖阳纸感", "icon": "🟠",
        "desc": "米纸底色 · 琥珀赤陶 · 衬线标题 · 柔和暖阴影",
        "github": "catppuccin/catppuccin（Latte/Frappé）+ rose-pine/rose-pine + mantinedev/mantine",
        "scene": "生活/消费/省钱薅羊毛类内容、社区博客。降低科技冷感，亲和力与陪伴感最强。",
        "dark": dict(
            bg="#16120f", bg2="#1c1713", card="#211a15", cardhover="#292118",
            surface="rgba(255,228,196,.05)", surface2="rgba(255,228,196,.09)",
            ink="#f7ece0", ink2="#c9b49c", ink3="#a28d74", ink2os="#d3bfa6",
            line="rgba(255,228,196,.13)", linestrong="rgba(255,228,196,.30)",
            accent="#f0a860",
            # 深暖色按钮：深字压在 #c25e3a 上只有 3.96 → 渐变整体提亮，保持暖调
            brand1="#f0a860", brand2="#d97a34",
            grad="linear-gradient(135deg,#f0a860,#d97a34)", onaccent="#2a1a0e",
            cyan="#7fb6a8", amber="#f0a860", rose="#e2705f", ok="#9ec97e",
            cyanbg="rgba(127,182,168,.14)", cyanline="rgba(127,182,168,.36)",
            amberbg="rgba(240,168,96,.14)", amberline="rgba(240,168,96,.38)",
            rosebg="rgba(226,112,95,.13)", roseline="rgba(226,112,95,.38)",
            okbg="rgba(158,201,126,.13)", okline="rgba(158,201,126,.36)",
            radius="14px", radiussm="10px",
            shadowcard="0 2px 10px rgba(60,36,16,.28)",
            shadowpop="0 16px 40px rgba(40,24,10,.5)",
            headbg="rgba(22,18,15,.78)", codebg="#241c16",
            # 分类标识色：需与 --v2-on-accent 对比 ≥4.5（tab 选中态文字压在色块上）
            catblue="#7aa5d6",catviolet="#b18fd0",catamber="#e8b06a",catgreen="#93b878",catcyan="#79b8ae",
            font=SANS, fontdisplay=SERIF,
            h1fs="32px", h2fs="27px", gap="18px", cardpad="18px 18px 16px",
        ),
        "light": dict(
            bg="#fbf5ec", bg2="#f4ead9", card="#fffdf8", cardhover="#fdf7ee",
            surface="rgba(90,58,26,.05)", surface2="rgba(90,58,26,.09)",
            ink="#2b211a", ink2="#6b5847", ink3="#7d6653", ink2os="#5d4c3c",
            line="rgba(90,58,26,.14)", linestrong="rgba(90,58,26,.28)",
            accent="#a04d10",
            # 纸感浅色下用深赤陶按钮：浅字在 #d97a34 上仅 2.98 → 压深到 #a04d10/#8a3a1e
            brand1="#a04d10", brand2="#8a3a1e",
            grad="linear-gradient(135deg,#a04d10,#8a3a1e)", onaccent="#fffaf4",
            cyan="#0f6f63", amber="#8a5a12", rose="#b33424", ok="#356a26",
            cyanbg="rgba(15,111,99,.10)", cyanline="rgba(15,111,99,.32)",
            amberbg="rgba(138,90,18,.11)", amberline="rgba(138,90,18,.34)",
            rosebg="rgba(179,52,36,.10)", roseline="rgba(179,52,36,.32)",
            okbg="rgba(53,106,38,.10)", okline="rgba(53,106,38,.32)",
            radius="14px", radiussm="10px",
            shadowcard="0 2px 10px rgba(120,80,40,.10)",
            shadowpop="0 18px 44px rgba(120,80,40,.22)",
            headbg="rgba(251,245,236,.82)", codebg="#f0e6d6",
            # 分类标识色：需与 --v2-on-accent 对比 ≥4.5（tab 选中态文字压在色块上）
            catblue="#1f5c8a",catviolet="#6b3f86",catamber="#9a5a12",catgreen="#3f6b2e",catcyan="#0f6f63",
            font=SANS, fontdisplay=SERIF,
            h1fs="32px", h2fs="27px", gap="18px", cardpad="18px 18px 16px",
        ),
    },
    # ------------------------------------------------------------------ 4. pro
    "pro": {
        "name": "暗夜专业", "icon": "🔵",
        "desc": "深蓝黑底 · 青绿数据感 · 紧凑密度 · 等宽数字",
        "github": "tokyo-night/tokyo-night（Tokyo Night）+ carbon-design-system/carbon（IBM Carbon g100/g10）",
        "scene": "长时间盯盘/阅读数据、Terminal 爱好者、监控看板风格。信息密度最高、蓝光最低。",
        "dark": dict(
            bg="#0f1420", bg2="#131a28", card="#151c2b", cardhover="#1c2536",
            surface="rgba(120,160,255,.05)", surface2="rgba(120,160,255,.09)",
            ink="#dfe6f2", ink2="#9aa7bd", ink3="#7e8ca3", ink2os="#a7b4c9",
            line="rgba(150,180,255,.12)", linestrong="rgba(150,180,255,.28)",
            accent="#6ea8fe",
            # 深底上走「亮按钮 + 深字」：深字压 #3b6fd4 只有 3.95 → 提亮到 Tokyo Night 主色
            brand1="#7aa2f7", brand2="#4fd1c5",
            grad="linear-gradient(135deg,#7aa2f7,#4fd1c5)", onaccent="#0b1220",
            cyan="#4fd1c5", amber="#e0a458", rose="#f07178", ok="#56d364",
            cyanbg="rgba(79,209,197,.13)", cyanline="rgba(79,209,197,.36)",
            amberbg="rgba(224,164,88,.14)", amberline="rgba(224,164,88,.38)",
            rosebg="rgba(240,113,120,.13)", roseline="rgba(240,113,120,.38)",
            okbg="rgba(86,211,100,.13)", okline="rgba(86,211,100,.36)",
            radius="8px", radiussm="5px",
            shadowcard="none", shadowpop="0 16px 40px rgba(3,7,18,.6)",
            headbg="rgba(15,20,32,.8)", codebg="#111826",
            # 分类标识色：需与 --v2-on-accent 对比 ≥4.5（tab 选中态文字压在色块上）
            catblue="#7aa2f7",catviolet="#bb9af7",catamber="#e0af68",catgreen="#9ece6a",catcyan="#7dcfff",
            font=PRO_SANS, fontdisplay="var(--v2-font)",
            h1fs="27px", h2fs="23px", gap="12px", cardpad="14px 14px 12px",
        ),
        "light": dict(
            bg="#f2f4f8", bg2="#e6eaf1", card="#ffffff", cardhover="#f7f9fc",
            surface="rgba(15,26,43,.05)", surface2="rgba(15,26,43,.09)",
            ink="#0f1a2b", ink2="#4d5a70", ink3="#5f6b7f", ink2os="#43505f",
            line="rgba(15,26,43,.12)", linestrong="rgba(15,26,43,.26)",
            accent="#0f62fe",
            brand1="#0f62fe", brand2="#006d6e",
            grad="linear-gradient(135deg,#0f62fe,#006d6e)", onaccent="#ffffff",
            cyan="#0072a3", amber="#8a5a12", rose="#c1322a", ok="#0f7a52",
            cyanbg="rgba(0,114,163,.10)", cyanline="rgba(0,114,163,.32)",
            amberbg="rgba(138,90,18,.11)", amberline="rgba(138,90,18,.34)",
            rosebg="rgba(193,50,42,.10)", roseline="rgba(193,50,42,.32)",
            okbg="rgba(15,122,82,.10)", okline="rgba(15,122,82,.32)",
            radius="8px", radiussm="5px",
            shadowcard="none", shadowpop="0 16px 40px rgba(7,17,33,.16)",
            headbg="rgba(242,244,248,.8)", codebg="#eef1f6",
            # 分类标识色：需与 --v2-on-accent 对比 ≥4.5（tab 选中态文字压在色块上）
            catblue="#0f62fe",catviolet="#6929c4",catamber="#8e6a00",catgreen="#0e7a3c",catcyan="#00539a",
            font=PRO_SANS, fontdisplay="var(--v2-font)",
            h1fs="27px", h2fs="23px", gap="12px", cardpad="14px 14px 12px",
        ),
    },
}

STYLE_ORDER = ["tech", "minimal", "warm", "pro"]

# ---------------------------------------------------------------------------
# WCAG 2.1 对比度
# ---------------------------------------------------------------------------

def parse_color(c):
    """'#rrggbb' / 'rgba(r,g,b,a)' / 'rgb(...)' → (r,g,b,a)"""
    c = c.strip()
    if c.startswith("#"):
        h = c[1:]
        if len(h) == 3:
            h = "".join(ch * 2 for ch in h)
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (1.0,)
    m = re.match(r"rgba?\(([^)]*)\)", c, re.I)
    if not m:
        raise ValueError("无法解析颜色: %r" % c)
    parts = [p.strip() for p in re.split(r"[,/\s]+", m.group(1)) if p.strip()]
    r, g, b = (float(parts[0]), float(parts[1]), float(parts[2]))
    a = float(parts[3]) if len(parts) > 3 else 1.0
    if a > 1:
        a /= 255.0
    return (r, g, b, a)


def over(fg, bg):
    """fg（可含 alpha）合成到不透明 bg 上 → (r,g,b)"""
    r, g, b, a = fg
    return (r * a + bg[0] * (1 - a),
            g * a + bg[1] * (1 - a),
            b * a + bg[2] * (1 - a))


def lum(rgb):
    def lin(v):
        v = v / 255.0
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(x) for x in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(fg_hex, bg_hex):
    """fg/bg 均可是 '#hex' 或 'rgba(...)'；bg 必须最终不透明。"""
    f = parse_color(fg_hex)
    b = parse_color(bg_hex)
    if b[3] < 1:
        raise ValueError("背景必须不透明: %r" % bg_hex)
    f = over(f, b[:3])
    l1, l2 = lum(f), lum(b[:3])
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def chip_bg(alpha_token, card_hex):
    """chip 的真实底色 = 12% 语义色 叠在 card 上"""
    return over(parse_color(alpha_token), parse_color(card_hex)[:3])


def pairs(t):
    """返回 [(名称, 前景, 背景, 阈值)] —— 背景一律先合成到 card/bg"""
    card, bg = t["card"], t["bg"]
    head = over(parse_color(t["headbg"]), parse_color(bg)[:3])
    head_hex = "#%02x%02x%02x" % tuple(int(round(x)) for x in head)
    surf = over(parse_color(t["surface"]), parse_color(card)[:3])
    surf_hex = "#%02x%02x%02x" % tuple(int(round(x)) for x in surf)
    surf2 = over(parse_color(t["surface2"]), parse_color(card)[:3])
    surf2_hex = "#%02x%02x%02x" % tuple(int(round(x)) for x in surf2)
    out = [
        ("ink/bg", t["ink"], bg, 4.5),
        ("ink/card", t["ink"], card, 4.5),
        ("ink/card-hover", t["ink"], t["cardhover"], 4.5),
        ("ink2/card", t["ink2"], card, 4.5),
        ("ink2/bg", t["ink2"], bg, 4.5),
        ("ink2/surface", t["ink2os"], surf_hex, 4.5),
        ("ink2/surface2", t["ink2os"], surf2_hex, 4.5),
        ("ink3/card", t["ink3"], card, 4.5),
        ("ink3/bg", t["ink3"], bg, 4.5),
        ("accent/card", t["accent"], card, 4.5),
        ("accent/bg", t["accent"], bg, 4.5),
        ("ink/head", t["ink"], head_hex, 4.5),
        ("ink2/head", t["ink2"], head_hex, 4.5),
        ("on-accent/brand1", t["onaccent"], t["brand1"], 4.5),
        ("on-accent/brand2", t["onaccent"], t["brand2"], 4.5),
    ]
    # 分类色块上压着 tab 文字（.v2-tab.is-on），必须与 on-accent 达标。
    # 原有 --v2-cat-amber:#e0b055 配白字只有 1.9，是既存 AA 违规，
    # 主题化后每套风格单独配一组。
    for k in ("catblue", "catviolet", "catamber", "catgreen", "catcyan"):
        out.append(("on-accent/" + k, t["onaccent"], t[k], 4.5))
    for k, bgt, linet in (("cyan", "cyanbg", "cyanline"),
                          ("amber", "amberbg", "amberline"),
                          ("rose", "rosebg", "roseline"),
                          ("ok", "okbg", "okline")):
        c = chip_bg(t[bgt], card)
        out.append(("%s/chip-bg" % k, t[k],
                    "#%02x%02x%02x" % tuple(int(round(x)) for x in c), 4.5))
    return out


def verify(verbose=True):
    bad = []
    report = []
    for sk in STYLE_ORDER:
        for mode in ("dark", "light"):
            t = STYLES[sk][mode]
            for name, fg, bg, thr in pairs(t):
                try:
                    cr = contrast(fg, bg)
                except ValueError as exc:
                    bad.append("%s/%s %s: %s" % (sk, mode, name, exc))
                    continue
                report.append((sk, mode, name, cr, thr))
                if cr < thr:
                    bad.append("%s/%s %s = %.2f < %.1f  (fg=%s bg=%s)"
                               % (sk, mode, name, cr, thr, fg, bg))
            # 令牌完整性：8 套必须键完全一致
    ref = set(STYLES["tech"]["dark"].keys())
    for sk in STYLE_ORDER:
        for mode in ("dark", "light"):
            miss = ref - set(STYLES[sk][mode].keys())
            extra = set(STYLES[sk][mode].keys()) - ref
            if miss:
                bad.append("%s/%s 缺令牌: %s" % (sk, mode, sorted(miss)))
            if extra:
                bad.append("%s/%s 多令牌: %s" % (sk, mode, sorted(extra)))
    if verbose:
        worst = {}
        for sk, mode, name, cr, thr in report:
            key = (sk, mode)
            if key not in worst or cr - thr < worst[key][0] - worst[key][1]:
                worst[key] = (cr, thr, name)
        print("WCAG 对比度实测（每格显示该项余量最小的一组）")
        for sk in STYLE_ORDER:
            for mode in ("dark", "light"):
                cr, thr, name = worst[(sk, mode)]
                flag = "OK " if cr >= thr else "FAIL"
                print("  [%s] %-8s %-6s 最紧: %-18s %.2f (阈值 %.1f)"
                      % (flag, sk, mode, name, cr, thr))
        print("  合计检查 %d 项" % len(report))
    if bad:
        print("\n❌ 不达标 %d 项：" % len(bad))
        for b in bad:
            print("   -", b)
        return False
    print("\n✅ 全部 %d 项对比度达标（AA 4.5:1），令牌键 8 套完全一致" % len(report))
    return True


# ---------------------------------------------------------------------------
# 生成：主站覆盖层
# ---------------------------------------------------------------------------

MAIN_KEYS = [
    ("bg", "--v2-bg"), ("bg2", "--v2-bg-2"), ("card", "--v2-card"),
    ("cardhover", "--v2-card-hover"),
    ("surface", "--v2-surface"), ("surface2", "--v2-surface-2"),
    ("ink", "--v2-ink"), ("ink2", "--v2-ink2"), ("ink3", "--v2-ink3"),
    ("ink2os", "--v2-ink2-on-surface"),
    ("line", "--v2-line"), ("linestrong", "--v2-line-strong"),
    ("accent", "--v2-accent"),
    ("brand1", "--v2-brand-1"), ("brand2", "--v2-brand-2"),
    ("grad", "--v2-grad"), ("onaccent", "--v2-on-accent"),
    ("cyan", "--v2-cyan"), ("amber", "--v2-amber"), ("rose", "--v2-rose"),
    ("ok", "--v2-ok"),
    ("cyanbg", "--v2-cyan-bg"), ("cyanline", "--v2-cyan-line"),
    ("amberbg", "--v2-amber-bg"), ("amberline", "--v2-amber-line"),
    ("rosebg", "--v2-rose-bg"), ("roseline", "--v2-rose-line"),
    ("okbg", "--v2-ok-bg"), ("okline", "--v2-ok-line"),
    ("radius", "--v2-radius"), ("radiussm", "--v2-radius-sm"),
    ("shadowcard", "--v2-shadow-card"), ("shadowpop", "--v2-shadow-pop"),
    ("headbg", "--v2-head-bg"), ("codebg", "--v2-code-bg"),
    ("font", "--v2-font"), ("fontdisplay", "--v2-font-display"),
    ("h1fs", "--v2-h1-fs"), ("h2fs", "--v2-h2-fs"),
    ("gap", "--v2-gap"), ("cardpad", "--v2-card-pad"),
    # 分类标识色：taxonomy.CAT_COLOR_VAR 把 5 个分类色映射到这 5 个变量。
    # 原本只在 :root 定义一次 → 换风格后分类色仍是旧的蓝/紫/粉，与暖色/极简风格冲突
    # （截图实测：暖色主题下 tab 选中态与卡片左竖线仍是科技蓝）。
    ("catblue", "--v2-cat-blue"), ("catviolet", "--v2-cat-violet"),
    ("catamber", "--v2-cat-amber"), ("catgreen", "--v2-cat-green"),
    ("catcyan", "--v2-cat-cyan"),
]

# 主题层**不得**覆盖的布局令牌（改动即破坏「布局对等」契约）
FORBIDDEN = ["--v2-maxw", "--v2-col-w", "--v2-block-gap", "--v2-day-gap",
             "--v2-hero-pad-t", "--v2-hero-pad-b", "--v2-main-pad-t",
             "--v2-head-h", "--v2-sum-lh", "--v2-title-fs"]


def emit_main():
    L = []
    L.append(BEGIN)
    L.append("""
/* ==========================================================================
   主题风格层（2026-10-10）
   ==========================================================================
   维度模型：html[data-theme=dark|light]（明暗，原有）× html[data-style=...]（风格，新增）
   选择器写成 html[data-style][data-theme]（特异度 0,2,1）而非 html[data-style]（0,1,1）——
   后者与原 html[data-theme="light"]（0,1,1）同特异度，会靠源序压过浅色令牌，
   导致浅色模式下被深色令牌反向覆盖（实测必现）。

   生成：tools/gen_theme_layer.py（调色板唯一数据源 + WCAG 实测）；勿手改本段。

   变更契约：
   1) 只改「外观令牌」：配色 / 字体 / 字号层级 / 圆角 / 阴影 / 描边 / 动效 / 信息密度
   2) 禁止覆盖布局令牌：%s
      —— 风格切换只改变外观，栅格、容器宽、区块间距、吸顶高度全部保持不变
   3) 默认风格 tech 的取值与原有 :root 完全一致 → 升级零视觉变化
   4) 密度令牌（--v2-gap / --v2-card-pad）只在 ≥641px 生效，
      移动端密度仍由原有 @media(max-width:640px) 控制，避免覆盖移动端调优
========================================================================== */""" % "、".join(FORBIDDEN))

    for sk in STYLE_ORDER:
        s = STYLES[sk]
        for mode in ("dark", "light"):
            t = s[mode]
            L.append("")
            L.append("/* ---- %s · %s ---- 参考：%s */" % (s["name"], mode, s["github"]))
            decls = []
            for key, var in MAIN_KEYS:
                decls.append("%s:%s" % (var, t[key]))
            L.append('html[data-style="%s"][data-theme="%s"]{%s}'
                     % (sk, mode, ";".join(decls)))

    # 密度只在桌面端生效
    L.append("")
    L.append("/* ---- 信息密度：仅桌面端（移动端密度由既有媒体查询统一控制）---- */")
    L.append("@media (min-width:641px){")
    for sk in STYLE_ORDER:
        s = STYLES[sk]
        for mode in ("dark", "light"):
            t = s[mode]
            L.append('  html[data-style="%s"][data-theme="%s"]{--v2-gap:%s;--v2-card-pad:%s}'
                     % (sk, mode, t["gap"], t["cardpad"]))
    L.append("}")

    # 消除硬编码：把散落在原规则里的写死值改为引用令牌
    L.append("""
/* ---- 消除硬编码（追加覆盖，不改原规则一行）----
   原规则里 6 处写死 #fff / 固定字号，主题化后必须引用令牌：
   否则 minimal 的浅灰渐变按钮上放白字 = 白底白字（实测对比度 1.09）。 */
.v2-btn,
.v2-pane .btn,
.v2-seg-btn.is-on,
.v2-top,
.v2-diy-cta,
.v2-bm.is-bookmarked:hover{color:var(--v2-on-accent,#fff)}
.v2-toast{color:var(--v2-on-accent,#fff);background:var(--v2-brand-1,#4f8cff)}
/* tab 选中态：文字压在分类色块上。原写死 #fff，而 --v2-cat-amber:#e0b055
   与白字只有 1.9（AA 需 4.5）；改为引用 on-accent 并由主题层给每套风格配达标分类色。 */
.v2-tab.is-on{color:var(--v2-on-accent,#fff)}
.v2-tab.is-on b{color:var(--v2-on-accent,#fff);opacity:.82}
/* 标题字体层级：随主题切换（暖色用衬线、暗夜用紧凑字号）*/
.v2-h1,.v2-h2,.v2-brand,.v2-cat-title{font-family:var(--v2-font-display,var(--v2-font))}
/* 字号层级只在大屏差异化：移动端 @media(max-width:640px) 已把 h1/h2 降到 26/21px，
   这里若无条件覆盖会把移动端字号顶回桌面值（源序取胜）→ 必须限定 ≥641px。 */
@media (min-width:641px){
  .v2-h1{font-size:var(--v2-h1-fs,30px)}
  .v2-h2,.v2-pane .section h2{font-size:var(--v2-h2-fs,27px)}
}""")

    # 切换器组件
    L.append("""
/* ---- 主题切换器（#v2style + #v2stylepanel）---- */
.v2-head-tools{position:relative}
.v2-style{width:36px;height:36px;border-radius:50%;border:1px solid var(--v2-line);
background:var(--v2-card);color:var(--v2-ink);font-size:15px;cursor:pointer;
display:flex;align-items:center;justify-content:center;flex-shrink:0;
transition:background-color var(--v2-dur-fast) var(--v2-ease),border-color var(--v2-dur-fast) var(--v2-ease)}
.v2-style:hover{border-color:var(--v2-line-strong);background:var(--v2-card-hover)}
.v2-style[aria-expanded="true"]{border-color:var(--v2-accent);background:var(--v2-card-hover)}
.v2-style-panel{position:absolute;top:calc(100% + 10px);right:0;z-index:120;
min-width:236px;max-width:calc(100vw - 24px);padding:8px;
background:var(--v2-card);border:1px solid var(--v2-line-strong);
border-radius:var(--v2-radius);box-shadow:var(--v2-shadow-pop)}
.v2-style-panel[hidden]{display:none}
.v2-style-hd{margin:2px 6px 8px;font-size:11.5px;font-weight:700;letter-spacing:.08em;
color:var(--v2-ink3);text-transform:uppercase}
.v2-style-opt{display:flex;align-items:center;gap:10px;width:100%;padding:8px 8px;
border:1px solid transparent;background:transparent;color:var(--v2-ink);
border-radius:var(--v2-radius-sm);cursor:pointer;text-align:left;font:inherit;
transition:background-color var(--v2-dur-fast) var(--v2-ease),border-color var(--v2-dur-fast) var(--v2-ease)}
.v2-style-opt:hover{background:var(--v2-surface-2)}
.v2-style-opt:focus-visible{outline:2px solid var(--v2-accent);outline-offset:1px}
.v2-style-opt.is-on{background:var(--v2-surface-2);border-color:var(--v2-accent)}
.v2-style-sw{width:22px;height:22px;border-radius:6px;flex-shrink:0;border:1px solid var(--v2-line-strong)}
.v2-style-tx{display:flex;flex-direction:column;min-width:0;flex:1}
.v2-style-tx b{font-size:13.5px;font-weight:600;line-height:1.3;color:var(--v2-ink)}
.v2-style-tx i{font-size:11.5px;font-style:normal;line-height:1.35;color:var(--v2-ink2)}
.v2-style-ck{flex-shrink:0;font-size:14px;font-weight:700;color:var(--v2-accent);opacity:0}
.v2-style-opt.is-on .v2-style-ck{opacity:1}
/* 移动端：面板贴右而不溢出；触控目标 ≥44px（WCAG 2.5.8 仅需 24，此处放宽到 44）*/
@media (max-width:640px){
  .v2-style{min-width:44px;min-height:44px}
  .v2-style-panel{min-width:210px}
  .v2-style-opt{min-height:44px}
}
@media print{.v2-style,.v2-style-panel{display:none!important}}""")
    L.append(END)
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------------------
# 生成：子页覆盖层（patch_subpages_theme.py 的命名空间是 --bg/--card/--text...）
# ---------------------------------------------------------------------------

def emit_sub():
    L = []
    L.append("/* ---- 主题风格层（子页命名空间，由 tools/gen_theme_layer.py 生成）---- */")
    for sk in STYLE_ORDER:
        s = STYLES[sk]
        for mode in ("dark", "light"):
            t = s[mode]
            card = parse_color(t["card"])[:3]
            def hx(rgb):
                return "#%02x%02x%02x" % tuple(int(round(x)) for x in rgb)
            border = over(parse_color(t["line"]), card)
            border_strong = over(parse_color(t["linestrong"]), card)
            chip = over(parse_color(t["surface2"]), card)
            pill = over(parse_color(t["surface"]), card)
            L.append('html[data-style="%s"][data-theme="%s"]{'
                     '--bg:%s;--bg2:%s;--bg3:%s;--card:%s;--card-2:%s;'
                     '--border:%s;--border-strong:%s;'
                     '--text:%s;--text2:%s;--text3:%s;'
                     '--accent:%s;--primary:%s;--primary2:%s;--primary-dark:%s;'
                     '--chip-bg:%s;--chip-ink:%s;--pill-bg:%s;--pill-ink:%s;'
                     '--code-bg:%s;--code-text:%s;'
                     '--danger:%s;--success:%s;--info:%s;'
                     '--gradient1:%s;--gradient2:%s;--gradient3:%s;'
                     '--shadow:%s}'
                     % (sk, mode,
                        t["bg"], t["bg2"], t["card"], t["card"], t["cardhover"],
                        t["line"], t["linestrong"],
                        t["ink"], t["ink2"], t["ink3"],
                        t["accent"], t["brand1"], t["brand2"], t["brand1"],
                        hx(chip), t["ink2os"], hx(pill), t["ink2os"],
                        t["codebg"], t["ink"],
                        t["rose"], t["ok"], t["cyan"],
                        t["brand1"], t["brand2"], t["cyan"],
                        t["shadowpop"]))
            # 描边留出合成后的实色版本，避免透明描边在深色硬编码块上不可见
            L.append('html[data-style="%s"][data-theme="%s"] .v2-topbar{'
                     'border-bottom-color:%s}'
                     % (sk, mode, hx(border_strong)))
    L.append("""
/* ---- 子页风格切换入口（桌面并进顶部返回栏 / 移动端右下胶囊）---- */
.v2-topbar-style{display:inline-flex;align-items:center;gap:5px;margin-left:6px;
padding:5px 10px;border-radius:8px;border:1px solid var(--border-strong);
background:transparent;color:var(--text);font:inherit;font-size:12px;font-weight:600;
cursor:pointer;min-height:32px;white-space:nowrap}
.v2-topbar-style:hover{background:var(--card)}
.v2-topbar-style .v2-fab-txt{font-size:12px;font-weight:600;line-height:1}
#v2-style-fab{position:fixed;right:calc(env(safe-area-inset-right) + 16px);
bottom:calc(env(safe-area-inset-bottom) + 68px);z-index:9999;display:none;
align-items:center;justify-content:center;gap:5px;padding:0 14px;width:auto;
min-width:44px;height:44px;border-radius:22px;border:1px solid var(--border-strong);
color:var(--text);font:inherit;font-size:13px;cursor:pointer;
background:color-mix(in srgb,var(--card) 88%,transparent);box-shadow:var(--shadow);
-webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px)}
#v2-style-fab:hover{transform:translateY(-2px)}
#v2-style-fab .v2-fab-txt{font-size:13px;font-weight:600;line-height:1}
/* 与顶部返回栏互斥：≥720px 显示栏内按钮，<720px 显示浮钮（手机避开系统手势区）*/
@media (max-width:719px){#v2-style-fab{display:inline-flex}}
@media (min-width:720px){#v2-style-fab{display:none}}
@media print{.v2-topbar-style,#v2-style-fab{display:none!important}}

/* ---- 移动端专项（MOBILE-POLISH-SUBPAGES，2026-10-10）----
   ⚠️ 本块必须写在生成器里，不能手改 patch_subpages_theme.py 的 STYLE_LAYER ——
      write_patch() 用 re.S 整体替换该常量，手改会被下次生成抹掉。
   实测（真实浏览器 320/375/390/414/430 五档）：
     · #v2-style-fab 只有 22×21，远不到 44×44
       根因：按钮内容是两个 span（emoji + 文字标签），paint() 在无标签时
       把 .v2-fab-txt 留空 → flex 容器无内容撑开，且 height:44px 被
       「内容为空 + 无 min-height 兜底」压回内容高度。
       修法：min-height + flex-shrink:0 + 固定图标尺寸，三者齐备才不塌。
     · 注入层出现 11.5px 字号，移动端正文不低于 12px。*/
@media (max-width:900px){
  #v2-style-fab,#v2-theme-fab,#v2-home-fab{
    /* ⚠️ 这三个必须 !important：内容页自带内联 <style> 里有
       `#v2-style-fab{...}` 之类更高优先级或后写入的规则，
       实测不加时按钮只有 22×21（内容塌陷，非 CSS 缺陷而是 flex 无内容撑开）。
       min-height 与固定 icon 尺寸齐备才不塌。 */
    min-width:44px!important;min-height:44px!important;height:44px!important;
    width:auto;box-sizing:border-box;flex-shrink:0;
    align-items:center;justify-content:center}
  #v2-style-fab{width:44px!important;padding:0!important}
  #v2-style-fab span[aria-hidden]{font-size:16px!important;line-height:1!important;display:block!important}
  .v2-topbar-style{min-height:44px;padding:0 14px;font-size:13px}
  #v2-topbar,.v2-topbar a,.v2-topbar button{font-size:12px}
  .v2-fab-txt{font-size:12px}
  /* 子页表格与代码：移动端字号下限 12px。
     ⚠️ 必须 !important —— 内容页（server-diy/*.html 等）大量使用
     **内联 style 属性**（style="font-size:11.5px"），
     内联样式特异性高于任何选择器，不加 !important 一律盖不住。
     实测：11.5px 的表格数字与结论短句在 320px 上已难辨认。 */
  table,table td,table th,.mono,.kpi .k,.kpi .d,.badge,
  p,li,td,th,.mono,.sub,.k,.d{font-size:12px!important}
  /* 表格横向滚动（不撑破视口），并加安全区内边距 */
  table{display:block;overflow-x:auto!important;-webkit-overflow-scrolling:touch;
    max-width:100%!important}
}""")
    return "\n".join(L)


# ---------------------------------------------------------------------------
# 写入
# ---------------------------------------------------------------------------

def write_css(text):
    doc = io.open(CSS_PATH, encoding="utf-8").read()
    if BEGIN in doc:
        doc = re.sub(re.escape(BEGIN) + r".*?" + re.escape(END),
                     lambda m: text.rstrip("\n"), doc, flags=re.S)
    else:
        doc = doc.rstrip("\n") + "\n\n" + text
    # newline="\n"：Windows 默认会把 \n 翻译成 \r\n，整文件换行符变化会造成
    # 与服务器版本的 md5 全量不一致（曾踩过：base64 取回比对时全是 CRLF 差异）
    io.open(CSS_PATH, "w", encoding="utf-8", newline="\n").write(doc)
    print("写入", CSS_PATH)


def write_patch(text):
    doc = io.open(PATCH_PATH, encoding="utf-8").read()
    const = 'STYLE_LAYER = r"""\n' + text + '\n"""'
    if "STYLE_LAYER = r\"\"\"" in doc:
        doc = re.sub(r'STYLE_LAYER = r""".*?"""', lambda m: const, doc, flags=re.S)
    else:
        anchor = '\nOVERRIDE = MARK + """'
        if anchor not in doc:
            raise SystemExit("patch_subpages_theme.py 未找到 OVERRIDE 锚点")
        doc = doc.replace(anchor,
                          '\n# 主题风格层：由 tools/gen_theme_layer.py 生成（勿手改）。\n'
                          '# 子页命名空间与主站不同（--bg/--card/--text），需单独派生一份。\n'
                          + const + anchor, 1)
        doc = doc.replace('</style>"""\n',
                          '</style>"""\n\n'
                          '# 风格层并入覆盖层：置于 </style> 前，保证源序压过 :root 默认色板\n'
                          'OVERRIDE = OVERRIDE.replace("</style>", STYLE_LAYER + "</style>")\n',
                          1)
    io.open(PATCH_PATH, "w", encoding="utf-8", newline="\n").write(doc)
    print("写入", PATCH_PATH)


# 书架页自带一份**历史快照**的主题层（早于 patch_subpages_theme.py 拆分前手工注入）。
# 它不会随注入器 --force 更新，因此风格层必须单独同步，否则：
# 用户在主站切到「暖阳纸感」，进书架页仍是旧色板 → 风格分裂。
BM_B = "<!--v2stylelayer-->"
BM_E = "<!--/v2stylelayer-->"


def write_bookmarks():
    p = os.path.join(ROOT, "web", "bookmarks.html")
    if not os.path.isfile(p):
        return
    doc = io.open(p, encoding="utf-8").read()
    block = BM_B + "\n" + emit_sub() + BM_E
    if BM_B in doc:
        doc = re.sub(re.escape(BM_B) + r".*?" + re.escape(BM_E),
                     lambda m: block, doc, flags=re.S)
    else:
        # 落在 <style id="v2theme-layer"> 的收尾 </style> 之前
        i = doc.find('<style id="v2theme-layer">')
        j = doc.find("</style>", i)
        if i < 0 or j < 0:
            raise SystemExit("bookmarks.html 未找到 v2theme-layer，无法注入风格层")
        doc = doc[:j] + block + "\n" + doc[j:]
    io.open(p, "w", encoding="utf-8", newline="\n").write(doc)
    print("写入", p)


def main():
    ok = verify()
    if not ok:
        return 1
    if "--check" in sys.argv:
        return 0
    write_css(emit_main())
    write_patch(emit_sub())
    write_bookmarks()
    return 0


if __name__ == "__main__":
    sys.exit(main())
