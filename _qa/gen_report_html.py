#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""qa_full_audit_report.json → HTML 深色驾驶舱风格"""
import json, os
from datetime import datetime

here = os.path.dirname(__file__)
with open(os.path.join(here, 'qa_full_audit_report.json'), 'r', encoding='utf-8') as f:
    d = json.load(f)

total = d['total']; passed = d['pass']; failed = d['fail']
rate = (passed * 100.0 / total) if total else 0

groups = []
for r in d['results']:
    gid = r['id'][0]
    if not groups or groups[-1][0] != gid:
        groups.append([gid, []])
    groups[-1][1].append(r)

GROUP_NAMES = {
    'A': ('A', '页面基础健康', '#4A9EFF'),
    'B': ('B', '导航与分区切换', '#58D68D'),
    'C': ('C', '表单与交互', '#F2C94C'),
    'D': ('D', '按钮 · 键盘 · WCAG', '#EB6F92'),
    'E': ('E', '链接与深链可达', '#BB6BD9'),
    'F': ('F', '数据展示与 rank.json', '#FF8C42'),
    'G': ('G', 'HTTP 与安全', '#00C2A8'),
    'H': ('H', '移动端多视口', '#7EC8E3'),
    'I': ('I', '内容子页注入器', '#E8894A'),
    'J': ('J', '数据一致性', '#A0D468'),
}

def esc(s):
    return (s or '').replace('&','&amp;').replace('<','&lt;').replace('>','&gt;')

