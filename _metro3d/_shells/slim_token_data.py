"""token-data.js 无损压缩 v2：列式 + 全局 delta + varint + base64，
外加 col2 推导（col2 = col3 + col4，97.8% 成立，例外单独存）与 col1 定长位打包。

真源与前端共享同一份解码逻辑，脚本内自带「编码→解码→逐行比对」自校验。
"""
import base64
import glob
import json
import re
import sys
import zlib

SRC = glob.glob("/var/www/aihot-v2/data/token-data.js")
SRC = SRC[0]
NCOL = 6
PAD = 1024  # col2 例外表的补 0 对齐余量


def zig(v):
    return (v << 1) if v >= 0 else ((-v << 1) - 1)


def unzig(u):
    return (u >> 1) if (u & 1) == 0 else -((u + 1) >> 1)


def venc(vals):
    out = bytearray()
    for v in vals:
        u = zig(v)
        while True:
            b = u & 0x7F
            u >>= 7
            if u:
                out.append(b | 0x80)
            else:
                out.append(b)
                break
    return bytes(out)


def vdec(buf):
    out, u, sh = [], 0, 0
    for b in buf:
        u |= (b & 0x7F) << sh
        if b & 0x80:
            sh += 7
        else:
            out.append(unzig(u))
            u, sh = 0, 0
    return out


def dlt(v):
    return [v[0]] + [v[i] - v[i - 1] for i in range(1, len(v))] if v else []


def undlt(v):
    o, a = [], 0
    for i, d in enumerate(v):
        a = d if i == 0 else a + d
        o.append(a)
    return o


def b64(b):
    return base64.b64encode(b).decode("ascii")


def main():
    s = open(SRC, encoding="utf-8").read()
    d = json.loads(re.search(r"=\s*(\{.*\})\s*;?\s*$", s, re.S).group(1))
    sess = d["sess"]

    counts, rows = [], []
    for it in sess:
        r = it.get("r", [])
        counts.append(len(r))
        for x in r:
            assert len(x) == 7 and x[6] == 0
            rows.append(x[:NCOL])
    n = len(rows)
    C = [[rows[i][c] for i in range(n)] for c in range(NCOL)]

    # col2 = col3 + col4 推导；例外 (idx, val)
    exc = [(i, C[2][i]) for i in range(n) if C[2][i] != C[3][i] + C[4][i]]
    eidx = [i for i, _ in exc]
    eval_ = [v for _, v in exc]

    # col1 定长 7 bit 打包（0..71 < 128）
    assert max(C[1]) < 128
    bits = bytearray()
    acc = 0
    nb = 0
    for v in C[1]:
        acc |= v << nb
        nb += 7
        while nb >= 8:
            bits.append(acc & 0xFF)
            acc >>= 8
            nb -= 8
    if nb:
        bits.append(acc & 0xFF)

    payload = {}
    for c in (0, 3, 4, 5):
        payload["c%d" % c] = b64(venc(dlt(C[c])))
    payload["c1"] = b64(bytes(bits))
    payload["c2x"] = b64(venc(dlt(eidx)))
    payload["c2v"] = b64(venc(eval_))

    # sess 元数据（w/id/t/st）必须原样保留，否则会话名/工作区归属全丢
    meta = [{"w": it.get("w"), "id": it.get("id"), "t": it.get("t"), "st": it.get("st")}
            for it in sess]

    obj = {
        "v": 2,
        "enc": "col-delta-varint-b64",
        "genMs": d.get("genMs"),
        "gen": d.get("gen"),
        "ws": d.get("ws"),
        "models": d.get("models"),
        "n": n,
        "ncol": NCOL,
        "cnt": counts,
        "sess": meta,
        "p": payload,
    }
    js = "window.D=" + json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + ";\n"

    # ===== 自校验：完整解码回原 7 列结构 =====
    back = json.loads(json.dumps(obj))
    p = back["p"]
    D = {}
    for c in (0, 3, 4, 5):
        D[c] = undlt(vdec(base64.b64decode(p["c%d" % c])))
    assert all(len(D[c]) == n for c in D), "col len mismatch"

    raw1 = base64.b64decode(p["c1"])
    c1 = []
    acc = 0
    nb = 0
    bi = 0
    while len(c1) < n:
        while nb < 7:
            acc |= raw1[bi] << nb
            nb += 8
            bi += 1
        c1.append(acc & 0x7F)
        acc >>= 7
        nb -= 7
    D[1] = c1
    assert c1 == C[1], "col1 bitpack mismatch"

    D[2] = [D[3][i] + D[4][i] for i in range(n)]
    xe = undlt(vdec(base64.b64decode(p["c2x"])))
    xv = vdec(base64.b64decode(p["c2v"]))
    assert len(xe) == len(xv) == len(exc), "exc len mismatch"
    for a, b in zip(xe, xv):
        D[2][a] = b
    assert D[2] == C[2], "col2 rebuild mismatch"

    for c in range(NCOL):
        assert D[c] == C[c], "col%d mismatch" % c

    # 会话切分还原 + 逐行与原 7 列比对
    orig = []
    for it in sess:
        orig.extend(it.get("r", []))
    rebuilt = [[D[c][i] for c in range(NCOL)] + [0] for i in range(n)]
    assert rebuilt == orig, "row level mismatch"

    # 元数据必须一字不差
    for si, it in enumerate(sess):
        m = back["sess"][si]
        for f in ("w", "id", "t", "st"):
            assert m.get(f) == it.get(f), "sess[%d].%s mismatch" % (si, f)

    old = len(s)
    new = len(js)
    print("原文件        : %8d B" % old)
    print("新文件        : %8d B  (%.1f%%)" % (new, 100.0 * new / old))
    print("gzip 后       : %8d B   (原 %d B)" % (len(zlib.compress(js.encode(), 9)),
                                               len(zlib.compress(s.encode(), 9))))
    print("行数/会话     : %d / %d" % (n, len(sess)))
    print("col2 例外     : %d 条" % len(exc))
    print("payload 明细  : %s" % {k: len(v) for k, v in payload.items()})
    print("自校验        : ✅ 6 列全部一致，%d 行逐行回放与原值完全相同" % n)

    if "--write" in sys.argv:
        open(SRC, "w", encoding="utf-8").write(js)
        print("✅ 已写入 %s" % SRC)
    else:
        open("/tmp/token-data.min.js", "w", encoding="utf-8").write(js)
        print("（未覆盖线上，产物在 /tmp/token-data.min.js；加 --write 才写入）")


main()