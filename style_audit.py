#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""style_audit.py — aihot-v2 样式层独立审计（主理人校验用，不依赖实现方自报数据）

审计项：
  1. 体积 / !important 计数 / 花括号配平
  2. 令牌完整性：:root(深) 与 html[data-theme=light](浅) 是否都定义了必需 --v2-* 令牌
  3. 对比度：按 WCAG 2.1 相对亮度公式，用实际写入的色值计算并判定 AA
  4. 扁平化检查：box-shadow 出现位置（卡片须为 none；仅允许浮钮/弹层）
  5. 契约类名覆盖：dom-contract 中列出的类是否都有样式规则
  6. 零外部依赖：不得有 @import / 外部 http(s) 资源引用

用法：
    python3 style_audit.py [css_path]
退出码：0 全通过 / 1 有失败项
"""
from __future__ import annotations

import os
import re
import sys

DEFAULT_CSS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web", "aihot-v2.css")

# 契约要求存在的类（抽查关键集合）
REQUIRED_CLASSES = [
    "v2-head", "v2-head-inner", "v2-brand", "v2-seg", "v2-seg-btn", "v2-head-tools",
    "v2-upd", "v2-theme", "v2-subnav", "v2-anchor",
    "v2-hero", "v2-hero-inner", "v2-h1", "v2-hero-sub", "v2-stats", "v2-stat",
    "v2-main", "v2-pane", "v2-timeline", "v2-day", "v2-day-head", "v2-day-date", "v2-day-cnt",
    "v2-cards", "v2-card", "v2-chip", "v2-title", "v2-sum", "v2-meta", "v2-src", "v2-read",
    "v2-block", "v2-block-head", "v2-h2", "v2-cnt", "v2-grid", "v2-intro", "v2-tip", "v2-empty",
    "v2-sites", "v2-site", "v2-site-head", "v2-favicon", "v2-site-name", "v2-tag",
    "v2-reward", "v2-deadline", "v2-note", "v2-site-row", "v2-cum", "v2-btn",
    "v2-links", "v2-link", "v2-link-name", "v2-link-desc", "v2-foot", "v2-foot-inner", "v2-top",
]

# 必需令牌
REQUIRED_TOKENS = [
    "--v2-bg", "--v2-card", "--v2-card-hover", "--v2-ink", "--v2-ink2", "--v2-line",
    "--v2-accent", "--v2-radius", "--v2-font", "--v2-font-mono",
]

# 对比度要求： (前景令牌, 背景令牌, 最低比值)
CONTRAST_REQ = [
    ("--v2-ink", "--v2-bg", 13.0),
    ("--v2-ink2", "--v2-bg", 4.5),
    ("--v2-accent", "--v2-bg", 4.5),
]

# 8 套主题令牌（明暗 × 4 风格）后实际体积 106KB；22KB 是单主题紧凑 CSS 时代的上限，
# 已不合架构。128KB 留出继续扩展风格集的余量。
MAX_BYTES = 131072

# !important 白名单：三类「刻意场景」允许，其余位置必须为 0
#   A. 打印样式段                     （背景剥离、display 隐藏等）
#   B. prefers-reduced-motion 段      （动画降级）
#   C. 受控显隐守卫                    （display:none!important 压过 JS 内联样式，
#                                       如桌面端强制隐藏移动端抽屉）
IMPORTANT_MEDIA_WHITELIST = [
    r"@media\s+print\b",                      # A
    r"@media\s*\(\s*[^)]*prefers-reduced-motion[^)]*\)",  # B
]
IMPORTANT_DECL_WHITELIST = [
    r"display\s*:\s*none\s*!important\b",     # C
]
RESULTS = []


def strip_media_blocks(css: str, media_pat: str) -> str:
    """从 CSS 中剔除匹配 media_pat 的整段（含嵌套声明块），返回剩余 CSS。"""
    out, pos = [], 0
    for m in re.finditer(media_pat, css):
        out.append(css[pos:m.start()])
        brace = css.find("{", m.end())
        if brace < 0:
            pos = m.start()
            continue
        depth, end = 0, brace
        while end < len(css):
            if css[end] == "{":
                depth += 1
            elif css[end] == "}":
                depth -= 1
                if depth == 0:
                    break
            end += 1
        pos = end + 1
    out.append(css[pos:])
    return "".join(out)


def check(name, ok, detail=""):
    RESULTS.append((name, ok, detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))
    return ok


# ---------- 色彩工具 ----------
def parse_color(val: str):
    """支持 #rgb/#rrggbb/rgb()/rgba()（alpha 混合到白/黑不处理，仅取前 3 通道）。返回 (r,g,b) 0-255。"""
    v = val.strip()
    m = re.match(r"^#([0-9a-fA-F]{3})$", v)
    if m:
        h = m.group(1)
        return tuple(int(c * 2, 16) for c in h)
    m = re.match(r"^#([0-9a-fA-F]{6})$", v)
    if m:
        h = m.group(1)
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    m = re.match(r"^rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)", v)
    if m:
        return tuple(int(float(g)) for g in m.groups())
    return None