html = []
html.append('''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>aihot-v2 全站自动化审计报告</title>
<style>
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: -apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif;
  background: linear-gradient(135deg,#0a0e1a 0%,#141b2d 100%); color:#e8ecf1; min-height:100vh;
  padding: 32px 20px; }
.container { max-width: 1280px; margin: 0 auto; }
.hero { background: linear-gradient(135deg, rgba(74,158,255,.08), rgba(88,214,141,.08));
  border: 1px solid rgba(255,255,255,.08); border-radius: 16px; padding: 32px;
  margin-bottom: 24px; backdrop-filter: blur(10px); }
.hero h1 { font-size: 28px; margin-bottom: 8px; background: linear-gradient(90deg,#4A9EFF,#58D68D);
  -webkit-background-clip: text; -webkit-text-fill-color: transparent; }
.hero .meta { color: #8b95a7; font-size: 14px; }
.hero .meta code { color: #e8ecf1; background: rgba(0,0,0,.3); padding: 2px 8px; border-radius: 4px; }

.scorecard { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 32px; }
.stat { background: rgba(255,255,255,.03); border: 1px solid rgba(255,255,255,.08);
  border-radius: 12px; padding: 20px; text-align: center; }
.stat .num { font-size: 40px; font-weight: 700; margin-bottom: 4px; }
.stat .lbl { font-size: 13px; color: #8b95a7; letter-spacing: 0.5px; }
.stat.pass .num { color: #58D68D; }
.stat.fail .num { color: #EB6F92; }
.stat.total .num { color: #4A9EFF; }
.stat.rate .num { color: #F2C94C; }

.coverage { background: rgba(255,255,255,.03); border: 1px solid rgba(255,255,255,.08);
  border-radius: 12px; padding: 20px 24px; margin-bottom: 32px; }
.coverage h2 { font-size: 18px; margin-bottom: 16px; color: #e8ecf1; }
.bar { display: grid; grid-template-columns: 200px 1fr 60px; gap: 12px; align-items: center;
  margin-bottom: 10px; font-size: 13px; }
.bar .label { color: #c5cbd6; }
.bar .track { background: rgba(0,0,0,.3); height: 20px; border-radius: 10px; overflow: hidden; position: relative; }
.bar .fill { height: 100%; border-radius: 10px; transition: width .3s; }
.bar .cnt { text-align: right; color: #8b95a7; font-family: 'SF Mono',Consolas,monospace; }

.group { background: rgba(255,255,255,.03); border: 1px solid rgba(255,255,255,.08);
  border-radius: 12px; padding: 20px 24px; margin-bottom: 16px; }
.group-header { display: flex; align-items: center; gap: 12px; margin-bottom: 16px; padding-bottom: 12px;
  border-bottom: 1px solid rgba(255,255,255,.06); }
.group-badge { width: 32px; height: 32px; border-radius: 8px; display: flex; align-items: center;
  justify-content: center; font-weight: 700; font-size: 15px; color: #fff; }
.group-title { font-size: 16px; font-weight: 600; color: #e8ecf1; flex: 1; }
.group-count { color: #8b95a7; font-size: 13px; font-family: monospace; }

.item { padding: 12px 16px; border-radius: 8px; margin-bottom: 8px; background: rgba(0,0,0,.2);
  border-left: 3px solid transparent; }
.item.pass { border-left-color: #58D68D; }
.item.fail { border-left-color: #EB6F92; background: rgba(235,111,146,.08); }
.item-header { display: flex; align-items: center; gap: 10px; margin-bottom: 4px; }
.item-icon { font-size: 16px; }
.item-id { font-family: monospace; color: #4A9EFF; font-size: 13px; font-weight: 600; }
.item-name { flex: 1; color: #e8ecf1; font-size: 14px; }
.item-detail { color: #8b95a7; font-size: 12px; padding-left: 26px; line-height: 1.6;
  font-family: 'SF Mono',Consolas,monospace; word-break: break-all; }

.suggestions { background: linear-gradient(135deg, rgba(242,201,76,.06), rgba(255,140,66,.06));
  border: 1px solid rgba(242,201,76,.2); border-radius: 12px; padding: 24px; margin-top: 24px; }
.suggestions h2 { color: #F2C94C; margin-bottom: 16px; }
.sug-item { padding: 12px 0; border-bottom: 1px solid rgba(242,201,76,.1); }
.sug-item:last-child { border-bottom: none; }
.sug-title { font-size: 14px; color: #e8ecf1; margin-bottom: 4px; }
.sug-desc { font-size: 13px; color: #8b95a7; line-height: 1.5; }
.sug-prio { display: inline-block; font-size: 11px; padding: 2px 8px; border-radius: 4px;
  margin-left: 8px; vertical-align: middle; }
.prio-high { background: rgba(235,111,146,.2); color: #EB6F92; }
.prio-mid  { background: rgba(242,201,76,.2); color: #F2C94C; }
.prio-low  { background: rgba(88,214,141,.2); color: #58D68D; }

.footer { text-align: center; color: #6b7382; font-size: 12px; margin-top: 32px; padding-top: 20px;
  border-top: 1px solid rgba(255,255,255,.06); }

@media (max-width: 720px) {
  .scorecard { grid-template-columns: repeat(2, 1fr); }
  .bar { grid-template-columns: 120px 1fr 50px; font-size: 12px; }
}
</style></head><body>
<div class="container">''')

# Hero
html.append(f'''
<div class="hero">
  <h1>🎯 aihot-v2 全站自动化审计报告</h1>
  <div class="meta">
    <div>审计时间：<code>{esc(d['ts'])}</code></div>
    <div style="margin-top:4px">目标站点：<code>{esc(d['origin'])}</code></div>
  </div>
</div>''')

# Scorecard
html.append(f'''
<div class="scorecard">
  <div class="stat total"><div class="num">{total}</div><div class="lbl">总判据</div></div>
  <div class="stat pass"><div class="num">{passed}</div><div class="lbl">通过</div></div>
  <div class="stat fail"><div class="num">{failed}</div><div class="lbl">失败</div></div>
  <div class="stat rate"><div class="num">{rate:.1f}%</div><div class="lbl">通过率</div></div>
</div>''')

