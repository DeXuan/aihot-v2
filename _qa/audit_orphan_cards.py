#!/usr/bin/env python3
"""审计：/var/www/aihot-v2 下所有 .html 是否在 index.html / bookmarks.html 里都有卡片入口。"""
import os, re, json, urllib.parse

BASE = "/var/www/aihot-v2"
# 结构性页面，不算"文章"
SKIP = {"index.html", "home.html", "404.html", "bookmarks.html", "robots.txt", "favicon.ico"}


def all_html_files():
    files = set()
    for root, _, names in os.walk(BASE):
        for n in names:
            if not n.endswith(".html"):
                continue
            rel = os.path.relpath(os.path.join(root, n), BASE)
            if rel in SKIP:
                continue
            files.add(rel)
    return files


def links_from(html):
    """提取所有 href="..." 指向 .html 的链接"""
    out = set()
    for m in re.findall(r'href="([^"]+\.html[^"]*)"', html):
        u = urllib.parse.unquote(m)
        # 只保留站内路径
        if u.startswith("http") or u.startswith("//"):
            continue
        # 去 query / hash
        u = u.split("#", 1)[0].split("?", 1)[0]
        # 去路径前缀
        for p in ("/web/", "/", "./", "../"):
            if u.startswith(p):
                u = u[len(p):]
                break
        if u and u.endswith(".html"):
            out.add(u)
    return out


def main():
    files = all_html_files()
    print(f"★ 站点共 {len(files)} 篇文章 HTML（不含 index/home/404/bookmarks）")
    print()

    index_html = open(os.path.join(BASE, "index.html"), encoding="utf-8").read()
    bk_html = ""
    bk_path = os.path.join(BASE, "bookmarks.html")
    if os.path.exists(bk_path):
        bk_html = open(bk_path, encoding="utf-8").read()

    idx_links = links_from(index_html)
    bk_links = links_from(bk_html)
    print(f"index.html      内 href 指向文章：{len(idx_links)}")
    print(f"bookmarks.html  内 href 指向文章：{len(bk_links)}")

    # 全站 href 并集
    referenced = idx_links | bk_links
    print(f"去重后总引用文章：{len(referenced)}")
    print()

    orphans = files - referenced
    # 排除文件名不在任何链接里但可能是被 URL-encoded 引用的
    orphans_sorted = sorted(orphans)
    print(f"❌ 孤儿页（无入口）：{len(orphans_sorted)} / {len(files)}")
    print()

    # 前缀聚类
    def prefix(name):
        # 常见前缀
        for p in ("mp-", "ai-news-daily-", "ai-news-monthly-selected-", "ai-news-monthly-",
                  "ai-news-quarterly-selected-", "ai-news-quarterly-", "integrated-diagnosis-",
                  "deep-diagnosis-", "fund-report-", "fund-group-", "fed-hike-analysis-",
                  "national-day-analysis-", "guoqing-", "el-nino-impact-", "devtop-",
                  "ai-", "srmon-", "visitor-", "home-"):
            if name.startswith(p):
                return p
        # 编号 01-13
        if re.match(r"^\d{2}-", name):
            return "0N-编号专题"
        return "(无前缀)"

    buckets = {}
    for f in orphans_sorted:
        buckets.setdefault(prefix(f), []).append(f)

    print("孤儿页按前缀分组：")
    for k in sorted(buckets):
        lst = buckets[k]
        print(f"  {k}: {len(lst)} 篇")
        for f in lst[:5]:
            print(f"    · {f}")
        if len(lst) > 5:
            print(f"    · ... 还有 {len(lst)-5} 篇")

    print()
    print("已收录但文件名不存在的（悬空链接）：")
    dangling = referenced - files
    for f in sorted(dangling):
        print(f"  · {f}")

    # JSON 输出
    with open("/tmp/orphan_audit.json", "w", encoding="utf-8") as fp:
        json.dump({"total": len(files), "referenced": len(referenced),
                   "orphans": orphans_sorted, "dangling": sorted(dangling),
                   "buckets": buckets}, fp, ensure_ascii=False, indent=2)
    print(f"\n完整清单: /tmp/orphan_audit.json")


if __name__ == "__main__":
    main()
