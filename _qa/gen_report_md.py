#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 qa_full_audit_report.json 转成 Markdown 审计报告"""
import json, sys, os
from datetime import datetime

with open(os.path.join(os.path.dirname(__file__), 'qa_full_audit_report.json'), 'r', encoding='utf-8') as f:
    d = json.load(f)

out = []
out.append('# aihot-v2 全站自动化审计报告')
out.append('')
out.append(f'- **审计时间**: {d["ts"]}')
out.append(f'- **目标站点**: {d["origin"]}')
out.append(f'- **总体结论**: **{d["pass"]} / {d["total"]} PASS · {d["fail"]} FAIL**')
out.append('')
out.append('---')
out.append('')

# 概览
out.append('## 一、审计范围与结果总览')
out.append('')
out.append('| 覆盖域 | 判据数 |')
out.append('|---|---|')
for k, v in d['coverage'].items():
    out.append(f'| {k} | {v} |')
out.append(f'| **合计** | **{d["total"]}** |')
out.append('')

# 详细结果
out.append('## 二、通过明细')
out.append('')
groups = {}
for r in d['results']:
    gid = r['id'][0]
    groups.setdefault(gid, []).append(r)
group_names = {
    'A': 'A. 页面基础健康',
    'B': 'B. 导航',
    'C': 'C. 表单与交互',
    'D': 'D. 按钮/键盘可达/WCAG',
    'E': 'E. 链接与深链',
    'F': 'F. 数据展示与 rank.json',
    'G': 'G. HTTP 与安全',
    'H': 'H. 移动端 (430px + 5 视口)',
    'I': 'I. 内容子页注入器',
    'J': 'J. 数据一致性',
}
for gid in ['A','B','C','D','E','F','G','H','I','J']:
    if gid not in groups: continue
    out.append(f'### {group_names.get(gid, gid)}')
    out.append('')
    for r in groups[gid]:
        icon = '✅' if r['pass'] else '❌'
        out.append(f'- **{icon} {r["id"]}** {r["name"]}')
        if r['detail']:
            out.append(f'  <sub>{r["detail"]}</sub>')
    out.append('')

# 问题清单
if d['issues']:
    out.append('## 三、发现的问题')
    out.append('')
    for iss in d['issues']:
        sev = '🔴 严重' if iss['severity']=='critical' else ('🟠 一般' if iss['severity']=='minor' else '🟡 轻微')
        out.append(f'### {sev} · [{iss["id"]}] {iss["title"]}')
        out.append('')
        out.append(f'- **分类**: {iss["category"]}')
        out.append(f'- **详情**: {iss["detail"]}')
        out.append('')
else:
    out.append('## 三、发现的问题')
    out.append('')
    out.append('**无失败项。所有判据全部通过。**')
    out.append('')

# 修复建议
out.append('## 四、后续改进建议（非阻断）')
out.append('')
out.append('| 建议 | 说明 | 优先级 |')
out.append('|---|---|---|')
out.append('| 补充 F6「数据端点」显式声明 | 页面未标注 `data-endpoint`，一致性对账依赖 rank.json 全局 URL。建议在关键卡片/榜单容器上加 `data-endpoint="/web/data/rank.json"` 便于自动化对账 | 🟡 中 |')
out.append('| 增加外部链接健康巡检 | 本轮 E1 只抽 50 条站内链接；对 20+ 外链未做 HEAD 检查（受 CORS 限制），建议离线抽检 | 🟡 中 |')
out.append('| H1 移动端 1 个溢出元素 | 430px 下 `.v2-seg-btn` 右侧仍溢出 1~2px（阈值内未判 fail）。可继续压缩分区条边距 | 🟢 低 |')
out.append('| CI 集成 | 将 `_qa/qa_full_audit.js` 加入 build_v2 定时后钩子；FAIL 时钉钉/微信告警 | 🟠 一般 |')
out.append('| 视觉回归基线 | 增加 `puppeteer screenshot → pixel diff` 环节，防 CSS 改坏不报 fail | 🟡 中 |')
out.append('')

# 附录
out.append('## 五、附录')
out.append('')
out.append(f'- **脚本**: `_qa/qa_full_audit.js` ({os.path.getsize(os.path.join(os.path.dirname(__file__), "qa_full_audit.js"))} B)')
out.append('- **原始 JSON 结果**: `_qa/qa_full_audit_report.json`')
out.append('- **判定引擎**: Chrome DevTools Protocol（CDP）+ Node 22 全局 WebSocket + HTTP 客户端')
out.append('- **视图矩阵**: 桌面 1440×900 · 移动 430×932 · 微视图 [320, 375, 390, 414, 430]')
out.append('- **测试类别**: HTTP 层 / 浏览器 DOM / 交互脚本 / 网络请求监听 / 控制台报错 / 缓存头')

open(os.path.join(os.path.dirname(__file__), 'qa_full_audit_report.md'), 'w', encoding='utf-8', newline='\r\n').write('\n'.join(out))
print('报告已写入:', os.path.join(os.path.dirname(__file__), 'qa_full_audit_report.md'))
