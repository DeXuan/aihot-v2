# -*- coding: utf-8 -*-
"""Register Loom in the aihot-v2 DIY_ARTICLES registry (idempotent, with backup)."""
import shutil, sys, datetime

P = '/opt/aihot-v2/build_v2/render.py'
bak = P + '.bak-' + datetime.datetime.now().strftime('%Y%m%d-%H%M%S')

entry = """  {
    "chip": "AI互动",
    "name": "Loom · 会思考的织布机",
    "url": "/web/loom/",
    "desc": "**零后端零账号的本地优先知识织布机**：块编辑器（/ 命令、拖拽排序、⌘Z 整组撤销）+ 双链与**块级引用** + 力导向图谱（3k 页 76fps，超 600 节点自动降采样）；**AI 站在你的图上**——Ask 先在库内检索证据再作答、Weave 沿边找出该连的线、Pulse 报告孤岛/沉睡/主题簇；**修改提案先审后改**：词级 diff 看清每处增删，接受才写入；**零下载语义层**：共现+PPMI+随机索引从你的词汇里学出概念关联，3k 页构建 757ms 且在 Worker 内不卡 UI；Markdown/JSON/zip 全量进出、声明式插件 JSON 即装即用、明暗双主题。195 单测 + 109 浏览器 e2e 守护，数据永不上传。",
    "priority": 1.9
  },
"""

src = open(P, encoding='utf-8').read()
if '/web/loom/' in src:
    print('ALREADY_REGISTERED')
    sys.exit(0)

shutil.copy(P, bak)
marker = 'DIY_ARTICLES = [\n'
if marker not in src:
    print('MARKER_NOT_FOUND'); sys.exit(1)
src = src.replace(marker, marker + entry, 1)
open(P, 'w', encoding='utf-8').write(src)
print('INSERTED, backup at', bak)
