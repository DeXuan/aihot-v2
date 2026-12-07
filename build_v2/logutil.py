# -*- coding: utf-8 -*-
"""log()（P3-2 第1步迁自 build_v2.py）：stderr 日志，--dry-run 旿 stdout 仅含 HTML。"""
import datetime
import sys


def log(msg: str) -> None:
    """日志一律写 stderr，保证 --dry-run 时 stdout 仅含 HTML。"""
    ts = datetime.datetime.now().strftime("%H:%M:%S")
    sys.stderr.write(f"[{ts}] {msg}\n")
    sys.stderr.flush()