# Coverage
html.append('<div class="coverage"><h2>📊 覆盖范围</h2>')
max_cov = max(d['coverage'].values()) or 1
for k, v in d['coverage'].items():
    gid = k.split('.')[0]
    color = GROUP_NAMES.get(gid, ('', '', '#888'))[2]
    pct = v * 100.0 / max_cov
    html.append(f'''
    <div class="bar">
      <div class="label">{esc(k)}</div>
      <div class="track"><div class="fill" style="width:{pct}%;background:{color}"></div></div>
      <div class="cnt">{v}</div>
    </div>''')
html.append('</div>')

# Groups
for gid, items in groups:
    code, name, color = GROUP_NAMES.get(gid, (gid, gid, '#888'))
    group_pass = sum(1 for i in items if i['pass'])
    html.append(f'''
<div class="group">
  <div class="group-header">
    <div class="group-badge" style="background:{color}">{esc(code)}</div>
    <div class="group-title">{esc(name)}</div>
    <div class="group-count">{group_pass}/{len(items)} 通过</div>
  </div>''')
    for it in items:
        cls = 'pass' if it['pass'] else 'fail'
        icon = '✅' if it['pass'] else '❌'
        html.append(f'''
  <div class="item {cls}">
    <div class="item-header">
      <span class="item-icon">{icon}</span>
      <span class="item-id">{esc(it['id'])}</span>
      <span class="item-name">{esc(it['name'])}</span>
    </div>
    {'<div class="item-detail">'+esc(it['detail'])+'</div>' if it['detail'] else ''}
  </div>''')
    html.append('</div>')

# Suggestions
html.append('''
<div class="suggestions">
  <h2>💡 后续改进建议（非阻断）</h2>
  <div class="sug-item">
    <div class="sug-title">补充 F6「数据端点」显式声明 <span class="sug-prio prio-mid">中</span></div>
    <div class="sug-desc">页面容器未标注 data-endpoint，一致性对账依赖全局 URL。建议在关键卡片/榜单容器上加
    <code>data-endpoint="/web/data/rank.json"</code> 便于自动化对账。</div>
  </div>
  <div class="sug-item">
    <div class="sug-title">CI 集成：定时巡检 + 告警 <span class="sug-prio prio-high">一般</span></div>
    <div class="sug-desc">将 _qa/qa_full_audit.js 加入 build_v2 定时后钩子；FAIL 时通过微信/钉钉 webhook 告警，
    做到每日零遗漏。</div>
  </div>
  <div class="sug-item">
    <div class="sug-title">视觉回归基线 <span class="sug-prio prio-mid">中</span></div>
    <div class="sug-desc">增加「screenshot + pixel diff」环节，防 CSS 改坏不触发 fail。可用 pixelmatch
    做逐像素对比，差异率 <1% 视为通过。</div>
  </div>
  <div class="sug-item">
    <div class="sug-title">外链健康巡检 <span class="sug-prio prio-mid">中</span></div>
    <div class="sug-desc">E1 目前只抽 50 条站内链接，20+ 外链未做 HEAD 检查（受 CORS 限制）。建议离线抽检
    外部域名（mp.weixin.qq.com / GitHub / 腾讯云等）。</div>
  </div>
  <div class="sug-item">
    <div class="sug-title">H1 移动端 1px 溢出 <span class="sug-prio prio-low">低</span></div>
    <div class="sug-desc">430px 下 .v2-seg-btn 右侧仍溢出 1~2px（阈值内未判 fail）。可继续压缩分区条
    边距，让移动端更紧凑。</div>
  </div>
</div>''')

# Footer
html.append(f'''
<div class="footer">
  <div>报告由 _qa/qa_full_audit.js 自动生成 · {d['total']} 项判据 · {d['pass']} 通过 · {d['fail']} 失败</div>
  <div style="margin-top:4px">
    脚本：qa_full_audit.js（CDP + HTTP + PG 三层验证） · 结果：qa_full_audit_report.json / .md / .html
  </div>
</div>
</div></body></html>''')

out_path = os.path.join(here, 'qa_full_audit_report.html')
open(out_path, 'w', encoding='utf-8', newline='\n').write('\n'.join(html))
print('HTML 报告已写入:', out_path, '(', os.path.getsize(out_path), 'B )')