def luminance(rgb):
    def f(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = rgb
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast(fg, bg):
    l1, l2 = luminance(fg), luminance(bg)
    hi, lo = max(l1, l2), min(l1, l2)
    return round((hi + 0.05) / (lo + 0.05), 2)


def extract_block(css: str, selector: str):
    """取出指定选择器的声明块。"""
    idx = css.find(selector)
    while idx >= 0:
        brace = css.find("{", idx)
        if brace < 0:
            return ""
        # 确保选择器与我们找的位置之间没有别的 '{'（避免匹配到嵌套）
        depth, end = 0, brace
        while end < len(css):
            if css[end] == "{":
                depth += 1
            elif css[end] == "}":
                depth -= 1
                if depth == 0:
                    break
            end += 1
        return css[brace + 1:end]
    return ""


def tokens_in(block: str):
    out = {}
    for m in re.finditer(r"(--[a-zA-Z0-9-]+)\s*:\s*([^;{}]+)", block):
        out.setdefault(m.group(1), m.group(2).strip())
    return out


def main() -> int:
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_CSS
    if not os.path.exists(path):
        print("CSS 不存在:", path)
        return 1
    css = open(path, encoding="utf-8").read()
    size = os.path.getsize(path)

    print("=== 1. 基础指标 ===")
    check(f"体积 ≤{MAX_BYTES}B", size <= MAX_BYTES, f"{size}B")
    # !important：剔除打印/动画降级段 + 受控显隐守卫声明后计数，其余位置必须为 0
    n_imp_total = css.lower().count("!important")
    css_no_ws = strip_media_blocks(css, "|".join(IMPORTANT_MEDIA_WHITELIST))
    # 受控显隐守卫：display:none!important 逐条剥掉
    css_no_ws = re.sub(r"display\s*:\s*none\s*!important\b", "display:none", css_no_ws, flags=re.I)
    n_imp_outside = css_no_ws.lower().count("!important")
    check("!important 仅限打印/动画降级/受控显隐（C6）",
          n_imp_outside == 0,
          f"白名单外 count={n_imp_outside}（总 {n_imp_total}，白名单内 {n_imp_total - n_imp_outside}）")
    check("花括号配平", css.count("{") == css.count("}"), f"{css.count('{')}/{css.count('}')}")

    print("=== 2. 令牌完整性 ===")
    root_tk = tokens_in(extract_block(css, ":root"))
    light_tk = tokens_in(extract_block(css, 'html[data-theme="light"]'))
    if not light_tk:
        light_tk = tokens_in(extract_block(css, "html[data-theme=light]"))
    for t in REQUIRED_TOKENS:
        check(f"深色令牌 {t}", t in root_tk, root_tk.get(t, "缺失"))
    for t in ["--v2-bg", "--v2-card", "--v2-ink", "--v2-ink2", "--v2-line", "--v2-accent"]:
        check(f"浅色令牌 {t}", t in light_tk, light_tk.get(t, "缺失"))

    print("=== 3. 对比度（WCAG 2.1 AA）===")
    for theme, tk in (("深色", root_tk), ("浅色", light_tk)):
        bg = parse_color(tk.get("--v2-bg", ""))
        if bg is None:
            check(f"{theme} --v2-bg 可解析", False, tk.get("--v2-bg", "缺失"))
            continue
        for fg_key, bg_key, need in CONTRAST_REQ:
            fg = parse_color(tk.get(fg_key, ""))
            if fg is None:
                check(f"{theme} {fg_key} 可解析", False, tk.get(fg_key, "缺失"))
                continue
            r = contrast(fg, bg)
            check(f"{theme} {fg_key} on {bg_key} ≥{need}", r >= need, f"{r}:1")

    print("=== 4. 扁平化（box-shadow 使用分布）===")
    # 解析令牌实际值（避免把 var(--v2-shadow-card)→none 误判为投影）
    tk_all = dict(root_tk)
    tk_all.update(light_tk)

    def resolve(v: str) -> str:
        v = v.strip()
        m = re.match(r"var\((--[a-zA-Z0-9-]+)\)", v)
        if m:
            v = tk_all.get(m.group(1), "")
        # 剥离 !important 后缀，避免 box-shadow:none!important 被误判为投影
        return re.sub(r"!important\s*$", "", v).strip()

    shadows = re.findall(r"([^{}]{0,80})\{[^}]*box-shadow\s*:\s*([^;}]+)", css)
    card_shadowed, heavy = [], []
    for sel, val in shadows:
        s = sel.strip().split("\n")[-1]
        v = resolve(val)
        if v == "none":
            continue
        # 伪元素（时间线节点断线环等）不计入卡片投影
        if "::" in s:
            heavy.append(f"{s[:40]} → {v[:30]}")
            continue
        # 卡片类（含语义容器类）不得有投影
        if re.search(r"(^|,\s*)\.v2-(card|link|site|block|day|intro|empty)\b", s):
            card_shadowed.append(f"{s[:50]} → {v[:40]}")
        else:
            heavy.append(f"{s[:40]} → {v[:30]}")
    check("卡片类未使用投影（扁平化）", len(card_shadowed) == 0,
          "; ".join(card_shadowed[:3]) if card_shadowed else f"共 {len(shadows)} 处 box-shadow，卡片 0 处")
    check("--v2-shadow-card 定义为 none",
          re.search(r"--v2-shadow-card\s*:\s*none", css) is not None)
    print(f"      非卡片投影 {len(heavy)} 处（应为浮钮/弹层/伪元素）: {heavy[:3]}")

    print("=== 5. 契约类名覆盖 ===")
    missing = [c for c in REQUIRED_CLASSES if f".{c}" not in css]
    check(f"契约类名全覆盖（{len(REQUIRED_CLASSES)} 个）", not missing,
          f"缺失 {len(missing)}: {missing[:8]}" if missing else "全部命中")

    print("=== 6. 零外部依赖 ===")
    check("无 @import", "@import" not in css)
    ext = re.findall(r"url\(\s*['\"]?https?://", css)
    check("无外链资源", len(ext) == 0, f"发现 {len(ext)} 处")

    total = len(RESULTS)
    failed = [r for r in RESULTS if not r[1]]
    print("\n" + "=" * 60)
    print(f"样式审计：{total - len(failed)}/{total} 通过")
    if failed:
        print("失败项：")
        for n, _o, d in failed:
            print(f"  - {n} {d}")
        return 1
    print("全部通过 ✅")
    return 0


if __name__ == "__main__":
    sys.exit(main())
