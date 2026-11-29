# -*- coding: utf-8 -*-
"""db layer (P3-2 step4): PG ingest of news items."""
from __future__ import annotations

import json
import os

from build_v2.config import SCHEMA
from build_v2.logutil import log


def pg_ingest(conn, items) -> None:
    """把新闻条目 upsert 入库；失败仅告警，不影响构建。"""
    if conn is None or not items:
        return
    import hashlib
    from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

    STRIP = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "from", "sn"}

    def norm(u: str) -> str:
        try:
            p = urlsplit(u)
            q = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if k not in STRIP]
            return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path, urlencode(q), ""))
        except Exception:                                       # noqa: BLE001
            return u

    try:
        with conn.cursor() as cur:
            for it in items:
                ch = hashlib.sha256(norm(it["url"]).encode("utf-8")).hexdigest()
                cur.execute(
                    f"""INSERT INTO {SCHEMA}.news_item
                            (day,title,url,url_hash,summary,source_name,source_type,section_key)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                        ON CONFLICT (url_hash) DO UPDATE SET
                            title = EXCLUDED.title, summary = EXCLUDED.summary,
                            source_name = EXCLUDED.source_name,
                            source_type = EXCLUDED.source_type,
                            section_key = EXCLUDED.section_key""",
                    (it["day"], it["title"], it["url"], ch, it["summary"],
                     it["source"], it["source_type"], it["section_key"]))
        conn.commit()
        log(f"PG ingest: {len(items)} 条")
    except Exception as exc:                                    # noqa: BLE001
        log(f"warn: PG ingest 失败（{type(exc).__name__}），不影响构建")
        try:
            conn.rollback()
        except Exception:                                       # noqa: BLE001
            pass
