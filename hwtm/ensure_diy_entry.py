#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""构建前守卫（systemd ExecStartPre）：确保「Hello World 时光机」DIY 卡片条目存在于 render.py。

设计约束：
- 幂等：条目已存在（按 URL 判定）→ 立即退出，不写盘
- 原子：先写同目录临时文件，再 os.replace 原子替换，避免并发读取到半截文件
- 静默：任何异常都 exit 0，绝不阻塞站点构建
- 可审计：每次实际写入留下一条滚动备份（保留最近 1 份）
"""
import os
import sys
import time

TARGET = os.environ.get("HWTM_RENDER", "/opt/aihot-v2/build_v2/render.py")
MARK = "/web/hello-world-tm/"
ANCHOR = "DIY_ARTICLES = ["

ENTRY = '''  {
    "chip": "1024 专题",
    "name": "Hello World 时光机 · 一行问候走了八十年",
    "url": "/web/hello-world-tm/",
    "desc": "**从 1946 的打孔卡到 2026 的提示词**，八个年代各一个不可跳过的亲手动作：打孔拼出字母 H 的二进制、在 FORTRAN 机房敲大写语句、在 C 终端敲 printf、在机房敲 BASIC 再 RUN、写一行 HTML 看迷你浏览器点亮、滑动解锁初代 iPhone、最后用一句话让 AI 生成代码。**音效全部 WebAudio 合成，零图片零外链**；字体与配色随年代演进（米黄卡片→黑绿终端→琥珀屏→灰白万维网→玻璃→暗紫），每站附一条时代梗注释，25 秒无操作自动替敲兜底。收尾生成 **4:5「我的代码编年史」分享卡**：人格称号、七行年代代码、用时与手滑统计，一键保存 PNG。56KB 单文件、离线可跑。",
    "priority": 1.2
  },
'''


def main():
    try:
        with open(TARGET, encoding="utf-8") as f:
            src = f.read()
        if MARK in src:
            return 0  # 已存在，无需动作
        idx = src.find(ANCHOR)
        if idx < 0:
            return 0  # 结构变化：宁可不改，也不破坏别人的文件
        insert_at = src.index("\n", idx) + 1
        out = src[:insert_at] + "\n" + ENTRY + src[insert_at:]
        # 语法自检（不通过就不落盘）
        compile(out, TARGET, "exec")
        # 滚动备份
        try:
            guard_dir = "/root/opt-backups/hwtm"
            os.makedirs(guard_dir, exist_ok=True)
            os.replace(TARGET, os.path.join(guard_dir, os.path.basename(TARGET) + ".bak-hwtm-guard"))
        except OSError:
            pass
        tmp = TARGET + ".hwtm-tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(out)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, TARGET)
        print("[hwtm-guard] re-inserted DIY entry at " + time.strftime("%Y-%m-%d %H:%M:%S"))
    except Exception as e:  # 任何异常都不阻塞构建
        try:
            print("[hwtm-guard] skipped: " + str(e))
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())