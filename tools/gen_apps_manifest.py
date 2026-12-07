#!/usr/bin/env python3
"""Generate data/apps.json — canonical manifest for the 74 self-built apps.

Reads <app>/index.html title + meta description, assigns a category/tags/featured
flag, and writes /var/www/aihot-v2/data/apps.json. Run after adding/removing apps.
"""
import html
import json
import os
import re
import time

ROOT = "/var/www/aihot-v2"
OUT = os.path.join(ROOT, "data", "apps.json")

# Curated, intentionally coarse groups. Unknown apps fall back to 实验.
GROUPS = {
    "可视化": {
        "metro3d", "metro-3d", "parallax", "strata", "humanport", "lineage",
        "emergence", "neuroverse", "poemverse", "prism", "weave", "spectra",
        "spectrum", "echo", "resonance", "tide", "tempo", "drift", "chord",
        "anchor", "fossil", "deeptime", "chrono", "omen", "fate", "halo",
        "aura", "attractor", "gravity",
    },
    "决策与财务": {
        "ledger", "budget", "holdco", "stakes", "pacts", "commit",
        "calibration", "simulation", "governance", "govern", "audit", "agora",
        "agora-predict", "eventdeck", "trial", "status", "vb-board", "vb-city",
        "forge", "forge-debate", "proxy", "probe", "shed", "rift", "saga",
        "mythos", "dream",
    },
    "创作与思维": {
        "muse", "loom", "shenji", "shengling", "shiyantai", "friction",
        "attention", "heresy", "idiom", "plumb", "inquiry", "entropy",
        "epidemic", "nexus-web",
    },
    "游戏与互动": {"game", "hello-world-tm", "morncard"},
}
FEATURED = {"metro3d", "forge", "vb-board", "lineage", "humanport", "parallax", "strata"}

TAG_WORDS = ["3D", "可视化", "预测", "决策", "财务", "写作", "游戏", "AI", "人生",
             "时间", "数据", "工具", "关系", "声音", "地图", "模拟", "审美", "本地优先"]


def meta_desc(doc: str) -> str:
    for m in re.finditer(r"<meta\b[^>]*>", doc, re.I):
        tag = m.group(0)
        if not re.search(r"name\s*=\s*[\"']description[\"']", tag, re.I):
            continue
        cm = re.search(r"content\s*=\s*[\"']([^\"']*)[\"']", tag, re.I)
        if cm:
            return html.unescape(cm.group(1)).strip()
    return ""


def clean_desc(text: str) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    bad = ("${", "function", "=>", "document.", "<script", "const ", "var ", "return ")
    if len(text) < 10 or any(x in text for x in bad):
        return "独立小应用 · 点击打开体验。"
    return text[:180] + ("…" if len(text) > 180 else "")


def category_for(app: str) -> str:
    for name, members in GROUPS.items():
        if app in members:
            return name
    return "实验"


def tags_for(app: str, title: str, desc: str) -> list:
    blob = (title + " " + desc).lower()
    tags = [category_for(app), "本地优先"]
    for word in TAG_WORDS:
        if word.lower() in blob and word not in tags:
            tags.append(word)
        if len(tags) >= 4:
            break
    return tags


def main() -> None:
    apps = []
    for name in sorted(os.listdir(ROOT)):
        idx = os.path.join(ROOT, name, "index.html")
        if not os.path.isfile(idx) or name.startswith("_"):
            continue
        with open(idx, encoding="utf-8", errors="replace") as f:
            doc = f.read(200_000)
        m = re.search(r"<title[^>]*>(.*?)</title>", doc, re.S | re.I)
        title = re.sub(r"\s+", " ", m.group(1)).strip() if m else name
        title = re.sub(r"\s*[·|-]\s*AI 每日晨报\s*$", "", title).strip()
        desc = clean_desc(meta_desc(doc))
        apps.append({
            "id": name,
            "title": title,
            "desc": desc,
            "category": category_for(name),
            "tags": tags_for(name, title, desc),
            "featured": name in FEATURED,
            "path": "/web/%s/" % name,
        })

    order = ["可视化", "决策与财务", "创作与思维", "游戏与互动", "实验"]
    cats = [c for c in order if any(a["category"] == c for a in apps)]
    payload = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M"),
        "total": len(apps),
        "categories": cats,
        "apps": apps,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
    print("wrote", OUT, len(apps), "apps", {c: sum(1 for a in apps if a["category"] == c) for c in cats})


if __name__ == "__main__":
    main()