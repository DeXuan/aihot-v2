"""DIY 渲染集群（#14 第一刀自 render.py 外置）。
依赖：renderers 的 esc/_link_attrs/render_block_head + datetime。
消费方：build_v2/render.py re-export（build_v2.py 与 tests 零改动）。"""
import datetime
import re

from renderers import _link_attrs, esc, render_block_head


APP_ICONS = {
    # 一脉 LINEAGE：一脉相承的家系分支（根-干-两支）
    "/web/lineage/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round"><path d="M16 8v7"/>'
        '<path d="M16 15l-6 4.5"/><path d="M16 15l6 4.5"/>'
        '<circle cx="16" cy="5.5" r="2.5"/><circle cx="10" cy="22" r="2.5"/>'
        '<circle cx="22" cy="22" r="2.5"/><path d="M10 24.5V28M22 24.5V28"/></svg>'),
    # PARALLAX 视差：径向分支星图（决策望远镜）
    "/web/parallax/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round"><circle cx="16" cy="16" r="9"/>'
        '<circle cx="16" cy="16" r="3"/><path d="M16 7v4M16 21v4M7 16h4M21 16h4"/>'
        '<circle cx="16" cy="5" r="1" fill="currentColor" stroke="none"/>'
        '<circle cx="27" cy="16" r="1" fill="currentColor" stroke="none"/>'
        '<circle cx="16" cy="27" r="1" fill="currentColor" stroke="none"/>'
        '<circle cx="5" cy="16" r="1" fill="currentColor" stroke="none"/></svg>'),
    # ECHO 回响：回声环 + 中心 Brier 点
    "/web/echo/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2"><circle cx="16" cy="16" r="11"/>'
        '<circle cx="16" cy="16" r="2.5" fill="currentColor" stroke="none"/>'
        '<circle cx="25" cy="16" r="2.5" fill="currentColor" stroke="none"/>'
        '<circle cx="7" cy="16" r="2.5" fill="currentColor" stroke="none"/></svg>'),
    # PLUMB 铅垂：垂线 + 铅锤三角
    "/web/plumb/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linejoin="round"><path d="M16 4v12"/>'
        '<path d="M16 16 L23 27 H9 Z"/><path d="M5 4h6" opacity=".5"/></svg>'),
    # AGORA 论：对峙交锋（两个三角互为攻击）
    "/web/agora/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linejoin="round"><path d="M10 6 L18 16 L10 26 Z"/>'
        '<path d="M22 6 L14 16 L22 26 Z"/><path d="M10 16h12" opacity=".5"/></svg>'),
    # AGORA 市：概率分布直方（群体聚合）
    "/web/agora-predict/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round"><path d="M5 27h22"/>'
        '<path d="M9 27V17M15 27V11M21 27V21M27 27V8"/></svg>'),
    # CHORD 弦：圆上两点连成的弦（关系连线）
    "/web/chord/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round"><circle cx="16" cy="16" r="11" opacity=".45"/>'
        '<circle cx="10" cy="23" r="3"/><circle cx="24" cy="10" r="3"/>'
        '<line x1="12" y1="21" x2="22" y2="12"/></svg>'),
    # RIFT 裂：一条主干裂成两岔（决策分叉 + 中轴虚线）
    "/web/rift/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M16 28V18"/><path d="M16 18 L8 5"/><path d="M16 18 L24 5"/>'
        '<path d="M16 18V11" stroke-dasharray="2 3" opacity=".5"/></svg>'),
    # RELIVE 拾光：沙漏 + 时光胶囊（记忆回望）
    "/web/relive.html": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M10 4h12"/><path d="M11 4c0 7 5 8 5 12s-5 5-5 12"/><path d="M21 4c0 7-5 8-5 12s5 5 5 12"/>'
        '<path d="M8 28h16" opacity=".5"/></svg>'),
    # TEMPO 时间流：表盘 + 已用扇形楔（时间预算审计仪）
    "/web/tempo/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="16" cy="16" r="11"/>'
        '<path d="M16 16 L16 5 A11 11 0 0 1 26.6 12.5 Z" opacity=".45" fill="currentColor" stroke="none"/>'
        '<path d="M16 16V9"/><path d="M16 16 L21.5 19" opacity=".8"/></svg>'),
    # NEXUS 枢：中心枢纽 + 四路辐条（人类 / AI / 市场 / 图谱 四源汇流）
    "/web/nexus-web/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="16" cy="16" r="3.2" fill="currentColor" stroke="none"/>'
        '<circle cx="6" cy="7" r="2.4"/><circle cx="26" cy="7" r="2.4"/>'
        '<circle cx="6" cy="25" r="2.4"/><circle cx="26" cy="25" r="2.4"/>'
        '<path d="M8 8.8 13.6 13.6M24 8.8 18.4 13.6M8 23.2 13.6 18.4M24 23.2 18.4 18.4"/></svg>'),
    # 涌现之界：中心生灵 + 放射生态（AI 涌现生态）
    "/web/emergentia.html": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round"><circle cx="16" cy="16" r="9"/>'
        '<circle cx="16" cy="16" r="3"/><path d="M16 7v4M16 21v4M7 16h4M21 16h4"/>'
        '<circle cx="16" cy="5" r="1" fill="currentColor" stroke="none"/>'
        '<circle cx="27" cy="16" r="1" fill="currentColor" stroke="none"/>'
        '<circle cx="16" cy="27" r="1" fill="currentColor" stroke="none"/>'
        '<circle cx="5" cy="16" r="1" fill="currentColor" stroke="none"/></svg>'),
    # 万相系列：三模式共用大肥鱼 IP（AI 创作伴侣/情绪共鸣/记忆传承）
    "/web/wanxiang/muse.html": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round"><circle cx="16" cy="16" r="9"/>'
        '<path d="M16 4v3M16 25v3M4 16h3M25 16h3"/>'
        '<circle cx="16" cy="16" r="3.5" fill="currentColor" stroke="none"/></svg>'),
    "/web/wanxiang/echo.html": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round"><path d="M16 5s-7 0-7 8c0 5 4 6 4 9v2h6v-2c0-3 4-4 4-9 0-8-7-8-7-8z"/>'
        '<path d="M13 27h6"/><path d="M16 5v18"/></svg>'),
    "/web/wanxiang/memory.html": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round"><rect x="5" y="8" width="22" height="17" rx="2"/>'
        '<path d="M5 13h22"/><path d="M11 8V5h10v3"/><path d="M12 18h8"/></svg>'),
    # 命途 Destiny：命运骰子（AI 人生剧场）
    "/web/destiny.html": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round"><rect x="7" y="7" width="18" height="18" rx="4"/>'
        '<circle cx="12" cy="12" r="1.5" fill="currentColor" stroke="none"/>'
        '<circle cx="20" cy="12" r="1.5" fill="currentColor" stroke="none"/>'
        '<circle cx="12" cy="20" r="1.5" fill="currentColor" stroke="none"/>'
        '<circle cx="20" cy="20" r="1.5" fill="currentColor" stroke="none"/>'
        '<circle cx="16" cy="16" r="1.8" fill="currentColor" stroke="none"/></svg>'),
    # 家药 MED：药丸 + 家庭守护圈（长辈用药提醒）
    "/web/med-reminder.html": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="6" y="11" width="20" height="10" rx="5" transform="rotate(-35 16 16)"/>'
        '<path d="M12.5 12.5l7 7" opacity=".7"/>'
        '<path d="M16 3v3M16 26v3" opacity=".45"/></svg>'),
    # 合同审查 REVIEW：文档 + 勾选/风险标记
    "/web/contract-review.html": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M9 4h9l5 5v19H9z"/><path d="M18 4v5h5"/>'
        '<path d="M12.5 17l2 2 4-4.5"/><path d="M12.5 23h7" opacity=".55"/></svg>'),
    # ListingAI 电商：价签 + 上升箭头（标题优化提效）
    "/web/listingai.html": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M17 4H5v12l11 11 12-12z"/><circle cx="11" cy="10" r="2"/>'
        '<path d="M19 21l5-5 3 3" opacity=".7"/><path d="M24 13v6h-6" opacity=".7"/></svg>'),
    # 关系助手 RELATION：双人对话气泡（陪伴与关系辅助）
    "/web/relation-helper.html": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M4 8h14v9H10l-4 4V17H4z"/><path d="M14 17h14v9h-3l-4 4v-4h-7z" opacity=".6"/>'
        '<circle cx="9" cy="12.5" r="1" fill="currentColor" stroke="none"/>'
        '<circle cx="13" cy="12.5" r="1" fill="currentColor" stroke="none"/></svg>'),
    # HOLDCO 人生董事会：董事会圆桌 + 六席（治理环）
    "/web/holdco/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<ellipse cx="16" cy="17" rx="10" ry="5.5"/>'
        '<path d="M6 17v4c0 3 4.5 5.5 10 5.5s10-2.5 10-5.5v-4" opacity=".5"/>'
        '<circle cx="16" cy="9" r="2.4"/><circle cx="6.5" cy="13" r="2.2"/>'
        '<circle cx="25.5" cy="13" r="2.2"/><circle cx="16" cy="25" r="1.8" opacity=".6"/></svg>'),
    # 校准台：同心环 + 准星（三工具同一校准语言）
    "/web/calibration/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round"><circle cx="16" cy="16" r="11"/>'
        '<circle cx="16" cy="16" r="5"/><circle cx="16" cy="16" r="1.6" fill="currentColor" stroke="none"/>'
        '<path d="M16 2v5M16 25v5M2 16h5M25 16h5"/></svg>'),
    # 价值引力场：铅垂线 + 引力轨道
    "/web/gravity/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linejoin="round"><path d="M16 3v15"/>'
        '<path d="M16 18 L23 29 H9 Z"/><ellipse cx="16" cy="16" rx="12" ry="5" opacity=".7"/></svg>'),
    # 人生预算：时钟 + 岔路菱形
    "/web/budget/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="13" cy="17" r="10"/><path d="M13 11v6l4 2.5"/>'
        '<path d="M24 5 L29 10 L24 15 L19 10 Z" opacity=".8"/></svg>'),
    # LEDGER 总账壳：账簿 + 交叠的两道读法（WEAVE 线索 / PRISM 矛盾）
    "/web/ledger/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M5 6h16v22H5z"/><path d="M21 10h6v18h-6z" opacity=".55"/>'
        '<path d="M9 11h8M9 15h8M9 19h5"/></svg>'),
    # GOVERNANCE 治理壳：盾徽 + 决议横线（董事会表决 / 治理指数）
    "/web/governance/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M16 3l10 4.5v8c0 5-4.2 8.6-10 10-5.8-1.4-10-5-10-10v-8z"/>'
        '<path d="M11 14h10M11 18.5h6"/></svg>'),
    # SHENGLING 生灵壳：一颗种子破土 + 分出的四条枝（涌现/命途/字灵/文始）
    "/web/shengling/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M16 29V13"/>'
        '<path d="M16 13c0-5 3.5-8 8-8-1 5-3.5 8-8 8z" opacity=".9"/>'
        '<path d="M16 18c0-4-3-6.5-7-6.5.8 4.2 3 6.5 7 6.5z" opacity=".55"/>'
        '<path d="M16 22.5l6 5M16 22.5l-6 5" opacity=".7"/>'
        '<circle cx="16" cy="13" r="1.2" fill="currentColor"/></svg>'),
    # 棱镜：白光射入三棱镜，分解为光谱（把分散的信号合成一个判断）
    "/web/prism/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M15 4 L25.5 23 H4.5 Z"/>'
        '<path d="M2 13.8 H11"/>'
        '<path d="M20 16.4 L29.5 11.8"/><path d="M20 18.5 H29.5"/>'
        '<path d="M20 20.6 L29.5 25.2"/></svg>'),
    # WEAVE 织：经纬线交织成网（把散在各处的记录织成一段人生叙事）
    "/web/weave/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M4 9 C11 4, 21 14, 28 9"/>'
        '<path d="M4 16 C11 11, 21 21, 28 16"/>'
        '<path d="M4 23 C11 18, 21 28, 28 23"/>'
        '<path d="M10 4 V28" opacity=".55"/><path d="M22 4 V28" opacity=".55"/></svg>'),
    # MANDATE 委任状：授权卷轴 + 火漆印（把「你授权 AI 做了什么」写成宪章）
    "/web/mandate.html": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M8 6.5h12a2.5 2.5 0 0 1 2.5 2.5v3"/>'
        '<path d="M8 6.5A2.5 2.5 0 0 0 5.5 9v13.5A3.5 3.5 0 1 0 9 26V6.5"/>'
        '<path d="M8 6.5A2.5 2.5 0 0 1 10.5 4H20.5"/>'
        '<path d="M20.5 4H26a1.5 1.5 0 0 1 1.5 1.5v8a2.5 2.5 0 0 0 2.5 2.5h1" '
        'opacity=".75"/>'
        '<path d="M17.5 13l2 2 3.5-4" opacity=".8"/></svg>'),
    # 吸引子：相空间轨道螺旋收敛到不动点
    "/web/attractor/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="16" cy="16" r="2.4" fill="currentColor" stroke="none"/>'
        '<path d="M16 16 C 22 10, 26 14, 22 20 C 18 26, 8 24, 9 16 C 10 8, 22 6, 25 12"/>'
        '<path d="M16 16 C 19 13, 21 15, 19.5 18 C 18 21, 13 20, 13.5 16"/>'
        '</svg>'),
    # 节律：24h 圆环 + 钟摆指针
    "/web/chrono/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="16" cy="16" r="11" stroke-opacity="0.5"/>'
        '<path d="M16 16 L 16 5"/>'
        '<path d="M16 16 L 23 19" stroke="#fbbf24"/>'
        '<circle cx="16" cy="16" r="1.6" fill="currentColor" stroke="none"/>'
        '</svg>'),
    # 风险敞口：P×I 四象限 + 一条上扬的敞口曲线
    "/web/stakes/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M5 27V5M5 27h22" stroke-opacity="0.55"/>'
        '<rect x="17" y="5" width="10" height="9" rx="2" fill="#ff5a5a" fill-opacity="0.22" stroke="#ff5a5a"/>'
        '<path d="M8 24l4-5 3 2 3-6 4 1" />'
        '<circle cx="22" cy="9.5" r="1.3" fill="#ff9a3d" stroke="none"/>'
        '</svg>'),
    # 提交：四格提交格 + 一条上扬的贡献线
    "/web/commit/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="5" y="5" width="9" height="9" rx="2" fill="#4ade80" fill-opacity="0.25" stroke="#4ade80"/>'
        '<rect x="18" y="5" width="9" height="9" rx="2" fill="#60a5fa" fill-opacity="0.22" stroke="#60a5fa"/>'
        '<rect x="5" y="18" width="9" height="9" rx="2" fill="#a78bfa" fill-opacity="0.22" stroke="#a78bfa"/>'
        '<rect x="18" y="18" width="9" height="9" rx="2" fill="#f472b6" fill-opacity="0.22" stroke="#f472b6"/>'
        '<path d="M7 9h5M20 9h5M7 22h5M20 22h5" opacity="0.7"/>'
        '</svg>'),
    # 熵增：8 舱碎片度 + 热寂预警 + 麦克斯韦妖
    "/web/entropy/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M12 3v6" stroke="#67e8f9"/>'
        '<path d="M12 9c-3 3-3 6 0 9s3 6 0 9" stroke="#67e8f9" stroke-width="1.2"/>'
        '<circle cx="12" cy="6" r="1.6" fill="#67e8f9" stroke="none"/>'
        '<path d="M4 17c2-1 3-3 3-5s-1-4-3-5" stroke="#fb7185" stroke-width="1"/>'
        '<path d="M20 17c-2-1-3-3-3-5s1-4 3-5" stroke="#fb7185" stroke-width="1"/>'
        '</svg>'),
    # 兆：星形 + 校准环
    "/web/omen/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M16 5 L18 12 L25 14 L18 16 L16 23 L14 16 L7 14 L14 12 Z" fill="currentColor" fill-opacity="0.18"/>'
        '<circle cx="16" cy="14" r="10.5" opacity="0.5"/>'
        '</svg>'),
    # 预测中心：三环交汇 + 中心概率点
    "/web/fate/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="16" cy="11" r="6.5" stroke-opacity="0.55"/>'
        '<circle cx="10.5" cy="20" r="6.5" stroke-opacity="0.55"/>'
        '<circle cx="21.5" cy="20" r="6.5" stroke-opacity="0.55"/>'
        '<circle cx="16" cy="16.5" r="1.8" fill="#2dd4bf" stroke="none"/>'
        '</svg>'),
    # 注意力：十字靶心（信息摄入的聚焦与分心）
    "/web/attention/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="16" cy="16" r="9"/>'
        '<path d="M16 7v18M7 16h18"/>'
        '<circle cx="16" cy="16" r="1.6" fill="currentColor" stroke="none"/>'
        '</svg>'),
    # GAME 局：棋盘格 + 对弈叉
    "/web/game/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round">'
        '<rect x="7" y="7" width="18" height="18" rx="3"/>'
        '<path d="M11.5 11.5l9 9M20.5 11.5l-9 9" stroke-opacity="0.7"/>'
        '</svg>'),
    # 治理台：六席环绕 + 中心裁决
    "/web/govern/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="12" y="12" width="8" height="8" rx="2" fill="currentColor" fill-opacity="0.18"/>'
        '<path d="M12 8.5h8M12 23.5h8M8.5 12v8M23.5 12v8"/>'
        '<path d="M6.5 6.5h3M6.5 6.5v3M25.5 6.5h-3M25.5 6.5v3"/>'
        '<path d="M6.5 25.5h3M6.5 25.5v-3M25.5 25.5h-3M25.5 25.5v-3"/>'
        '</svg>'),
    # 潮汐：两道浪线
    "/web/tide/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round">'
        '<path d="M4 20c3-3 6-3 9 0s6 3 9 0 3-2 6-2"/>'
        '<path d="M4 12.5c3-3 6-3 9 0s6 3 9 0 3-2 6-2" stroke-opacity="0.55"/>'
        '</svg>'),
    # 假设检验场：靶环 + 探针尖 + 到期结算的对勾（可证伪三件套）
    "/web/inquiry/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="15" cy="11" r="8"/><circle cx="15" cy="11" r="3.2" opacity="0.75"/>'
        '<path d="M9.6 16.4L4 27"/><path d="M4 27l1.2-3.6M4 27l3.6-1.2" opacity="0.85"/>'
        '<path d="M20.5 24.5l2.6 2.6 5-5.4" stroke-width="2"/>'
        '</svg>'),
    # 人生审计台：仪表盘 + 指针 + 偏航夹角（摩擦/偏航/账本同台）
    "/web/audit/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M5 23a11 11 0 1 1 22 0"/>'
        '<path d="M16 23l6.5-7.5" stroke-width="2"/>'
        '<circle cx="16" cy="23" r="2" fill="currentColor" stroke="none"/>'
        '<path d="M8 27h6M18 27h6" opacity="0.6"/>'
        '</svg>'),
    # 叙事编年：书脊 + 章节折线 + 地层横纹（故事弧线与沉积同源）
    "/web/chronicle/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M7 4h13l5 5v19H7z"/><path d="M20 4v5h5" opacity="0.75"/>'
        '<path d="M11 14h9M11 18h6" opacity="0.7"/>'
        '<path d="M10 23c2-1.4 4-1.4 6 0s4 1.4 6 0" opacity="0.9"/>'
        '</svg>'),
    # 频谱：谐振波纹 + 误差折线（双谱同台）
    "/web/spectrum/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M4 22c2-3 4-3 6 0s4 3 6 0 4-3 6 0 4-3 6 0"/>'
        '<path d="M4 15c2-3 4-3 6 0s4 3 6 0 4-3 6 0" stroke-opacity="0.6"/>'
        '<path d="M4 8l3-3 3 2 4-4 3 3 4-4 3 3 3-2" stroke-opacity="0.95"/>'
        '<circle cx="14" cy="3" r="1.4" fill="currentColor" stroke="none"/>'
        '</svg>'),
    # 锚：吊线 + 锚体（价值与风险的同一根铅垂线）
    "/web/anchor/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M16 4v19"/>'
        '<path d="M8 23h16"/>'
        '<path d="M16 23l-5.5 6h11z"/>'
        '<circle cx="16" cy="4" r="1.6" fill="currentColor" stroke="none"/>'
        '</svg>'),

    # 推演台：双环准星 + 四向刻度（四件套同看一段未来）
    "/web/simulation/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round"><circle cx="16" cy="16" r="11"/>'
        '<circle cx="16" cy="16" r="4.5"/>'
        '<path d="M16 2v4M16 26v4M2 16h4M26 16h4"/>'
        '<circle cx="16" cy="16" r="1.5" fill="currentColor" stroke="none"/></svg>'),
    # 疫：病毒传播（中心核 + 放射刺突 + 外围传播点）
    "/web/epidemic/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="16" cy="16" r="6"/>'
        '<path d="M16 4v4M16 24v4M4 16h4M24 16h4M7.5 7.5l2.8 2.8M21.7 21.7l2.8 2.8M24.5 7.5l-2.8 2.8M10.3 21.7l-2.8 2.8"/>'
        '<circle cx="26" cy="10" r="1.5" fill="currentColor" stroke="none"/>'
        '<circle cx="6" cy="22" r="1.3" fill="currentColor" stroke="none" opacity="0.75"/>'
        '</svg>'),

    # AURA：同心能量环 + 一束外溢的光
    "/web/aura/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="16" cy="16" r="11" stroke="#a78bfa" stroke-opacity="0.45"/>'
        '<circle cx="16" cy="16" r="7" stroke="#a78bfa" stroke-opacity="0.7"/>'
        '<circle cx="16" cy="16" r="3" fill="#a78bfa" stroke="none"/>'
        '<path d="M16 2v4M16 26v4M2 16h4M26 16h4" stroke="#4ade80" stroke-opacity="0.8"/>'
        '</svg>'),
    # SHED：一只正在倾倒的容器 + 落下的颗粒
    "/web/shed/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M9 6h14l-2.6 19H11.6z" stroke="#22d3ee"/>'
        '<path d="M13 11v9M19 11v9" stroke="#22d3ee" stroke-opacity="0.55" stroke-width="1.5"/>'
        '<circle cx="16" cy="27" r="1.4" fill="#22d3ee" stroke="none" opacity="0.9"/>'
        '<circle cx="13" cy="29.5" r="1" fill="#22d3ee" stroke="none" opacity="0.55"/>'
        '<circle cx="19" cy="29" r="0.9" fill="#22d3ee" stroke="none" opacity="0.4"/>'
        '</svg>'),
    # FORGE · 炉：七角星/熔炉
    "/web/forge-debate/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><polygon points="16,3 20,11 29,13 23,20 25,29 16,25 7,29 9,20 3,13 12,11"/><circle cx="16" cy="17" r="4" stroke-width="1.2"/></svg>'),

    # 风险敞口：P×I 四象限 + 一条上扬的敞口曲线
    "/web/stakes/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M5 27V5M5 27h22" stroke-opacity="0.55"/>'
        '<rect x="17" y="5" width="10" height="9" rx="2" fill="#ff5a5a" fill-opacity="0.22" stroke="#ff5a5a"/>'
        '<path d="M8 24l4-5 3 2 3-6 4 1" />'
        '<circle cx="22" cy="9.5" r="1.3" fill="#ff9a3d" stroke="none"/>'
        '</svg>'),
    # 梦：新月 + 三颗星
    "/web/dream/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M20 5a11 11 0 1 0 7 19 12.5 12.5 0 0 1-7-19z" fill="#c4b5fd" fill-opacity="0.28" stroke="#c4b5fd"/>'
        '<path d="M9 8l1.2 2.6L13 11.8l-2.8 1.2L9 15.6l-1.2-2.6L5 11.8l2.8-1.2z" fill="#fde68a" fill-opacity="0.5" stroke="#fde68a"/>'
        '<circle cx="14" cy="20" r="1" fill="#e5e7eb"/>'
        '<circle cx="10" cy="24" r="0.8" fill="#e5e7eb"/>'
        '<circle cx="17" cy="25" r="0.7" fill="#e5e7eb"/>'
        '</svg>'),
    # 章回：书卷与回目
    "/web/mythos/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M6 5h9a2 2 0 0 1 2 2v20a2 2 0 0 0-2-2H6z"/>'
        '<path d="M26 5h-9a2 2 0 0 0-2 2v20a2 2 0 0 1 2-2h9z"/>'
        '<path d="M10 11h4M10 15h4M18 11h4M18 15h4" stroke-opacity="0.6"/>'
        '</svg>'),
    # 化石：三层地层剖面 + 化石壳
    "/web/fossil/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M5 12h22M5 19h22M5 26h22"/>'
        '<path d="M5 26v-7h22v7" opacity="0.55"/>'
        '<path d="M9 12c1.6-2 4.2-2 5.4 0c1 1.7 3.2 1.7 4.2 0c1.4-2.2 4.4-2 5.8.4"/>'
        '<ellipse cx="20.5" cy="22.2" rx="3.6" ry="2.3" transform="rotate(-14 20.5 22.2)" '
            'opacity="0.85"/>'
        '<circle cx="20.5" cy="22.2" r="0.9" fill="currentColor" stroke="none"/>'
        '</svg>'),

    # 协定：双向箭头 + 中间天平
    "/web/pacts/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M4 13h9M4 13l3-3M4 13l3 3"/>'
        '<path d="M28 19h-9M28 19l-3-3M28 19l-3 3"/>'
        '<path d="M16 6v20"/><path d="M10 9h12"/>'
        '<path d="M7 9l-2 4h4zM25 9l-2 4h4z" opacity="0.8"/>'
        '</svg>'),
    # 异端：被划掉的旧信条 + 新芽
    "/web/heresy/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="7" y="6" width="18" height="20" rx="2"/>'
        '<path d="M11 12h10M11 16h10M11 20h6"/>'
        '<path d="M9 27L25 5" opacity="0.85"/>'
        '<path d="M24 22c2 0 3 2 2.4 4c-1.4.6-3.4 0-3.4-1.6c0-1 .5-2 1-2.4z" opacity="0.8"/>'
        '</svg>'),
    # 语纹：田字格 + 朱砂笔锋
    "/web/idiom/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.7" stroke-linecap="round">'
        '<rect x="5" y="5" width="22" height="22" rx="1.5" opacity="0.75"/>'
        '<path d="M16 5v22M5 16h22" opacity="0.3"/>'
        '<path d="M10 11c2.4 1.6 4.6 4 6.2 6.4"/>'
        '<path d="M22 12c-1.8 4.4-5.4 7.6-10 9.4"/>'
        '<circle cx="22" cy="21" r="2.2" fill="currentColor" stroke="none" opacity="0.85"/>'
        '</svg>'),
    # 替身：真身圆 + 偏离的替身点 + 分叉线
    "/web/proxy/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.9" stroke-linecap="round">'
        '<circle cx="12" cy="20" r="6.5"/>'
        '<path d="M12 20c3-1.4 6.4-2.2 10-2.4" stroke-dasharray="2 2.4"/>'
        '<circle cx="25" cy="10" r="3.2" opacity="0.85"/>'
        '<path d="M8 6l1.6 3M6 10l3 -.4" opacity="0.55"/>'
        '</svg>'),
    # 摩擦：两个状态节点 + 中间砂纸
    "/web/friction/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="6.5" cy="16" r="3.2"/><circle cx="25.5" cy="16" r="3.2" opacity="0.8"/>'
        '<path d="M10.5 16h11" stroke-dasharray="1.6 2.2"/>'
        '<path d="M13 11l2.4 3-2.4 3M19 11l-2.4 3 2.4 3" opacity="0.75"/>'
        '<path d="M12 22h8" stroke-width="1.2" opacity="0.5"/>'
        '</svg>'),
    # 光环：中心人 + 环绕光弧 + 能量双向箭头
    "/web/halo/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.9" stroke-linecap="round">'
        '<circle cx="16" cy="16" r="3.4" fill="currentColor" stroke="none"/>'
        '<ellipse cx="16" cy="16" rx="11" ry="6.4" opacity="0.55"/>'
        '<ellipse cx="16" cy="16" rx="7.2" ry="4" opacity="0.35" stroke-dasharray="2 2"/>'
        '<path d="M27 16l-2-2M27 16l-2 2" opacity="0.9"/>'
        '<path d="M5 16l2-2M5 16l2 2" opacity="0.9"/>'
        '</svg>'),
    # 传：书脊 + 章节折线 + 弧线
    "/web/saga/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M7 5h18v22H7z"/><path d="M7 5v22" opacity="0.5"/>'
        '<path d="M10 12c1.6-2.8 3.2 2.6 4.8 0c1.6-2.6 3.2 3 4.8 0.4c1.5-2.4 3.1 1.4 4.4 2.6" '
            'stroke-width="1.6" opacity="0.95"/>'
        '<path d="M10 22h6" opacity="0.55"/>'
        '</svg>'),
    # 试：AB 双组 + 随机化分块
    "/web/trial/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="5" y="7" width="9" height="18" rx="1.5" opacity="0.5"/>'
        '<rect x="18" y="7" width="9" height="18" rx="1.5"/>'
        '<path d="M8 12h3M8 16h3M8 20h3" opacity="0.75"/>'
        '<path d="M21 12h3M21 16h3M21 20h3"/>'
        '<path d="M4 4.5l2.4 2.4-2.4 2.4" opacity="0.6" stroke-width="1.4"/>'
        '</svg>'),
    # 探针：探针尖 + 目标环 + 校准点
    "/web/probe/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="21" cy="11" r="6.2"/><circle cx="21" cy="11" r="2.4"/>'
        '<path d="M16.4 15.6L5 27"/><path d="M5 27l1.4-4.2M5 27l4.2-1.4" opacity="0.8"/>'
        '<path d="M18.5 21.5l2.6 2.6" opacity="0.45" stroke-width="1.3"/>'
        '</svg>'),
    # 漂：罗盘——虚线正北，指针偏出夹角
    "/web/drift/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="16" cy="16" r="12"/>'
        '<path d="M16 6.5v19" stroke-dasharray="2.4 2.6" opacity="0.45"/>'
        '<path d="M16 16l7.2-4.3"/>'
        '<path d="M23.2 11.7l-3.2.3M23.2 11.7l-.3 3.2" opacity="0.8"/>'
        '<path d="M16 9.8a6.2 6.2 0 0 1 5.37 3.1" opacity="0.55"/>'
        '<circle cx="16" cy="16" r="1.3" fill="currentColor" stroke="none"/>'
        '</svg>'),
    # 审计仪壳：仪表盘——多表盘线
    "/web/shenji/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="16" cy="16" r="11"/>'
        '<path d="M16 5v5M16 22v5M5 16h5M22 16h5"/>'
        '<path d="M16 16l5.3-3.2"/>'
        '<circle cx="16" cy="16" r="1.3" fill="currentColor" stroke="none"/>'
        '</svg>'),
    # 实验台壳：烧杯——烧杯体 + 测量线
    "/web/shiyantai/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M11 6h10v16H11zM9 8h14M9 13h14M9 18h14"/>'
        '<path d="M11 24h10M16 24v-4M13 24h-2M19 24h-2"/>'
        '<circle cx="16" cy="16" r="1.3" fill="currentColor" stroke="none"/>'
        '</svg>'),
    # DEEPTIME 深时：时间纵轴 + 聚焦透镜（对数缩放隐喻）
    "/web/deeptime/": ('<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round">'
        '<path d="M16 3v26"/>'
        '<path d="M10 8h12M10 15h12M10 22h12" stroke-opacity="0.55"/>'
        '<circle cx="16" cy="15" r="6.2" stroke="#4ade80" stroke-opacity="0.9"/>'
        '<circle cx="16" cy="15" r="1.7" fill="#4ade80" stroke="none"/>'
        '</svg>'),
}


DIY_APP_CATS = [
  {
    "name": "跨应用整合与聚合工作台",
    "basis": "把多个独立工具/账本收进一个 tab 壳，或读多个账本做统一分析 → 已用了多个 DIY 应用、想一次看清或做交叉检测",
    "apps": [
      "/web/ledger/",
      "/web/calibration/",
      "/web/gravity/",
      "/web/budget/",
      "/web/simulation/",
      "/web/shengling/",
      "/web/governance/",
      "/web/spectrum/",
      "/web/wanxiang/wanxiang.html",
      "/web/fate/",
      "/web/shenji/",
      "/web/weave/",
      "/web/prism/",
      "/web/inquiry/",
      "/web/audit/",
      "/web/chronicle/",
    ],
    "note": "均为「多合一」壳或跨账本读取型；万相 · 大肥鱼是三模式合一入口，与三个独立模式页为壳—子关系，非重复项"
  },
  {
    "name": "假设检验与预测校准",
    "basis": "把预测/信念写成可证伪命题，到期结算，用 Brier、校准曲线、二项检验量判断准不准 → 复盘自己的判断偏差",
    "apps": [
      "/web/omen/",
      "/web/agora/",
      "/web/forge-debate/",
      "/web/shiyantai/"
    ],
    "note": "AGORA 论偏论证裁决、FORGE · 炉偏多智能体辩论，共同落在「判断质量」"
  },
  {
    "name": "风险、决策与资源推演",
    "basis": "概率×影响、蒙特卡洛、纳什均衡、ROI 排序 → 重大选择、资源配置、授权 AI 前的代价评估",
    "apps": [
      "/web/stakes/",
      "/web/game/",
      "/web/tide/",
      "/web/shed/",
      "/web/mandate.html",
      "/web/holdco/",
      "/web/govern/",
      "/web/life-sim/"
    ],
    "note": "HOLDCO / GOVERN 是「把人生当公司治理」，与 AI 代理授权类不同"
  },
  {
    "name": "时间、节律与行为追踪",
    "basis": "每日短记录 → 曲线／热力图／streak／系数矩阵 → 习惯、精力、注意力、睡眠管理",
    "apps": [
      "/web/chrono/",
      "/web/commit/",
      "/web/entropy/",
      "/web/attention/",
      "/web/aura/",
      "/web/epidemic/",
      "/web/dream/",
      "/web/mp-20261031-attractor-phase-space.html"
    ],
    "note": "吸引子 ATTRACTOR 专栏仅以文章形式出现、无独立应用卡片，按「识别生活状态模式」归入"
  },
  {
    "name": "关系、情感与记忆账本",
    "basis": "对人或往事做双向记账、回望、共鸣 → 关系维护、情绪陪伴、回忆留存",
    "apps": [
      "/web/lineage/",
      "/web/relation-helper.html",
      "/web/relive.html",
      "/web/xinliu.html",
      "/web/wanxiang/echo.html",
      "/web/wanxiang/memory.html",
      "/web/family-tree/"
    ],
    "note": "一脉 LINEAGE 是家庭代际记忆的结构化账本（谱系+时间河+时代切片），为本类主入口；后三项同时是 AI 网关驱动的生成式应用，按主功能归此"
  },
  {
    "name": "叙事生成与文本审计",
    "basis": "把记录编译成章回/故事，或分析语言指纹、指标可信度、错误模式 → 自我表达与结构性复盘",
    "apps": [
      "/web/mythos/"
    ],
    "note": "织 WEAVE 的叙事能力属此类，但主类别已取「跨应用整合」，不重复计数"
  },
  {
    "name": "生成式涌现沙盒与 AI 创作",
    "basis": "AI 网关驱动粒子／生态／汉字／音画演化，断网自动降级、离线可玩 → 创作陪伴与互动娱乐",
    "apps": [
      "/web/emergentia.html",
      "/web/wanxiang/muse.html",
      "/web/ziling_v2.html",
      "/web/yilu.html",
      "/web/sonic.html",
      "/web/echo.html",
      "/web/fengshui.html",
      "/web/ink.html"
    ],
    "note": "回响 Echo 是文明演化沙盒，与校准台子应用「回响 ECHO」不是同一应用"
  },
  {
    "name": "垂直场景事务助手",
    "basis": "针对一件具体现实任务做抽取、生成、提醒或导出 → 一次性办事",
    "apps": [
      "/web/med-reminder.html",
      "/web/contract-review.html",
      "/web/listingai.html",
      "/web/mp-20261022-family-keeper-app.html",
      "/web/morncard/",
      "/web/eventdeck/"
    ],
    "note": "AI 家庭事务管家为「小程序方案 + 可交互原型」，非完整上线应用"
  },
  {
    "name": "工具生成与 AI 代理治理",
    "basis": "用自然语言让模型产出可运行小工具，或把 AI 代理权限写成可审计宪章 → 自己造工具、授权前看风险",
    "apps": [
      "/web/forge/"
    ],
    "note": "FORGE 铸与 FORGE · 炉功能不同，不合并"
  },
  {
    "name": "科普可视化与时间叙事",
    "basis": "把复杂知识压缩成可缩放、可漫游的一屏视觉结构 → 想理解尺度与时间跨度本身，而不是管理个人数据",
    "apps": [
      "/web/deeptime/"
    ],
    "note": "深时 DEEPTIME 是唯一不做个人记账的应用：它只呈现尺度（138 亿年 → 此刻），与「量化套件」的自我测量路线刻意区分"
  }
,
  {
    "name": "人机协作协议与个人接口",
    "basis": "把「我是谁、怎么思考、什么不能碰、什么时候最强」编译成任何 AI 都能读懂的固定规范 → 换模型、换工具、换团队时不用重新解释自己",
    "apps": [
      "/web/humanport/"
    ],
    "note": "与「工具生成与 AI 代理治理」不同：那边是让 AI 造工具/管代理，这边是给人本身定义一份可版本化、可验证、可带走的协作协议；接口卡与握手测试是其标志性输出"
  }
]


DIY_APP_MERGES = {
  "/web/mp-20261031-weave-weave-storyteller.html": "/web/weave/",
  "/web/mp-20261101-stakes-risk-exposure.html": "/web/stakes/",
  "/web/mp-20261101-commit-version-control.html": "/web/commit/",
  "/web/mp-20261101-entropy-life-entropy.html": "/web/entropy/",
  "/web/mp-20261103-aura-energy-field.html": "/web/aura/",
  "/web/mp-20261103-shed-subtraction.html": "/web/shed/",
  "/web/mp-20261103-forge-personal-software.html": "/web/forge/",
  "/web/mp-20261107-dream-audit.html": "/web/dream/",
  "/web/mp-20261107-mythos-narrative-engine.html": "/web/mythos/",
  "/web/mp-20261031-mandate-charter.html": "/web/mandate.html",
  "/web/mp-20261101-chrono-circadian.html": "/web/chrono/"
}


DIY_APP_BOUNDARY = [
  [
    "名称不同但指向同一应用",
    "11 篇「专栏文章」均为同名应用的介绍文章，已合并为对应应用下的「延伸阅读」；应用数以实际分类卡为准，文章页仍可访问。"
  ],
  [
    "名称相近但实为不同应用",
    "回响 Echo（文明演化沙盒）／回响 ECHO（校准台子应用）／共演肥鱼 · Echo（情绪共鸣器）；AGORA 论／市 AGORA；FORGE 铸／FORGE · 炉；字灵 Ziling v2.0／字活 ZILING —— 均按「不臆测」保留为独立条目或随壳归类。"
  ],
  [
    "仅描述中提及、无独立卡片",
    "聚合壳内子应用（ECHO、AGORA 市、NEXUS、PLUMB、CHORD、TEMPO、RIFT、PARALLAX、RESONANCE、SPECTRA、GENESIS、ZILING、DESTINY、STATUS、PLATE 等）随所属聚合壳归类，不单列。"
  ],
  [
    "跨类别应用",
    "织 WEAVE、棱镜 PRISM、委任状 MANDATE、FORGE · 炉、AGORA 论、吸引子 ATTRACTOR、心流花园等按主功能只计入一个主类别，备选类别见分组备注。"
  ],
  [
    "范围边界",
    "仅统计 DIY 专栏「AI 应用」区；「专栏文章」区的硬件／运维／评测／指南报告不属于 AI 应用，未纳入；专栏外未出现的名称一律未补充。"
  ]
]


DIY_ARTICLES = [
{
    "chip": "AI 应用",
    "name": "人生模拟器 · 33 岁，五关选择，八种人生",
    "url": "/web/life-sim/",
    "desc": "**33→60 岁人生路径推演**：定居、伴侣、职业、副业、生育五关，8 种人生原型、15 类随机事件、12 节点时间轴，生成结局卡、八维雷达、综合评分与档案图鉴；含逐年表与 CSV 导出、隐藏伴侣属性、05 二元/概率掷骰。**仅限登录用户访问**。173 条自动化断言、Chromium/Firefox/WebKit、iPhone 13/SE/16 Pro Max/Pixel 5/iPad Mini 与 axe/像素回归全绿。",
    "priority": 1.15
  },
    # 2026-11-25：新增「workbuddy 沙箱节点软件升级报告」（第四轮全节点升级，升级台账 chip，
    # 与 PC 全软件升级报告 p=3 同区相邻；纯文章卡，非 AI 应用）。
    {
    "chip": "AI 应用",
    "name": "族谱 FAMILY TREE · 五世同堂的数字家谱：三种世系视图、考证协作与多家族",
    "url": "/web/family-tree/",
    "desc": "**不是一棵能看的树，而是一部能考据、能多人共修、能带走的家史数据库**。关系用**关系实体**建模（生/养/继/抚/认 + 确信度，婚/伴侣/妾 + 存续状态），天然支持多婚、过继、存疑。**双布局世系视图**：缩进列表与自上而下结构图一键切换（逐节点展开收起、缩放滚动，切换布局保留收起集合与选中节点），配**深浅色主题**（跟随系统或手动切换）。**字段级隐私 L0/L1/L2** 在接口层脱敏，联系方式 AES-256-GCM 加密，已故满百年自动放宽。**多人协作**：邀请码注册并绑定本人节点、建议修改走审核流、乐观锁防覆盖、全量审计 before/after。**考证体系**：来源库—收藏地—引文三层、故事 Markdown 版本可回滚、照片按可见级别过滤。**唯一能把「他该叫什么」算出来的家谱**：称谓推导覆盖高祖至玄孙、伯叔姑舅姨、堂表、侄甥、姻亲，含反向称谓与五服，**六区方言词表并可自定义词条**。还有祖先盘/沙漏 SVG、**服务端原生 PDF**（宗谱/个人谱/洞察报告）、本地地图（可选真实瓦片）、家族洞察与字辈符合度、口述/表格建谱（祖辈旁系自动补中间代）、旧谱 OCR 适配、资料完整度核查、自定义关联角色、GEDCOM/Excel 双向、备份与事务恢复、TOTP、**PWA 离线可开**、**多家族租户隔离**。**271 单元 + 207 接口 + 5 并发 + 114 浏览器 E2E 全绿**；五世同堂演示谱开放只读访客 **visitor / visit-2026**。",
    "priority": 1.18
  },
    {
    "chip": "1024 专题",
    "name": "Hello World 时光机 · 一行问候走了八十年",
    "url": "/web/hello-world-tm/",
    "desc": "**从 1946 的打孔卡到 2026 的提示词**，八个年代各一个不可跳过的亲手动作：打孔拼出字母 H 的二进制、在 FORTRAN 机房敲大写语句、在 C 终端敲 printf、在机房敲 BASIC 再 RUN、写一行 HTML 看迷你浏览器点亮、滑动解锁初代 iPhone、最后用一句话让 AI 生成代码。**音效全部 WebAudio 合成，零图片零外链**；字体与配色随年代演进（米黄卡片→黑绿终端→琥珀屏→灰白万维网→玻璃→暗紫），每站附一条时代梗注释，25 秒无操作自动替敲兜底。收尾生成 **4:5「我的代码编年史」分享卡**：人格称号、七行年代代码、用时与手滑统计，一键保存 PNG。56KB 单文件、离线可跑。",
    "priority": 1.2
  },
    {
    "chip": "AI 应用",
    "name": "人机接口 HUMAN PORT · 把自己编译成任何 AI 都能读懂的说明书",
    "url": "/web/humanport/",
    "desc": "**模型会换，你不该被重置**：8 个模块、44 个问题，把你编译成一份**可版本化、可验证、可带走**的个人上下文规范（HPS）：身份坐标 / 思维引擎 / 决策规则 / 沟通协议 / 精力节奏 / 边界红线 / 记忆策略 / 当前上下文。**选项即条款、回答即 spec**，右侧实时长出你的规范；**握手实验室**用 3 个真实场景对比「裸模型 vs 加载你的接口」，看它到底懂没懂；**兼容性引擎**把两个人的接口摊开，看冲突在哪、生成团队协议。**导出 HUMAN.md / human.json / 接口卡 PNG / 分享链接**，换模型、换工具、换团队，接口跟着你走。零后端、零账号、零外链，**数据不出浏览器**、离线可跑、258KB 单文件。",
    "priority": 1.05
  },
    {
    "chip": "数据可视化",
    "name": "STRATA · 层积 —— 一个会「长地层」的时间日记",
    "url": "/web/strata/",
    "desc": "**每天 30 秒记一笔（心情 + 精力 + 一件小事），它就变成一根彩色柱子里的一条纹**；日子越久柱子越长，点任意一条能回到那天。**「换个时代」**用采集/工业/信息/智能/后稀缺五套价值观重新评价同一段日子——不是日子变了，是看它的眼睛变了；情绪特别强、分量特别重的日子会**结晶成化石**，3 枚可合成遗物。deeptime 看宇宙 138 亿年，STRATA 看你的一辈子。单文件 80KB、零依赖、纯本地、离线可跑，1000+ 天仍 60fps。",
    "priority": 1.45
  },
    {
    "chip": "AI 应用",
    "name": "一脉 LINEAGE · 把三代人放进同一条时间河：本地优先的家庭时间机器",
    "url": "/web/lineage/",
    "desc": "**谱·河·镜·声·书·守 六仪一守**的家庭时间机器：「谱」3 分钟向导立起三代、自动分层家族树；签名件「河」把全家放进同一条时间河——每人一条河带、事件是水滴、**时代切片是河底地层**，游标拖到任何一年立刻合成「那一年全家是什么状态」卡（谁几岁、发生了什么、当年工资物价大事）；「镜」做**同岁对照**——爷爷 30 岁 vs 你 30 岁同屏（年代切片对读），一键导出 1080px 对照卡 PNG；「声」把长辈口述录进本机 IndexedDB（不支持录音时降级文字口述），**数据永不上传**；「书」一键生成章回体家史册（按代分卷、按人分回）可打印可导出 HTML；「守」给出沉默预警（最年长×0 条口述优先采录）、备份健康提醒与 JSON 导入导出、老物件登记。v1.1「迁」：**迁徙示意图**（内置 83 城等经纬投影、事件/生卒地自动提取足迹、同路线家人合并一条线、标签避让、未定位地点如实列出）+ **老照片影像墙**；v1.2「时间胶囊」：写给后人的字条**封存到指定年份才开封**——开封前连页面都只显示标题，正文绝不进 DOM；v1.3：**GEDCOM 5.5.1 导入**（子集解析器、日期全格式/ABT/BET、PLAC 逗号截断、关系装配、冲突警告）。「时代」页公开 40+ 年份切片口径供纠错。**39 项 Node 自动化测试 + 10 路由浏览器 E2E 全绿守护**；零外链、零账号、单文件离线可跑——家史长在国史里，趁来得及。",
    "priority": 1.55
  },
    {
    "chip": "AI 应用",
    "name": "深时 DEEPTIME · 138 亿年，一块屏幕",
    "url": "/web/deeptime/",
    "desc": "一台可缩放的时间显微镜：滚轮从大爆炸（138 亿年前）一路放大到此刻。**对数时间轴 + 非线性版面锚点**，让宇宙 138 亿年与人类 5000 年同屏可读；**86 个里程碑**分七色（宇宙/地球/生命/人/文明/科学/智能）+ **43 个中国历史节点**双栏对照、**宇宙年历**（138 亿年压成一年）、**90 秒 11 章自动巡航**、完整快捷键与帮助面板、浏览位置写入地址栏、事件深链分享；单文件 76KB、零依赖、离线可跑，数据不出浏览器。v2.1：iPhone 专项适配（无 notch/灵动岛遮挡、跟随安全区、禁用双击缩放、标尺随缩放实时刷新、站点浅色主题下可读性加固、移动端避让右下浮标）。",
    "priority": 1.85
  },
    {
    "chip": "AI互动",
    "name": "Loom · 会思考的织布机",
    "url": "/web/loom/",
    "desc": "**零后端零账号的本地优先知识织布机**：块编辑器（/ 命令、拖拽排序、⌘Z 整组撤销）+ 双链与**块级引用** + 力导向图谱（3k 页 76fps，超 600 节点自动降采样）；**AI 站在你的图上**——Ask 先在库内检索证据再作答、Weave 沿边找出该连的线、Pulse 报告孤岛/沉睡/主题簇；**修改提案先审后改**：词级 diff 看清每处增删，接受才写入；**零下载语义层**：共现+PPMI+随机索引从你的词汇里学出概念关联，3k 页构建 757ms 且在 Worker 内不卡 UI；Markdown/JSON/zip 全量进出、声明式插件 JSON 即装即用、明暗双主题。195 单测 + 109 浏览器 e2e 守护，数据永不上传。",
    "priority": 1.9
  },
    {
    "chip": "AI互动",
    "name": "缪斯 Muse · 一笔生灵",
    "url": "/web/muse/",
    "desc": "输入任意种子，浏览器里当场生成一个独一无二的艺术化数字人：九种风格（水墨/赛博/油画/动漫/像素/粘土/水彩/浮世绘/全息）程序化渲染，含**真 3D 点云全息风格**（1369 点深度排序 + 法线光照 + Fresnel 边缘光）。同一种子永远长同一张脸、同一个声线、同一个人格记忆——角色真正归你所有。可捏脸覆写、双人同台让两位缪斯 AI 对谈、实时流式对话配 viseme 口型与情绪光效、手势与状态机、视频录制与快照导出；零安装、零依赖、零 GPU，单文件离线可跑。",
    "priority": 1.8
  },
    {
    "chip": "数据看板",
    "name": "码上创大赛 · 投稿项目价值创意看板",
    "url": "/web/vb-board/",
    "desc": "CSDN 码上创 vibe building 大赛全量投稿「洞察版」看板：价值榜 / 创意榜 / 黑马榜三榜与双料冠军交叉分析、价值×创意四象限、四大跨界风向解读，附全项目可搜索浏览器与 CSV 导出；与精选策展「工具版」看板互为补充",
    "priority": 1
  },
    {
    "chip": "AI互动",
    "name": "神经星云 NeuroVerse · 亲手养大一个 AI",
    "url": "/web/neuroverse/",
    "desc": "三分钟在浏览器里亲手训练一个神经网络：**3D 神经星座**可拖拽旋转，**决策边界**如极光般实时成形，信号光脉冲在星云中穿行；五种数据集、可调架构与超参，看它从混沌中睁开眼睛。**分享即挑战**——把战绩传给朋友，看谁能驯服这片星云。纯前端零依赖，数据不出浏览器",
    "priority": 1.5
  },
    {
    "chip": "数据可视化",
    "name": "VibeCity 码上创之城 · 411 栋灵感之楼",
    "url": "/web/vb-city/",
    "desc": "把 CSDN 码上创 vibe building 大赛全部 453 份投稿（去重 410 项），程序化生成一座可以走进去的 3D 城市：每项目一栋楼、分类即街区、票数即楼高，Top 人气楼顶 beacon 光柱；白昼写实大气天空 / 霓虹夜景一键切换，搜索项目名飞行定位、点击楼宇直达作品、人气榜 Top20；单文件离线、31 draw calls 实例化渲染",
    "priority": 1.4
  },
    {
    "chip": "AI互动",
    "name": "涌现 · 活体算法博物馆",
    "url": "/web/emergence/#p=hall3&preset=hawk",
    "desc": "四间展厅全部活着：**萤火虫同步厅**（Kuramoto 模型，看一百只虫从各自闪烁踩进同一节拍）、**蚁群寻路厅**（撒一撮糖，看小路自己长出来）、**飞鸟厅**（Boids 群集，你的鼠标是鹰）、**篝火厅**（粒子火焰，移鼠标吹风点柴加火）。**分享链接自带一场演出**——朋友打开即看剧目上演。唯一馆规：请触摸展品",
    "priority": 1.6
  },
    {
    "chip": "AI互动",
    "name": "梦笔 PoemVerse · 一念成境",
    "url": "/web/poemverse/",
    "desc": "输入一句诗，走进一座能走的 3D 世界：十四种中国诗词意象（大漠孤烟/竹林晨雾/星夜银河/荷塘月色/云海日出/万家灯火…）程序化生成，最长词优先的智能意象匹配、多意象叠加；Catmull-Rom 诗意巡航 + 自由漫步，时间滑杆从拂晓拨到深夜，丁达尔光束与月光实时响应，WebAudio 合成风声雨声鸟鸣；单文件离线、零外链、像素级低配降级",
    "priority": 1.7
  },
    {
    "chip": "3D可视化",
    "name": "轨道与桥梁 · 三维立体视图",
    "url": "/web/metro3d/",
    "desc": "中国 54 城地铁全网（377 线 / 8180 站）：🌌 全国星图总览——真实经纬度投影的微缩线网同屏可读（城市名清晰标注）+ 55 年生长史时间轴（1971 北京首线 → 2026 全国成网）；京张高铁八达岭长城站埋深 102 米（世界最深高铁站）；🏆 深度之最排行榜（键盘可达）；超级桥梁 11 座三维造型；水系越江段高亮；视角分享深链、一键录制 WebM、GLB 导出、剖面对比、屏保轮播；全键盘可操作、尊重「减少动态」，浏览器本地计算",
    "priority": 2
  },
    {
    "chip": "数据可视化",
    "name": "上海轨道交通 · 隧道纵断面工程图",
    "url": "/web/metro-3d/",
    "desc": "全网 19 线 510 站的里程—埋深纵断面：左 3D 沿线、右 2D 剖面共用纵向夸张系数（1~300×），剖切游标双向对齐；越江段按黄浦江真实河道判定并下沉（9 号线 18.98 km 处两岸 16.7 m → 谷底 25.1 m），换乘站红、普通站白",
    "priority": 1
  },
    {
    "chip": "服务器DIY",
    "name": "多节点系统对比与 DIY 可行性报告",
    "url": "/web/server-diy/nodes-comparison-report.html",
    "desc": "11 台节点全维度实测：云端沙箱 / 物理机 / 手机集群，含综合评分与改造路线",
    "priority": 0
  },
    {
    "chip": "手机改造",
    "name": "四台设备一个目标：每瓦特都干最合适的活",
    "url": "/web/09-全栈资源盘点与手机改造.html",
    "desc": "云容器 + ARM 魔盒 + 两台闲置手机：四维评分定分工，六步并行落地",
    "priority": 1
  },
    {
    "chip": "手机改造",
    "name": "四台手机一个目标：CoreMark 基准 + 二次利用方案",
    "url": "/web/server-diy/phone-cluster-report.html",
    "desc": "Redmi K60 / 小米 MIX 2S / 红米 Note 4X / 红米 Note 7 四台手机全维度实测：单核多核基准 + P1-P5 落地方案",
    "priority": 2
  },
    {
    "chip": "盒子改造",
    "name": "烽火 HG680-LC 魔盒极客改造手册",
    "url": "/web/10-魔盒极客改造手册.html",
    "desc": "S905L3B 运营商盒子到 3-5 瓦低功耗常驻服务器，刷 Armbian 完全手册",
    "priority": 3
  },
    {
    "chip": "升级台账",
    "name": "PC 全软件升级报告 · 持续更新的升级台账",
    "url": "/web/server-diy/pc-upgrade-ledger.html",
    "desc": "Windows 工作站 + 9 节点机队升级台账：2026-11-28~29 PC+hm-pc 25 项 + 机队 8 台（omarchy 117 包 / HA 2026.11.3 / Hermes 0.23.5 / claude 2.1.332 / KB5131096+Chrome 158），含可复用踩坑沉淀",
    "priority": 3
  },
    {
    "chip": "手机改造",
    "name": "MIX2S 保留安卓双系统部署 Win11 ARM",
    "url": "/web/mp-20260917-mix2s-win11-arm.html",
    "desc": "老旗舰手机双系统改造完整指南：安卓 + Win11 ARM 共存",
    "priority": 4
  },
    {
    "chip": "部署运维",
    "name": "9 个模型 1 条链：Hermes 永不下线的热切换实战",
    "url": "/web/11-Hermes9router热切换部署.html",
    "desc": "Hermes Agent + 9router 网关 + 飞书机器人 + 容器保活",
    "priority": 5
  },
    {
    "chip": "部署运维",
    "name": "从能运行到可复用：云端 AI 工作台部署运维复盘",
    "url": "/web/12-AI工作台部署运维复盘.html",
    "desc": "Hermes + Claude Code + 飞书 + Tailscale + s6 全链路",
    "priority": 6
  },
    {
    "chip": "排障手册",
    "name": "3 分钟修复 Claude Code 与 Hermes 启动故障",
    "url": "/web/13-ClaudeHermes排障手册.html",
    "desc": "命令丢失 / SSL 自签证书 / 飞书配对 / HOME 错位 / 网关级故障",
    "priority": 7
  },
    {
    "chip": "服务器部署",
    "name": "WorkBuddy-DevTop CentOS 7.9 宿主部署版",
    "url": "/web/devtop-centos79.html",
    "desc": "DevTop 在 CentOS 7.9 宿主机上的部署实战",
    "priority": 8
  },
    {
    "chip": "体检报告",
    "name": "云端容器体检报告：能干什么、不能干什么",
    "url": "/web/08-云端容器体检报告.html",
    "desc": "AMD EPYC 32 vCPU / 123 GiB · 108 包已升级 · 无 GPU",
    "priority": 9
  },
    {
    "chip": "硬件评测",
    "name": "设备观察台 · 软硬件体检与估值",
    "url": "/web/mp-20260917-pc-healthcheck.html",
    "desc": "PC 硬件体检、行情估值与装机建议",
    "priority": 10
  },
    {
    "chip": "硬件评测",
    "name": "四机 CoreMark 基准 · 盒子 vs Turbo vs EPYC vs hw-pc",
    "url": "/web/server-diy/coremark-bench-report.html",
    "desc": "HG680 盒子 / omarchy turbo / EPYC 9K65 / hw-pc i5-1340P 四机实测：hw-pc 16T burst 288k 反超 EPYC 容器 198k、per-MHz 归一化、PL1/PL2 功耗墙剖析",
    "priority": 11
  },
    {
    "chip": "硬件评测",
    "name": "四机 CoreMark 基准 · 盒子 / Turbo / EPYC / hw-pc",
    "url": "/web/mp-20261012-coremark-bench.html",
    "desc": "Apple 风格深色版：盒子 / omarchy turbo / EPYC / hw-pc 四机 CoreMark 对照，Apple 深黑美学，本地笔电 burst 吊打共享云",
    "priority": 12
  },
    {
    "chip": "运维监控",
    "name": "Token 消耗看板",
    "url": "/web/token-dashboard.html",
    "desc": "WorkBuddy Token 消耗看板：KPI / 日历热力 / 模型分布 / 工作空间三级下钻",
    "priority": 13
  },
    {
    "chip": "装机改造",
    "name": "小米Pro 15.6 (TM1701) 黑苹果 · 端到端操作指导书",
    "url": "/web/mp-20261013-xiaomi-pro-hackintosh-guide.html",
    "desc": "Sonoma 14 主线 + Tahoe 26 附录：BIOS 12 项 / EFI / Kext 11 项 / 故障排查 22 条，基于 23 份产物整合，全部命令标注来源",
    "priority": 14
  },
    {
    "chip": "服务器部署",
    "name": "异构舰队资源清单与分布式调度方案",
    "url": "/web/server-diy/fleet-hpc-report.html",
    "desc": "异构设备舰队资源盘点与分布式调度方案（HPC 视角）",
    "priority": 15
  },
    {
    "chip": "闲鱼捡漏",
    "name": "闲鱼每日捡漏精选 · 各品类高性价比在售",
    "url": "/web/server-diy/jianlou-daily.html",
    "desc": "每日自动采集 9 大品类闲鱼在售, 按成色+包邮+低价+配置综合评分, 找出值得捡漏的高性价比单品",
    "priority": 16
  },
    {
    "chip": "人生指南",
    "name": "高性价比人生指南：把人生当投资组合来配置",
    "url": "/web/mp-20261021-ai-life-roi-guide.html",
    "desc": "核心公式预设，健康 / 财务 / 技能 / 时间关系四大板块的指标、ROI 矩阵、清单与趋势记录，一页可点可记",
    "priority": 17
  },
    {
    "chip": "AI 观察",
    "name": "为什么 AI 时代还没出现微信：瓶颈、趋势与五个高概率方向",
    "url": "/web/mp-20261022-ai-super-app-missing.html",
    "desc": "现状分析（瓶颈四归因）/ 未来三到五年五个高热度方向 / 个人开发者切入建议 / 五个大众高频生活金点子",
    "priority": 18
  },
    {
    "chip": "AI 观察",
    "name": "算力过剩的年代，为什么还没有出现下一个微信？（v4 终稿）",
    "url": "/web/mp-20261022-ai-super-app-missing-v4.html",
    "desc": "25 分钟精校终稿：算力过剩与现象级应用缺位、趋势预测、开发者破局、八个可落地创意 + 读者投票",
    "priority": 20
  },
    {
    "chip": "AI 应用",
    "name": "我做了一个 AI 家庭事务管家：拍照自动归档发票、药盒、体检单",
    "url": "/web/mp-20261022-family-keeper-app.html",
    "desc": "一个微信小程序方案 + 可交互原型：共享「拍照→抽取→归档→提醒」骨架，凭证/药箱/健康档案三模块串行交付，附成本模型、合规红线与原型真实/模拟边界说明",
    "priority": 21
  },
    {
    "chip": "AI 应用",
    "name": "WEAVE · 织：把 19 个 AI 应用的数据，织成一首诗",
    "url": "/web/mp-20261031-weave-weave-storyteller.html",
    "desc": "专栏文章：当你同时用 19 个 AI 应用，数据却散落各处——WEAVE 把它们编织成一首诗、一部小说、一则寓言。零 LLM、零外链、本地优先的叙事引擎：读校准/价值观/时间/关系/决策/记忆等账本，用 50+ 变量函数的模板引擎生成周报/年鉴/诗歌/格言/故事，8 路由随数据生成不同文体。128 测试全绿。",
    "priority": 21.1
  },
    {
    "chip": "部署运维",
    "name": "Agent2API 安装配置与外网访问全流程：从零把 Claude Code 接到自建模型网关",
    "url": "/web/mp-20261024-agent2api-tutorial.html",
    "desc": "Docker 部署 Agent2API + Cloudflare Tunnel 固定域名 + cron 双层保活 + Claude Code CLI 接入 + 模型故障自动切换，附 2026-10-24 实测延迟矩阵与踩坑清单",
    "priority": 22
  },
    {
    "chip": "部署运维",
    "name": "双网关故障自动切换实战：把 LLM 入口做成「断不了」的基础设施",
    "url": "/web/mp-20261024-dual-gateway-failover.html",
    "desc": "Docker 主网关 + 远程备用网关，nginx 每请求无感重试、Docker/cron/s6 三层保活、19 项验收全通过；附完整配置与 s6 开机卡死排障",
    "priority": 23
  },
    {
    "chip": "AI 应用",
    "name": "校准台：把三个预测工具收进一处，用一条校准曲线看自己",
    "url": "/web/calibration/",
    "desc": "回响 ECHO（对自己）/ 市 AGORA（对外部）/ 枢 NEXUS（对集体）三合一：同一套 Brier 校准语言，tab 切换、共享导航、独立打开；全部本地优先、零账号、零外链",
    "priority": 23
  },
    {
    "chip": "AI 应用",
    "name": "价值引力场：你在乎什么、时间给了谁，一次看清",
    "url": "/web/gravity/",
    "desc": "铅垂 PLUMB（声明价值 vs 实际投入）+ 弦 CHORD（关系中心性/结构洞/衰减）二合一：价值观对齐与关系引力场同屏对照；本地优先、零外链",
    "priority": 23.1
  },
    {
    "chip": "AI 应用",
    "name": "人生预算：把时间当资产，把岔路当组合",
    "url": "/web/budget/",
    "desc": "时间流 TEMPO（剩余天数/时间账户/复利）+ 裂 RIFT（蒙特卡洛扇形/敏感度/后悔值）二合一：预算与推演联动；本地优先、零外链",
    "priority": 23.2
  },
    {
    "chip": "AI 应用",
    "name": "吸引子 ATTRACTOR：把人生当成动力系统，找出困住你的那个循环",
    "url": "/web/mp-20261031-attractor-phase-space.html",
    "desc": "专栏文章：所有打分工具都答「今天你几分」，它答「你的生活长什么样」。每天 30 秒记 8 维状态，系统在相空间画出你的生命轨迹——被哪些吸引子捕获（稳定生活平衡点）、被哪些极限环困住（熬夜→低能量→熬夜，直接给周期天数）、收敛还是混沌（李雅普诺夫指数 λ）、哪一天是人生转折的相变点。四件动力学工具 + 递归量化分析，全部浏览器本地计算，零外链",
    "priority": 24.6
  },
    {
    "chip": "部署运维",
    "name": "Claude Code 记忆与 Skills 迁移指南：跨 Windows/Linux 零手工配置",
    "url": "/web/mp-20261028-hermes-migration-guide.html",
    "desc": "源节点打包 → 加密传输 → 目标恢复 + 验证四步：记忆库/skills/.env/DB 全清单，跨平台路径与权限差异处理，restore-linux/restore-windows 双脚本，实测产物 24MB 可直接恢复；附密钥轮换安全铁律",
    "priority": 25
  },
    {
    "chip": "AI 应用",
    "name": "AGORA 论：把你的信念摆上议事厅，让它们自己交锋",
    "url": "/web/agora/",
    "desc": "单文件个人论证引擎：写下论断与攻击关系，用 Dung 抽象论辩语义裁决成立/被驳/悬置 + 偏好归属（理想堡垒/活口/弃权），平面图直接画攻击/支援边、节点攻守强度，文本搜索；反事实救援清单与 but-for 承重分析；本地优先、零外链，3 套示例框架开箱即活。12px 字号规范 + 9 路由。",
    "priority": 28
  },
    {
    "chip": "作品评审",
    "name": "WorkBuddy「1024 造物挑战」投稿价值与创意分析",
    "url": "/web/mp-20261029-wb-contest-analysis.html",
    "desc": "全量扫拍 9983 条投稿记录 → 9584 独立作品：评审口径、14 大主题扎堆格局、33 个最有价值/最有创意作品三档推荐（一脉·家谱、积分王国、社保断缴代价计算器、这会值多少）、评审洞察与一句话结论",
    "priority": 31
  },
    {
    "chip": "AI 观察",
    "name": "2026 双11 全品类决策指南：从领国补到开价保，六步把钱花明白",
    "url": "/web/mp-20261014-d11-complete-guide.html",
    "desc": "融合 14 篇双11 碎片攻略的完整版：四大平台时间轴、国补封顶规则、七层叠加顺序与三个实付算例、分品类选购参数、四平台交叉校验、学生党三重叠加、六步下单与凑单算账、收货验机",
    "priority": 32
  },
    {
    "chip": "AI 应用",
    "name": "拾光 RELIVE：让过去的你定期拜访现在的你，做一台记忆回望时间机器",
    "url": "/web/relive.html",
    "desc": "单文件私人记忆回望机 v0.9（商用级加固）：回望强度算法每天固定一批「今天该想起」的记忆自动送达，也可关掉自动回望、去记忆册亲手挑一条；回望时说出「此刻感受」，与记忆原情绪共鸣成「情感回声」（平均共鸣度、被反复想起、共鸣趋势折线）；全年「记忆热力图」点任一天直达当天记忆；「年度回望报告」汇总热力图/情绪月曲线/最亮一天/年度关键词/年度共鸣；每周「回望周报」+ 一句话洞察；「拾光漫步」随机重遇；一键导出 1080px「回望卡」PNG（Canvas 本机绘制、随主题配色、中文避头点）；深色/浅色/自动三档并跟随昼夜；示例记忆与真实记忆分离可一键清空、删除 6 秒内可撤销、弹窗 Esc 关闭且有焦点陷阱与焦点归还、备份健康提醒、全局错误兜底；时间胶囊/年轮/时光信/历史上的今天/情绪轨迹/快被遗忘打捞；本地优先、零外链、数据不出本机。168 测试全绿。 · 数据已接入棱镜 PRISM",
    "priority": 32
  },
    {
    "chip": "AI 应用",
    "name": "涌现之界 · 生灵纪元：每个生灵都有 AI 心智的活生态",
    "url": "/web/emergentia.html",
    "desc": "在网页画元素，AI 赋予生灵粒子性格、记忆与情绪，自主觅食、交友、建巢、繁衍，涌现出稳定生态；支持与生灵实时对话、编辑编年史、跨会话文明延续。AI 不可用时自动降级为规则行为，离线可玩。",
    "priority": 34
  },
    {
    "chip": "AI 应用",
    "name": "灵感肥鱼 · Muse：喂它意象，看它演化出独一无二的形态",
    "url": "/web/wanxiang/muse.html",
    "desc": "单文件创作伴侣：喂给它文字、旋律与色彩，墨·律·色三种粒子在引力场中相遇，结成诗、乐、画乃至「境」；与它对话，每次喂养都改变它的形态与心智，记忆库累积你的意象。AI 网关驱动，断网时自动降级为本地诗意回应，离线可玩。",
    "priority": 34.1
  },
    {
    "chip": "AI 应用",
    "name": "共演肥鱼 · Echo：它感知你的情绪，与你同频共鸣",
    "url": "/web/wanxiang/echo.html",
    "desc": "单文件情绪共鸣器：告诉它你的心情，它先共情再回应，开心时眉眼舒展、低落时陪你静坐；情绪被一一记入情绪库，你的状态就是它的状态。AI 网关驱动，断网时自动降级为本地共情回应，离线可玩。",
    "priority": 34.2
  },
    {
    "chip": "AI 应用",
    "name": "大肥鱼 · 记忆博物馆：你的每份作品都成为它身体的一部分",
    "url": "/web/wanxiang/memory.html",
    "desc": "单文件数字生命传承：提交文章、代码、画作或音乐，肥鱼把它们逐一收藏为记忆形态，积累成独一无二的数字生命史；支持转世，记忆在新生中延续不断更。AI 网关驱动，断网时自动降级为本地收藏，离线可玩。",
    "priority": 34.3
  },
    {
    "chip": "AI 应用",
    "name": "字灵 Ziling v2.0：TypedArray 引擎让千字同屏 flows like water",
    "url": "/web/ziling_v2.html",
    "desc": "汉字三级涌现沙盒 v2.0：核心引擎从对象数组重构为 TypedArray Structure-of-Arrays，消除 GC 压力、提高缓存命中率，配合空间网格 O(n) 碰撞检测与字符对语义快速查找表；投字结词成典，五行语义力场全程可见，AI 决策/编年史/对话带规则降级，离线可玩。",
    "priority": 34.4
  },
    {
    "chip": "AI 应用",
    "name": "万相 · 大肥鱼：三层画布涌现生态（Muse/Echo/Memory 合一）",
    "url": "/web/wanxiang/wanxiang.html",
    "desc": "万相系列 Phase 2 主入口：背景视差层、主画布拟人鱼渲染、水面涟漪层三层 Canvas 协同，模式切换时色调与过渡动画联动；FishRenderer 程序化动画（呼吸、尾鳍、眼神跟随），粒子池对象复用，低帧自动降质。AI 网关驱动，断网自动降级，离线可玩。",
    "priority": 34.5
  },
    {
    "chip": "AI 应用",
    "name": "心流花园：画一笔情绪，AI 把它养成一片森林",
    "url": "/web/xinliu.html",
    "desc": "情绪养成生态沙盒：选一种情绪色、调好强度，点击画布投下一颗心种，看它萌芽、生长、盛放、凋零；同色心种聚拢成花丛，异色互相中和，凋零时结出 AI 感悟卡。花园的心境指数（和谐/生机/深度）是你内心的镜子，快照可分享、同情绪可复现。AI 网关驱动，断网自动降级为本地诗意文案，离线可玩。",
    "priority": 34.6
  },
    {
    "chip": "AI 应用",
    "name": "回响 Echo：写下一句愿念，看它长成整个文明",
    "url": "/web/echo.html",
    "desc": "文明演化沙盒：输入一句愿念，AI 为世界注入开篇叙事；木/水/金/火四资源在确定性规则下自行平衡生长，900 代推进一个纪元（原始苍茫→星环共鸣→灵境超维共七纪），每次纪元更替由 AI 史官写下一段回响，可下载 SVG 遗物卡片；四种神意干预消耗神力改变世界走向。核心引擎纯逻辑可复现（mulberry32 确定性种子），AI 断网时自动降级为规则叙事，离线可玩。",
    "priority": 34.7
  },
    {
    "chip": "AI 应用",
    "name": "九宫玄筑：赛博风水罗盘，AI 批吉凶",
    "url": "/web/fengshui.html",
    "desc": "赛博风水沙盘：拖拽住宅/水体/乔木/山石/道路到九宫格，五行生克形成气场，飞星宫位打出吉凶；AI 网关点评，语音播报，离线可玩。",
    "priority": 34.7
  },
    {
    "chip": "AI 应用",
    "name": "气韵山水：落笔成画，AI 题画点评",
    "url": "/web/ink.html",
    "desc": "AI 水墨意境：画布拖动落笔，墨迹晕染干燥；AI 点评气韵、题诗一首、语音吟诵；断网自动降级，离线可玩。",
    "priority": 34.8
  },
    {
    "chip": "AI 应用",
    "name": "家药：拍一下药盒，把长辈的用药与复查管起来",
    "url": "/web/med-reminder.html",
    "desc": "单文件长辈用药与就医提醒助手：子女端建家庭组发 6 位绑定码，父母端拍药盒 OCR 生成「待确认」草案，子女勾选免责核对后才生效；到点提醒→30 分钟未回执二次提醒→升级通知子女，5 分钟内可撤回误点；复查前 3 天自动汇总近 30 天依从率、药品清单与症状记录，可打印给医生。父母端大字适老化 + 常驻紧急求助。本地优先、零外链、数据不出本机。",
    "priority": 36
  },
    {
    "chip": "AI 应用",
    "name": "合同审查助手：14 项字段抽取 + 逐条风险大白话",
    "url": "/web/contract-review.html",
    "desc": "单文件合同审阅工具：粘贴或载入示例，抽出押金/违约金/通知期/维修/管辖等 14 项字段，逐条给出原文摘录 + 风险级别 + 大白话解释 + 可直接抄的修改话术，整份评 A/B/C 并给 3 条最重要建议；8 参数一键起草租赁初稿，报告可导出 HTML 或打印 PDF。全程本地处理、自动掩码身份证手机号，只谈风险不谈「合法/违法」。",
    "priority": 37
  },
    {
    "chip": "AI 应用",
    "name": "ListingAI：一次输入，三版商品标题加五点描述",
    "url": "/web/listingai.html",
    "desc": "单文件电商标题优化工作台：粘贴当前标题即可得到保守/均衡/激进三版，逐词标注保留、新增、被替换，按 Amazon/Shopify/淘宝字符上限实时校验，再生成五点描述；历史记录可回看、重生成、一键导出。只读店铺数据、不写回平台，全程标注 AI 生成建议人工复核。本地优先、零外链。",
    "priority": 38
  },
    {
    "chip": "AI 应用",
    "name": "关系助手：把「怎么开口」变成三个可改的版本",
    "url": "/web/relation-helper.html",
    "desc": "单文件关系辅助工具：录入关系档案与纪念日，三级提醒（节日/纪念日/日常联系）到点提示；祝福、道歉、送礼、复盘四类场景按语气与预算生成 3 版话术，反馈回写档案驱动下次更贴合。全程声明我是 AI、每日 20 次防沉迷配额、常驻真人倾诉与 12356 心理援助转介，一键清空全部数据。本地优先、零外链。",
    "priority": 39
  },
    {
    "chip": "作品评审",
    "name": "437 个 AI 造物里挑出 18 个：CSDN「码上创」投稿看板",
    "url": "/web/mp-20261030-csdn-vibe-board.html",
    "desc": "全量扫拍 CSDN「码上创」437 个已过审投稿、13 场景分类：按人气×四维评分×创意三维交叉筛出 18 个，分「人气标杆 / 创意黑马 / 分类代表作」三档，每个带实测 HTTP 200 的可点链接；附从 437 个里看出的四条造物心法与一条反向提醒（浏览高≠投票高）",
    "priority": 41
  },
    {
    "chip": "AI 应用",
    "name": "委任状 MANDATE：把「你授权 AI 做了什么」写成一份可审计的宪章",
    "url": "/web/mandate.html",
    "desc": "单文件 AI 代理授权审计仪：62 引擎 + 37 DOM 全量审计，每个代理填自治等级 L0–L5、可调工具、金额/次数上限、撤销方案 → 算出爆炸半径（资金 34% + 数据 26% + 不可逆 24% + 注意 16%）与五档色带、30 天蒙特卡洛模拟期望/P95 损失、逐档自治度权衡曲线；对撞/叠加/链式跨代理冲突标红；每件还没授的东西都标价——再加个工具、再升一档自治，半径涨多少、会不会新增跨代理冲突，授权前先看价签；新建授权时实时预演「授不授」——危险信号叠加自动判「别授」、给出新代理带来的组合月敞口/新增冲突/宪章完备度增量；按复审周期盯住授权漂移（上次复审后宪章被改、爆炸半径悄悄涨了都标红），组成「复审→收紧→收权」持续治理闭环；产出人话宪章（7 条符合性自检）+ 机器策略 JSON + 修订台账。本地优先、零外链、数据不出本机 · 数据已接入棱镜 PRISM",
    "priority": 43
  },
    {
    "chip": "AI 应用",
    "name": "委任状 MANDATE：把「你授权 AI 做了什么」写成一份可审计的宪章",
    "url": "/web/mp-20261031-mandate-charter.html",
    "desc": "专栏文章：现有 AI 工具都在审查你，却没人举起这面镜子——你授予了 AI 哪些权限？每个代理填自治等级 L0–L5、可调工具、金额/次数上限、撤销方案，算爆炸半径（资金/数据/不可逆/注意四因子）、30 天蒙特卡洛损失、跨代理冲突，逐档看自治代价，授权前给每件没授的东西标价，按复审周期盯住漂移，最后生成人话宪章 + 机器策略 JSON + 修订台账。本地优先、零外链",
    "priority": 43.1
  },
    {
    "chip": "AI 应用",
    "name": "CHRONO 节律：把人生当成生物钟，找出你的黄金时段",
    "url": "/web/chrono/",
    "desc": "每天 20 秒记录入睡/起床 + 四段精力评分（早/午/下午/晚），系统在 24h 圆环上画出你的昼夜精力曲线，推断你的作息型（百灵鸟/熊型/猫头鹰/海豚）、标出黄金时段（连续 ≥90 分钟的深度工作窗口），并读出睡眠债、社交时差（周末与工作日错位）、节律稳定性、睡眠相位漂移与相位错配。零依赖单文件，数据只存本机浏览器 · 数据已接入棱镜 PRISM",
    "priority": 24.6
  },
    {
    "chip": "AI 应用",
    "name": "CHRONO 节律：把人生当成生物钟，找出你一天里最好的 90 分钟",
    "url": "/web/mp-20261101-chrono-circadian.html",
    "desc": "专栏文章：所有时间管理工具都在教你挤时间，却假设你一天的精力是平的。它不是。CHRONO 换了个问法：每天 20 秒记入睡/起床 + 四段精力分，它在 24h 圆环上画出你的昼夜精力曲线、推断作息型（百灵鸟/熊型/猫头鹰/海豚）、标出黄金时段（连续 ≥90 分钟高精力窗口），并把睡眠债、社交时差、相位漂移一起读到台面。先知道何时有货，再谈把什么货放哪",
    "priority": 24.7
  },
    {
    "chip": "作品评审",
    "name": "码上创 · 投稿项目精华看板",
    "url": "/web/vb-top-projects.html",
    "desc": "CSDN「码上创」437 份投稿的交互式精华看板：KPI 行（评分口径=仅已评分项 4.67/123·437）、精选 Top12 策展区、搜索/类别/工具/月份/时间轴多维筛选、散点→雷达联动、评分直方图、手绘 canvas 矩阵热力图、可排序表格与 CSV 导出；冷启动 FCP 252ms、CLS 0.000",
    "priority": 45
  },
    {
    "chip": "AI 应用",
    "name": "专栏文章：你的人生其实是一张风险敞口表，只是没人教你读",
    "url": "/web/mp-20261101-stakes-risk-exposure.html",
    "desc": "一次住院、一次裁员、一次关系破裂——它们从来不单独发生。用企业级风险管理的六个工具（P×I 地图、集中度 HHI、相关性、故障树、蒙特卡洛 VaR、缓解 ROI）重读你自己的生活，并附一台可上手的本地审计仪。",
    "priority": 24.9
  },
    {
    "chip": "AI 应用",
    "name": "音律字灵 · Yinlu：汉字五行 × 五声音阶，让文字唱歌",
    "url": "/web/yilu.html",
    "desc": "单文件生成式音乐生态沙盒：每个汉字按五行（金木水火土）映射为五声音阶（宫商角徵羽），碰撞结词生成和弦，四字成语触发完整乐章；AI 与编年史实时书写音发生长、碰撞、融合的生命故事。AI 不可用时自动降级为规则行为，离线可玩。",
    "priority": 46.5
  },
    {
    "chip": "AI 应用",
    "name": "声命 · Sonic Life：五行粒子 × 五声音阶，让音符活起来",
    "url": "/web/sonic.html",
    "desc": "单文件生成式音乐生态沙盒：每个音符是一个五行粒子，按音程关系（八度/五度/三度）相互吸引或排斥，结成和弦、触发乐章；五行决定鼳色与性格，AI 实时书写编年史。AI 不可用时自动降级为规则行为，离线可玩。",
    "priority": 47
  },
    {
    "chip": "AI 应用",
    "name": "COMMIT 提交：把人生当成版本控制，你今天提交了什么",
    "url": "/web/commit/",
    "desc": "把人生当 git 仓库：每天每个领域「有产出的行动」= 一次 commit。四仓卡片（健康/事业/学习/关系）点 + 记录推进量级 1-3，满 3 循环回 0（即撤销），每仓显示自己的连击与断档天数；漏记也能补——点热力图格子或「按日编辑」，改任意一天的四个仓与备注。绿色贡献热力图 26 周 × 7 天 = 坚持与执行力，连续提交 streak = 连续提交天数，断档 = 仓库荒废（7/14/21 天预警）；四仓平衡雷达 + 偏离度、活跃度、近 8 周趋势、提交强度、周报（本周 vs 上周）、提交节奏、14 枚成就徽章，判读还给出下一步建议。零依赖单文件，数据只存本机浏览器 · 数据已接入棱镜 PRISM",
    "priority": 24.65
  },
    {
    "chip": "AI 应用",
    "name": "专栏文章：把人生当 git 仓库——你提交的每一笔，都算一次 commit",
    "url": "/web/mp-20261101-commit-version-control.html",
    "desc": "所有时间、决策、校准工具都假设你「做了」，但没一个回答你做到没有、坚持了几天。COMMIT 换了个隐喻：把人生当 git 仓库——每天每个领域有产出的行动就是一次 commit，绿色贡献热力图是坚持与执行力，streak 是连续提交天数，断档是仓库荒废。每天 10 秒记四仓（健康/事业/学习/关系）推进量级 1-3，配备注，漏记的日子也能点格子补回来；它给你每仓独立连击、最长连击、断档预警、四仓平衡、近 8 周趋势、提交强度、周报、提交节奏与 14 枚成就徽章。先知道今天推进了什么，再谈推进得对不对",
    "priority": 24.7
  },
    {
    "chip": "AI 应用",
    "name": "ENTROPY 熵：把人生当热力学系统审计，找出你的能量漏损",
    "url": "/web/entropy/",
    "desc": "人生不是「时间管理」而是「能量管理」。把每天 8 舱投入（工作/学习/健康/关系/家庭/财务/成长/休息）画成相空间，算出你的碎片度、秩序度、热寂预警、能量漏损、麦克斯韦妖指数与耗散结构——零依赖单文件，数据只存本机浏览器",
    "icon": "/web/entropy/ · 数据已接入棱镜 PRISM",
    "priority": 24.8
  },
    {
    "chip": "AI 应用",
    "name": "专栏文章：你的人生其实是一张熵增表，只是没人教你逆熵",
    "url": "/web/mp-20261101-entropy-life-entropy.html",
    "desc": "从热力学第二定律重读你的生活：为什么越忙越乱？为什么周末反而更累？用分配熵、结构熵、热寂预警、麦克斯韦妖指数四把尺子，量出你人生的能量漏损与逆熵路径，并附一台可上手的本地审计仪。",
    "priority": 24.85
  },
    {
    "chip": "AI 应用",
    "name": "OMEN 兆：把玄学当可测假设，看见「我信的那套到底灵不灵」",
    "url": "/web/omen/",
    "desc": "水逆、黄历宜忌、本命年、星座周运、锦鲤、抽签上上签——你信过的那套，真的灵吗，还是只记得灵验的？OMEN 把每一次「信了什么 + 当时信多少」记下来，等结果出来对账：**迷信指数**（命中率偏离 50% 越远越可疑）、**二项检验**（p<0.05 才算灵得不像巧合，小样本不算数）、**校准偏差**（你信到 80% 实际只灵 50%？那是信过头了，不是灵）、**记忆偏差对照**（近期 vs 长期命中率——只记灵验的、忘掉落空的，账本会骗你）。**反记忆偏差设计**是核心：命中与落空一起记，落空无法被遗忘。六门类（星象/黄历/生肖/抽签/民俗/自创）内置文化素材库一键填入，命中/落空/待兑现三态循环，深/浅双主题，全视图 0 a11y 违规。零依赖单文件，数据只存本机浏览器 · 数据已接入棱镜 PRISM",
    "priority": 26.5
  },
    {
    "chip": "AI 应用",
    "name": "ATTENTION 注意力：你每天吃进去什么信息，营养几何、是否暴食",
    "url": "/web/attention/",
    "desc": "把信息当食物：六类信息营养（知识/技能·蛋白质、娱乐·糖、焦虑·反式脂肪、社交·纤维、深度·优质脂肪、消耗·空卡）按摄入分钟×强度折算成热量，算出营养分 0-100（暴食/毒素/营养不良/糖/消化不良五类扣分）与宏量平衡表（实际 vs 理想 ±8% 判失衡）。信息金字塔按消耗排序、六维雷达看结构、周趋势看代谢、预算条看是否超支。零依赖单文件，数据只存本机浏览器 · 数据已接入棱镜 PRISM",
    "priority": 25.0
  },
    {
    "chip": "AI 应用",
    "name": "GAME 局：答应自己的事，到底守不守得住",
    "url": "/web/game/",
    "desc": "把「现在-我」与「未来-我」当成两个玩家，自我承诺就是一场两人博弈。用纳什均衡判定承诺是否可信：**三档局面**（和谐局=承诺天然守得住 / 信任陷阱=合作与背叛都是均衡，一次滑坡就掉下去 / 背叛陷阱=偷懒是唯一占优策略，靠意志没用）、**承诺可信度 0-100**（近 8 周实际投入 vs 目标的周均值，含缺口惩罚）、**自我背叛轨迹**（承诺 vs 实际逐周对比，缺口>30% 即判背叛，标出滑坡那几周）、**最优承诺装置**（无装置/自动储蓄/锁定账户/对赌协议四选一，按期望终局收益排序，装置就是让背叛变贵的外部约束）、**诱惑缺口**（背叛短期得多少 vs 终局损失多少，缺口为负=背叛划算的高风险账户）。参数模拟器：拖动成本/收益/诱惑/惩罚/残值五滑块，实时看局面翻转、矩阵重算、装置重排。与 TEMPO（tempo-v1）、RIFT（rift.v1）只读融合——你的承诺记录挂在真实时间账户上。深/浅双主题，零依赖单文件，数据只存本机浏览器。",
    "priority": 27.0
  },
    {
    "chip": "AI 应用",
    "name": "TIDE 潮汐：时间花在哪、钱会到哪，画在同一条潮位线上",
    "url": "/web/tide/",
    "desc": "TEMPO 知道你「这周时间怎么分」，RIFT 知道你「30 年后钱到哪」——单独看各自都成立，叠在一起才看得见第三种东西：**时间-终局汇率**（每周多投 1 小时到某个账户，按 RIFT 杠杆推演终局财富动多少钱，比如「成长」≈¥88.3 万/周·h、「健康」只在未到最佳档时才有增益）、**时间欠账折现**（目标 22h 只投 6.5h，按汇率把缺口折算成终局损失，无映射账户诚实标注「不可折现」）、**优先级对齐**（把你实际投入的档位回写 RIFT 杠杆，看终局 vs 当前差多少——「你在 RIFT 里设想的路线，时间上有没有真正投够」）。v1.0 新增：**情景试算器**（拖动滑块「再多投 N 小时到某个账户」→ 走完整链路时数→档位→改写杠杆→重新推演终局分布，直接回答「加 2 小时到成长，终局变多少、破产率变多少、幸福度变多少」，与汇率表边际值互为印证）、**潮位分三块**（时间纪律 30% / 投入兑现 35% / 终局对齐 35%，每块附一句「为什么是这个分」）、**欠账卡迷你进度条**（目标 vs 实际一眼看穿）。深/浅双主题，零依赖单文件，数据只存本机浏览器。支持从 TEMPO（tempo-v1）与 RIFT（rift.v1）只读读取",
    "priority": 27.0
  },
    {
    "chip": "AI 应用",
    "name": "假设检验场 INQUIRY：可证伪、敢结算，把信念放到实验台上",
    "url": "/web/inquiry/",
    "desc": "把三台「验证信念」的仪器收进一处：<b>PROBE 探针</b>把「我应该能…」写成可证伪的实验，先定判据、到期解盲，专治事后找理由；<b>TRIAL 试</b>把生活疑问做成 N-of-1 个人随机试验，AB 双组随机分块，敢在证据不足时直接说「证据不足」；<b>HERESY 异端</b>给自己坚信的信条做尸检，算可证伪性评分与信念半衰期，指出哪些已经死了却仍在替你做决策。三者共用同一套判准——<b>可证伪、到期结算、允许被判负</b>。tab 切换、独立打开，零依赖单文件，数据只存本机浏览器。",
    "priority": 27.2
  },
    {
    "chip": "AI 应用",
    "name": "人生审计台 AUDIT：摩擦力、偏航角、人情账、影响力场，四台仪器同屏",
    "url": "/web/audit/",
    "desc": "把四台「审计日常损耗」的仪器收进一处：<b>FRICTION 摩擦</b>给每一次「想做却没做」算摩擦系数，起动/执行/退出三型分离，算出涩点榜与润滑剂 ROI；<b>DRIFT 漂</b>把「当初要去的方向」与「实际在走的路」的夹角算出来，偏航角度化；<b>PACTS 协定</b>把借的钱、帮的忙、发过的誓记成可追踪账本，用双向清算与洛伦兹 Gini 判断这段关系是否单向消耗；<b>HALO 光环</b>把影响力当成可测量的场，光环半径 = 净能量流，谁在滋养你、谁在掏空你一图看完。四者共用双向记账与系数矩阵。tab 切换、独立打开，零依赖单文件，数据只存本机浏览器。",
    "priority": 27.3
  },
    {
    "chip": "AI 应用",
    "name": "叙事编年 CHRONICLE：你讲给自己听的那个故事，还成立吗",
    "url": "/web/chronicle/",
    "desc": "把四台「审读自己的叙述」的引擎收进一处：<b>SAGA 传</b>把人生当一本书写，审计救赎/污染序列、连贯度四维与七种故事形状贴合度，并给一个可被打脸的下一章外推；<b>FOSSIL 化石</b>把人生错误按阶段沉积成地层，跨层做同模式指纹匹配——这个 bug 是否已在多个地层重演；<b>IDIOM 语纹</b>把你写下的每个字当成指纹，看用词与句法如何随状态漂移；<b>PROXY 替</b>审计指标本身，双值记账（替身 m 与真身 g）、腐化四型、叛变时刻与反指标处方。四者都在问同一件事：你用来解释自己的那套说法还站得住吗。tab 切换、独立打开，零依赖单文件，数据只存本机浏览器。",
    "priority": 27.4
  },
    {
    "chip": "AI 应用",
    "name": "频谱 SPECTRUM：人生节律与预测误差，同一台频谱仪里看",
    "url": "/web/spectrum/",
    "desc": "把「共振 RESONANCE」与「谱 SPECTRA」收进一处：同一套同源引擎，tab 切换、共享导航、独立打开。RESONANCE 把生活日志做<b>Lomb-Scargle 谱分解</b>（天文学探测系外行星的算法，跨界到人生），找出你自己都没发现的<b>隐藏周期</b>（精力按 3.2 天循环、睡眠中点按 7 天漂移），并测<b>跨域耦合</b>——专注是否比精力晚 1 天达峰、情绪与睡眠是否同频共振、谁领先谁多少天；SPECTRA 把你的<b>预测校准误差</b>（Brier 得分）变换到频率域，问误差本身有没有隐藏周期——是不是每到某几天就系统性高估、另几天系统性低估，再测误差×生活节律的跨域耦合：睡眠中点、精力、情绪、压力哪一段在悄悄影响判断精度。一者在时域里问「生活有什么规律」，一者在误差上问「判断什么时候会失灵」，同一台频谱仪，两种读法。零依赖单文件，数据只存本机浏览器，只读融合 CHRONO/ATTRACTOR/STATUS/STAKES/HOLDCO/FATE 六源，深/浅双主题。",
    "priority": 27.1
  },
    {
    "chip": "AI 应用",
    "name": "推演台：没走的路、会来的事、困住你的循环，一台望远镜里看",
    "url": "/web/simulation/",
    "desc": "视差 PARALLAX（封存判断/回看偏差）+ 裂 RIFT（蒙特卡洛扇形/后悔值）+ 风险敞口 STAKES（P×I/集中度/级联/VaR）+ 吸引子 ATTRACTOR（相空间/极限环/相变预警）四合一：都是把「推到未来」的推演工具，tab 切换、独立打开；全部本地优先、零账号、零外链",
    "priority": 23.3
  },
    {
    "chip": "AI 应用",
    "name": "生灵工作室 SHENGLING：两个世界，同一套种子逻辑",
    "url": "/web/shengling/",
    "desc": "把「涌现之界 EMERGENTIA」与「文始宇宙 GENESIS」收进一处：同一套本地种子，tab 切换、共享导航、独立打开。EMERGENTIA 里每个生灵都有 AI 心智，观察其在生态中的涌现行为与代际演化；GENESIS 一台跨态舞台上同时上演「字活 ZILING（汉字涌现）」「人活 DESTINY（人生文明）」「文始（典灵化生人）」三态——字的演化与人的演化同台对照，共享种子复现。两世界共享「一个初始条件 → 长出一个世界」的同一套生成哲学，只是舞台不同：生态、文字与文明。零依赖单文件，数据只存本机浏览器，深/浅双主题。",
    "priority": 23.25
  },
    {
    "chip": "AI 应用",
    "name": "总账 LEDGER：19 个应用的数据，两种读法一次看清",
    "url": "/web/ledger/",
    "desc": "把「织 WEAVE」的叙事线索与「棱镜 PRISM」的跨应用矛盾审视收进一处：同一套本地账本，tab 切换、共享导航、独立打开。WEAVE 读全部 19 个账本织出跨应用线索——由两个以上来源共同指向的一件事，每条给出证据出处、一句话洞察和一个能立刻做的动作，再把这周写成周报/年鉴/诗；PRISM 把 19 个 app 折到 8 个统一域检测跨应用矛盾，输出 0–100 一致性指数、每条矛盾的证据与修复直链、先修哪条最划算，以及要修几条才到 60/70/80 分。零外链、零依赖、数据不出本机。",
    "priority": 21
  },
    {
    "chip": "AI 应用",
    "name": "治理 GOVERNANCE：从董事会决议到决策纪律，一次看清",
    "url": "/web/governance/",
    "desc": "把「人生董事会 HOLDCO」与「治理台 GOVERN」收进一处：同一套治理账本，tab 切换、共享导航、独立打开。HOLDCO 里你是 CEO，6 位人生董事（健衡/金衡/学衡/亲衡/业衡/心衡）各管一个维度，每季度基于 KPI 证据链评分、交叉质询最高分 vs 最弱证据维度、六席表决出具正式《董事会决议》——把「反思」变成「会议记录+表决+决议」；GOVERN 在决议之上再做一层：把「目标达成 / 决策纪律 / 预测校准 / 决议兑现」四块加权算治理指数（缺项按可用权重归一，不虚报），诊断战略盲区（想要却不做）、过度自信（反复高估）、补得很苦、本钱闲置，并给出 Brier 分解、决策质量色点、待复盘队列与账龄标红。本地优先、零外链、数据不出本机。",
    "priority": 42
  },
    {
    "chip": "AI 应用",
    "name": "GOVERN 治理台：把人生当公司治理，看见「嘴上说要、身体没动」的盲区",
    "url": "/web/govern/",
    "desc": "HOLDCO 的六席董事会告诉你「现在几斤几两」，PARALLAX 的决策日志告诉你「判断准不准」——单独看各自都成立，叠在一起才看得见第三种东西：**战略盲区**（某维度目标缺口很大，但决策和决议的投入极少，即「想要却不做」）、**过度自信**（某个维度反复高估，预测系统性高于实际）、**补得很苦**（缺口大但确实在投入）、**本钱闲置**（已经达标还过度用力）。治理指数把「目标达成 / 决策纪律 / 预测校准 / 决议兑现」四块加权，缺项按可用权重归一，不虚报。v1.5 新增：**决策可编辑**（标题/预测/维度/日期，不用删了重记）、**Brier 分解**（把校准拆成「校准偏差/分辨力/不确定性」——你说得准不准，是没校准还是分不出难度）、**点击席位直达**（从董事会点任一席，跳到决策日志按该维度筛选）、**快照去重优化**（同小时内容变了也记录，首次搭建的轨迹不再丢粒度）、**决策质量色点 + 决议席色边**（过程质量与归属一眼扫出来）。v1.4 的**假设模拟器**（拖动六席看指数会到多少）、**过度保守洞察**、**总览六席走势迷你图**、**覆盖率修正**、**轨迹波动 σ**、**待复盘信心条与账龄标红**保留。v1.3 的**席位权重真正生效**、**治理主体可编辑**、**决策日志搜索与维度筛选**、**轨迹改用达成度**、**校准小样本提示**保留。v1.2 的**复盘闭环**（待复盘队列→填结果→刷新校准）、**决策质量四信号**、**治理轨迹**、**杠杆排序**、**决议三态循环与账龄**保留。支持从 HOLDCO（holdco-v1）与 PARALLAX（parallax.v1）一键迁移合并。深/浅双主题，全视图 0 a11y 违规。零依赖单文件，数据只存本机浏览器 · 数据已接入棱镜 PRISM",
    "priority": 25.5
  },
    {
    "chip": "AI 应用",
    "name": "EPIDEMIC 疫：把你的坏习惯当传染病，算它的 R0",
    "url": "/web/epidemic/",
    "desc": "把熬夜/拖延/刷手机等行为当作“病原体”，每日记录是否发作；用**分支过程**估计基本再生数 **R0**（一次发作平均引发多少次后续发作）；给出**群体免疫阈值 1−1/R0**（要压到多少接触率才能熄火）、**感染期与复发间隔分布**、**超级传播日**识别；**干预模拟器**：把复发率降低 x% 看 R0 是否跌破 1；多病原体 R0 排行。零依赖单文件，数据只存本机浏览器，深/浅双主题。",
    "priority": 28.2
  },
    {
    "chip": "AI 应用",
    "name": "HOLDCO 人生董事会：把人生当公司经营，让反思可审计",
    "url": "/web/holdco/",
    "desc": "单文件人生经营治理系统：你是 CEO，6 位人生董事（健衡/金衡/学衡/亲衡/业衡/心衡）各管一个人生维度。每季度召开董事会：董事基于 KPI 证据链（目标值/当前值/证据数字+日期+备注）评分，证据不全自动打折并标「证据不足」；交叉质询最高分 vs 最弱证据维度，揭露「自我感觉良好」与「证据不符」；六席表决出具正式《董事会决议》——总体等级、逐维度决议（维持/稳中求进/加码投入/纠偏整改）、下季最优先行动与风险预警。把「反思」变成「会议记录+表决+决议」，本地优先、零外链、数据不出本机 · 数据已接入棱镜 PRISM",
    "priority": 42
  },
    {
    "chip": "AI 应用",
    "name": "织 WEAVE：把 19 个应用的数据，织成你的故事与线索",
    "url": "/web/weave/",
    "desc": "套件里 19 个 app 各测你的一面，谁也不认识谁——WEAVE 是唯一把它们放在一起看的那一层。它读全部 19 个本地账本，先织出跨应用线索：由两个以上来源共同指向的一件事。单看任何一个 app 都只是「今天状态一般」，三个来源同时亮红灯才是「你最近在下坡」——比如能量 28、记忆情绪 42、决策质量 3.4/10 同时出现，就是一条「能量-决策-情绪共振」；又比如你在「论」里把换工作辩明白了，PARALLAX 里却一个相关决定都没做，那是「论证-决策断层」。七条线索覆盖共振、错位、断层、权责与健康：每条都给出证据（哪个 app 的哪个字段读到什么）、一句话洞察，和一个能立刻做的动作。再把这周的数据写成周报、年鉴、诗与寓言，高光优先引用线索——叙事因此落到「所以你该做什么」，而不是复述数字。新访客没有数据也能看懂：内置只读的示例账本演示全部线索，绝不写入你的任何真实存储。零外链、零依赖、数据不出本机。",
    "priority": 21
  },
    {
    "chip": "AI 应用",
    "name": "棱镜 PRISM：19 个工具各自只看见你一面，它把全部合起来看",
    "url": "/web/prism/",
    "desc": "读取套件里 19 个 app 的本地账本（校准/价值观/时间/关系/决策/记忆/AI 代理授权/每日状态），折到 8 个统一域后检测跨应用矛盾——你声称在乎的和你实际投入的对不上、多个独立系统同时测出你在同一域过度自信、高引力关系已经衰减到失联、你说自己精力充沛但吸引子记的每日能量分并不支持。输出 0–100 一致性指数 + 每条矛盾的证据与修复直链，再算出先修哪一条最划算（修好它指数从 44 涨到 59）、以及要修几条才到 60/70/80 分——因为每条矛盾的贡献相互独立，这是精确最优解而非估算。接上委任状后，它还能发现「你在乎钱的边界，但有两个 AI 代理没有金额上限」这类你自己看不见的矛盾。连「这条矛盾修好过 2 次又回来了」它也记得——修好又复发不是没修，是结构问题。它更进一步把复发折回领域：哪个域一直让你在同一个地方摔跤（关系域清空过 2 次又回来，其中一次还是换了形态回来的），你就能对着结构下手，而不是再靠一次意志力。它还会把摩擦按域聚合算出域级处方：清空「关系」域最划算 +23 分（占可修复拖累 53%），并且如实标出「结构性问题，清空一次不够」——单条处方治标，域级处方治结构。只读、零外链、数据不出本机",
    "priority": 22
  },
    {
    "chip": "AI 应用",
    "name": "AURA 灵韵：把人生当能量场，算出你的能量汇率",
    "url": "/web/aura/",
    "desc": "把人生当能量场：输入（食物/睡眠/运动）→ 状态（情绪/精力/专注）→ 输出（工作/创作/社交），算出一个数——能量汇率 = 输出分 ÷ 输入分。高于 1 是超额回报，低于 0.7 说明能量在中间漏掉了，泄漏指数直接告诉你有多少是白烧的。**跨源读取** ATTRACTOR/CHRONO/PLUMB/STAKES/COMMIT 的本地数据，全部在浏览器里完成、不上传；PLATE 模块记一餐只要三步，自动算碳水蛋白脂肪热量，攒够数据后画「食物→情绪」散点图并拟合趋势线。行动建议引擎按优先级给最多三条：强制恢复 / 黄金冲刺 / 创作窗口 / 学习窗口 / 价值对齐 / 风险审视，每条都能展开看为什么、点「记下这条」留档回看。零依赖单文件，深浅双主题，手机端餐次自动压成卡片 · 数据已接入棱镜 PRISM",
    "priority": 28.5
  },
    {
    "chip": "AI 应用",
    "name": "专栏文章：把人生当能量场——你的能量都漏到哪去了",
    "url": "/web/mp-20261103-aura-energy-field.html",
    "desc": "你记了睡眠、步数、待办、预算，但从没算过：今天吃进去的、睡回来的能量，最后变成了多少真正的产出，中间漏掉了多少。AURA 用「输入→状态→输出」三段模型，把每一段算成分，相除得到能量汇率与泄漏指数；它直接读取同浏览器里其他应用的本地数据（ATTRACTOR/CHRONO/PLUMB/STAKES/COMMIT），全部在本地完成、没有服务器没有账号。文章讲了为什么「量化一切却从没量化转化」是个盲区、汇率怎么读、PLATE 食物-情绪关联怎么用，以及三条最容易踩的坑（汇率越高不等于越好、跨源读取依赖同源、数据存在浏览器里会随清缓存丢失）",
    "priority": 28.6
  },
    {
    "chip": "AI 应用",
    "name": "晨语卡 MornCard：把晨报金句做成卡片，或封存给未来的自己",
    "url": "/web/morncard/",
    "desc": "读到一句想分享却打不开 Canva？晨语卡把做图压缩成一次点击：输入或从晨报金句里选一句，挑个主题，实时预览，一键下载 1080×1350 卡片；或封存给未来某天的自己，到期前谁也看不到内容。数据只留本机浏览器，零上传零追踪。",
    "priority": 23
  },
    {
    "chip": "AI 应用",
    "name": "SHED 卸：给身上每一样东西算月供",
    "url": "/web/shed/",
    "desc": "你所有的工具都在教你怎么加，没有一个在问：你身上是不是背了太多该卸下的东西。SHED 把承诺/物品/订阅/关系/习惯/身份六类持有物摊平成一张月度账单，算四维成本——金钱、时间、**注意力**（它占你多少后台进程）、**情绪**（净消耗还是净滋养，负值抵扣）。每样给出 0-100 的负担指数，再用**减负回报率 = 负担 ×（1 − 卸下代价）÷（1 + 已投入）**排序，直接告诉你先卸哪一个。专设**沉没成本陷阱**识别（投入多、负担重、其实卸掉不难），带模拟器——勾几项立刻看卸掉后账本变成什么样；还给了**第三种状态「停放」**：不想留又还没准备好扔的，填一个复查日期和判断条件，注意力税立刻降到 20%，到日子自动提醒你兑现（依据 Masicampo 和 Baumeister 2011 的研究：给未完成的事做具体计划即可消除认知干扰）。卸下会记进「卸下记录」，累计省下多少元/小时，随时可恢复。跨源读取 TEMPO/PLUMB/STAKES/AURA 的本地数据做交叉提醒，全部在浏览器完成、不上传。零依赖单文件，深浅双主题，手机端自适应",
    "priority": 28.7
  },
    {
    "chip": "AI 应用",
    "name": "专栏文章：给身上每一样东西算月供",
    "url": "/web/mp-20261103-shed-subtraction.html",
    "desc": "真实的疲惫往往不是做得太少，是身上挂着的东西太多。一份三年前的兼职、一柜子不穿的衣服、五个只用一个的会员、一个每天几百条消息的群——单独看都不算什么，加起来是一座看不见的山。SHED 把「持有」翻译成「月供」：四维成本（金钱/时间/注意力/情绪）+ 负担指数 + 减负回报率，告诉你先卸哪一个；专设沉没成本陷阱识别，配模拟器让你卸之前先看看；还有「停放」第三态——填个复查日期和条件，注意力税降到 20%，到日子自动提醒你兑现。文章讲了为什么整个行业都在教加法、四维成本怎么算、ROI 公式里那个被单元测试抓出来的坑，以及「卸载没有成就感，它只是让一切回到零」这件事为什么值得做",
    "priority": 28.8
  },
    {
    "chip": "AI 应用",
    "name": "AI 大事记：把改写行业的 AI 大事件抽成稀有卡",
    "url": "/web/eventdeck/",
    "desc": "2258 篇晨报里那些改写行业的大事件——HBM4 量产、人形机器人元年、脑机接口获批、室温超导三次证伪——不再只是读过的标题。AI 大事记把它们做成 UR/SSR/SR/R 四档稀有度的收藏卡：每天免费抽 3 次、集图鉴、重复分解、碎片合成、点亮成就、连签攒积分；每张卡对应一篇真实晨报，点开就回到原文。数据只留本机浏览器，零上传零追踪。",
    "priority": 28.9
  },
    {
    "chip": "AI 应用",
    "name": "FORGE 铸：说一句话，铸一件工具",
    "url": "/web/forge/",
    "desc": "你手机里装着几十个 App，每一个都在解决别人的问题。FORGE 换了个方向：**用一句自然语言描述需求，当场铸出一个能用的小工具**。流水线是「你的一句话 → 模型输出 JSON 工具定义 → 契约校验（组件白名单/属性白名单/动作存在性/纯函数性）→ 不过就带错误回喂重铸，最多 3 轮 → 用初始状态真跑一次视图 → 预览即成品」。模型写不了任意代码，只能在白名单里组装界面，既安全又保证结构质量。不满意**改一句话**重铸，每次修改有版本快照可回滚、操作可撤销；任何工具都能**导出成自包含单文件**，离线双击就能开，不需要 FORGE 也不需要网络——这是对平台锁定的直接回答。开箱预置 10 件真实小工具（咖啡因与睡眠/耗材更换/域名证书哨兵/家庭保修/求职管道/借出登记/植物浇水/待看清单/订阅到期/每周复盘），可直接用可改。零账号、数据只在本机浏览器；铸造需在设置里填自己的模型接口，不填也能用预置与记录",
    "priority": 28.9
  },
    {
    "chip": "AI 应用",
    "name": "专栏文章：从下载别人的软件，到说出自己的软件",
    "url": "/web/mp-20261103-forge-personal-software.html",
    "desc": "过去四十年软件的生产方式是：别人想清楚需求→做成产品→你下载使用，挑不到就凑合。AI 时代本该改变，但多数「AI 生成应用」只是把问题从「找不到工具」变成「不会部署」。FORGE 的判断是：用户要的不是代码，是一件明天还能用、还能改、还能带走的东西。文章讲清了它和聊天/低代码/生成器/模板商店/云服务的五条界线、那条严格的铸造流水线（为什么模型不能写任意代码）、改一句话与版本快照为什么是「敢用」的前提、导出单文件如何破解平台锁定，以及最容易被忽略的两点：铸造是概率性的（三轮失败会降级交付简版而非报错），以及铸造需要你自己配模型接口（不填也能用预置与记录）",
    "priority": 29.0
  },
    {
    "chip": "AI 应用",
    "name": "FORGE · 炉：7 个认知伙伴替你争辩，你来综合",
    "url": "/web/forge-debate/",
    "desc": "一个多智能体辩论熔炉。你提出一个问题，7 个具有不同认知偏好的智能体（苏格拉底/斯多葛/实用主义/未来主义/怀疑论/共情者/系统论者）围绕它争辩、挑战、补充。你旁观、参与、综合，最终生成你自己的立场。输出不是答案——是立场地图 + 综合报告 + 你的综合立场。在炉中，思想不被给出，被锻造。",
    "priority": 36
  },
    {
    "chip": "AI 应用",
    "name": "STAKES 风险敞口：把你的风险和损失放在一张地图上，算清该先修哪条",
    "url": "/web/stakes/",
    "desc": "把企业级风险管理搬进个人生活：登记你最担心的风险，按「概率×影响」画进四象限地图，再用组合视角看集中度（HHI / 有效风险数 / 分散化收益）与风险相关性——正相关的风险会一起爆。级联多米诺找出「一个失业会点着多少事」与自我强化循环；蒙特卡洛一万次模拟算出一年最坏 5% 的尾部损失（VaR95）；缓解 ROI 告诉你先花哪笔钱最划算。零依赖单文件，数据只存本机浏览器 · 数据已接入棱镜 PRISM",
    "priority": 24.8
  },
    {
    "chip": "AI 应用",
    "name": "FATE 预测中心：个人预言 · 群体对照 · 多源聚合",
    "url": "/web/fate/",
    "desc": "三个预测视角合成一个工作台，可直接导入你在 ECHO / AGORA 市 / NEXUS 枢 里的历史（单向只读，不改原数据）。个人预言：写下对自己未来行为的预测，到期强制结算，用 Brier 校准曲线回答你到底多了解自己；群体市场：多人对同一命题各自给概率，按历史准确度逆加权聚合，看分歧有多宽；多源聚合：人类 / AI / 市场 / 图谱四源在 log-odds 空间加权合并，谁的权重高由它自己的历史误差决定。统一 Brier 口径，跨三个视角给出同一张预测画像——你在哪方面准、哪方面系统性高估。零依赖单文件，数据只存本机 · 数据已接入棱镜 PRISM",
    "priority": 24.75
  },
    {
    "chip": "AI 应用",
    "name": "DREAM 梦：把每晚的梦当可测数据——不解梦，只审计",
    "url": "/web/dream/",
    "desc": "市面上的梦 App 全在「解梦」，DREAM 反着来：把梦当数据审计。晨起快速记梦（趁 REM 结束后十分钟窗——回忆率从 80% 掉到 58%，抓画面要趁早）；个人符号词典 + 星图式共现网络（套件里第一张网络图），你的水、旧宅、牙齿各自有频率、效价与噩梦率；跨夜连载检测——同一批符号连续几夜登场会被认定为一章，连续性指数告诉你夜世界多爱连播；清明训练站证据说话：现实检验打卡+依从率，并明说 RC 单用证据弱、MILD+WBTB 才有 46% 夜清明率（Aspy 2017）；噩梦配 IRT 复健台账——改写结局、排演计数、复发结算，临床荟萃 g≈0.87、AASM B 级推荐。梦健康五维（捕获/符号/平衡/清明/直面）给 A+…D 评级与判读处方，梦回声随机重放旧梦，14 枚夜巡徽章，效价谱看 30 梦走向，睡眠时长×回忆对照看哪个枕头上梦最多。零依赖单文件，数据只存本机浏览器 · 数据已接入棱镜 PRISM",
    "priority": 28.0
  },
    {
    "chip": "AI 应用",
    "name": "专栏文章：DREAM 梦——不是解梦App，是梦境审计仪",
    "url": "/web/mp-20261107-dream-audit.html",
    "desc": "你一生会做十几万个梦，绝大多数醒来十分钟就蒸发。市面上的梦产品全是「捕获+解梦」：录音、标签、周公在线。DREAM 把方向反过来——不解梦，只审计：你的符号词典（不是固定通用词典，是你自己的）、符号共现星图、跨夜连载检测、清醒训练的诚实记分（现实检验单用证据弱，MILD+WBTB 才是 46% 夜清明率的正解）、噩梦的 IRT 复健台账（改写-排演-复发结算，AASM B 级推荐）。文章讲清为什么「审计优先」在梦这个赛道是空白，以及把玄学变成可测数据的完整方法论",
    "priority": 28.1
  },
    {
    "chip": "AI 应用",
    "name": "MYTHOS 章回：把你的人生编译成一部正在书写的章回体小说",
    "url": "/web/mythos/",
    "desc": "日记类产品停在「情绪分析」，叙事结构层是空白——本作从量化自我跃迁到叙事自我。把人生事件编译成章回体小说并审计其写作质量：叙事健康五维（连贯/能动/救赎/回收/张力，A+ 到 D 评级），救赎/污染序列检测（McAdams 编码：相邻事件坏转好=救赎，好转坏=污染；序列比是幸福感的叙事预测子），张力曲线（权重×情绪合成，转折点菱标，叙事疲劳带预警），契诃夫之枪伏笔账本（埋设→发酵→回收/断线状态机 + 回收率），旅程罗盘（Campbell 单一神话 12 阶段环形 + 滞留预警），八原型分布（Jung/Pearson）与六基调光谱。自动断回 + 回目对仗生成，每回附小注（起讫/事件数/张力/阶段）。深/浅双主题（夜航书房/晨读），零依赖单文件，数据只存本机浏览器。 · 数据已接入棱镜 PRISM",
    "priority": 28.0
  },
    {
    "chip": "AI 应用",
    "name": "专栏文章：MYTHOS 章回——你的人生不是一份数据报表，是一部正在写的书",
    "url": "/web/mp-20261107-mythos-narrative-engine.html",
    "desc": "你已经在量化自己：步数、睡眠、专注时长、预测校准、决策质量。可这些数字回答的是「我过得怎么样」，没有一个回答「我的故事讲成了什么样」。MYTHOS 换了个对象：不再审计数据，而是审计叙事——把一件件事编译成章回体小说，再问一句：这部小说，写得好吗？文章把四个理论支柱（McAdams 叙事身份与救赎序列、Campbell 单一神话、契诃夫之枪、Freytag 张力弧）逐一落到可算的指标上，讲清为什么「叙事结构层」是量化自我之后的市场空白，以及五维评分怎么读、断回与回目怎么生成。",
    "priority": 28.05
  },
    {
    "chip": "AI 应用",
    "name": "人生审计仪工作台：9 台审计仪，把人生各维度量化审计",
    "url": "/web/shenji/",
    "desc": "人生审计仪工作台 · 统一入口：把分散的审计仪收进一处——FOSSIL 化石 / PACTS 协定 / IDIOM 语纹 / HERESY 异端 / PROXY 替 / HALO 光环（已接入棱镜）/ FRICTION 摩擦 / SAGA 传 / DRIFT 漂，9 台仪器同屏、tab 切换、独立打开。一句话主题：你不是缺方向，是缺量过夹角、算过账、验过伪的数字。零依赖单文件，数据只存本机浏览器，深/浅双主题。",
    "priority": 29.7
  },
    {
    "chip": "AI 应用",
    "name": "人生实验台：把生活判断写成可证伪的实验，到期解盲",
    "url": "/web/shiyantai/",
    "desc": "把 TRIAL 与 PROBE 两台实验台收进一处。TRIAL 试 · N-of-1 个人随机试验台——把生活疑问写成一次随机试验，敢说「证据不足」；PROBE 探针 · 人生假设实验台——把「我应该能…」写成可证伪的实验，四件套齐备才立项，到期自动解盲、**Brier 分数**记误差、**校准曲线**看是否过度自信。一句话主题：**判断不值钱，可证伪才值钱**。零依赖单文件，数据只存本机浏览器，深/浅双主题。",
    "priority": 29.8
  },
    {
    "chip": "升级台账",
    "name": "workbuddy 沙箱节点软件升级报告：第四轮 14 项全部最新 · 零回归",
    "url": "/web/mp-20261125-workbuddy-node-upgrade-report.html",
    "desc": "**Linux 容器节点第四轮全量升级实战**：chromium 108 / docker 29.10.1 / rg 16.0.0（大版本）/ pipx 1.19.1 / uv 0.13.10 / 5 个破损 npm 全局包修复 + codewhale 新装，agent2api 与 cf-tunnel 两个生产容器镜像同参重建（10 秒 healthy、会话零中断）。一次升级撞上 6 个新坑全记录：npm 12 install-scripts 白名单（不带 --allow-scripts=假修复）、PyPI 镜像名实不符、cloudflared 移除 --no-autoupdate、**bind mount 在外部 daemon 的文件视图错位**（token 变目录，容器层 docker cp 方案根治）、pypi.org 直连卡死、suite-run 空跑。多会话认领-撞车-停滞移交协作全过程，smoke 260/260、16 项确认本已最新、5 个回滚锚点。与「PC 全软件升级报告」（Windows 工作站）、「机队三机升级报告」（Mac fleet）互为姊妹篇",
    "priority": 3.1
  }
]


def _rich_desc(s) -> str:
    """esc 之后把 desc 里的粗体标记还原成 <strong>。

    卡片 desc 混用两种写法：markdown `**粗体**` 与 HTML `<b>粗体</b>`。
    旧渲染只做 esc，导致线上字面显示 `**粗体**` / `&lt;b&gt;`。
    此处把两者都还原为 <strong>（在 esc 之后做，故来源文本已被安全转义）。
    """
    out = esc(s or "")
    out = re.sub(r"\*\*([^*\n]+)\*\*", r"<strong>\1</strong>", out)
    out = out.replace("&lt;b&gt;", "<strong>").replace("&lt;/b&gt;", "</strong>")
    return out


def render_diy_hero() -> str:
    """DIY 专栏主打横幅（核心文章，视觉权重最高）。"""
    items = sorted(DIY_ARTICLES, key=lambda x: x.get("priority", 99))
    if not items or not items[0].get("feature"):
        return ""
    feat = items[0]
    furl = feat["url"]
    # 主打横幅同样挂 .v2-card 契约（.v2-title > a 提供 href），使分享/收藏可用。
    # .v2-sum 用v2-diy-desc 兜底样式，视觉不变。
    return ('<section class="v2-block v2-diy-hero" id="server-diy">'
            '<div class="v2-diy-banner v2-card">'
            '<span class="v2-diy-tag">核心专栏 · 服务器DIY</span>'
            f'<h2 class="v2-h2 v2-diy-title v2-title">'
            f'<a href="{esc(furl)}"{_link_attrs(furl)}>'
            f'{esc(feat["name"])}</a></h2>'
            f'<p class="v2-diy-desc v2-sum">{_rich_desc(feat.get("desc"))}</p>'
            f'<div class="v2-meta">'
            f'<a class="v2-diy-cta" href="{esc(furl)}"{_link_attrs(furl)}>阅读全文 →</a></div>'
            '</div></section>')


def render_diy_all() -> str:
    """DIY 专栏文章列表（主打篇已用横幅展示，此处列出其余文章）。

    2026-10-29：chip="AI 应用" 的条目抽成独立「AI 应用」区块，
    紧跟「专栏文章」之后——此前 6 张 app 卡片混排在文章列表里，
    只靠卡片内小标签区分，首页没有可直达的「AI 应用」栏目。
    """
    items = sorted(DIY_ARTICLES, key=lambda x: x.get("priority", 99))
    # 2026-10-13：feature 已废除，所有文章统一进列表
    apps = [a for a in items if a.get("chip") == "AI 应用"]
    rest = [a for a in items if a.get("chip") != "AI 应用"]

    def _card(a):
        chip = f'<span class="v2-chip">{esc(a.get("chip") or "")}</span>' if a.get("chip") else ""
        url = a.get("url") or ""
        # 品牌图标（仅 AI 应用卡片）：内联 SVG，currentColor 随 accent 适配深浅色。
        # 图标与 chip 同一 flex 行（v2-app-head）：图标左、chip 右，头部更紧凑。
        ic = APP_ICONS.get(url)
        head = ""
        if ic:
            head = (f'<div class="v2-app-head">'
                    f'<div class="v2-app-ico" aria-hidden="true">{ic}</div>'
                    f'<div class="v2-app-head-r">{chip}</div></div>')
        else:
            head = chip
        # 卡片同时挂 .v2-link（沿用 DIY 专用视觉）与 .v2-card（share/bookmark 的挂载契约）：
        # 两个模块都只扫 .v2-card，并从 .v2-title > a 取 href、从 .v2-sum 取摘要。
        # 保留 .v2-link-name/.v2-link-desc 作为兼容别名，避免打断既有 CSS 选择器。
        return (
            f'<article class="v2-link v2-card">'
            f'{head}'
            f'<h3 class="v2-title v2-link-name">'
            f'<a href="{esc(url)}"{_link_attrs(url)}>'
            f'{esc(a["name"])}</a></h3>'
            f'<p class="v2-sum v2-link-desc">{_rich_desc(a.get("desc"))}</p>'
            f'<div class="v2-meta">'
            f'<span class="v2-src">DIY 专栏</span>'
            f'<a class="v2-read" href="{esc(url)}"{_link_attrs(url)}>阅读全文 →</a></div>'
            f'</article>')

    out = []
    if rest:
        out.append('<section class="v2-block" id="server-diy-all">'
                   + render_block_head("专栏文章", "手机 / 盒子 / 服务器 / 可视化 · 共 %d 篇" % len(items))
                   + f'<div class="v2-links">{"".join(_card(a) for a in rest)}</div></section>')
    if apps:
        # 2026-11-10：按「核心功能 → 典型使用场景」分 9 类展示；
        # 11 篇介绍同名应用的专栏文章不再单列为应用，改为对应应用卡片下的
        # 「延伸阅读」链接（可逆、文章页仍可访问，不死链）。
        # 视觉差异化沿用 accent 左边框 + 分组头，深浅色自动适配。
        by_url = {a["url"]: a for a in apps}
        merged_urls = set(DIY_APP_MERGES)
        primary = [a for a in apps if a["url"] not in merged_urls]
        cat_urls = {u for c in DIY_APP_CATS for u in c["apps"]}
        assert cat_urls == {a["url"] for a in primary}, "分类覆盖与实际应用不一致"
        # 主应用 -> 被合并的文章（可能多篇）
        extras = {}
        for art, host in DIY_APP_MERGES.items():
            extras.setdefault(host, []).append(art)

        def _card2(a, extra_urls=None):
            base = _card(a)
            if not extra_urls:
                return base
            links = "".join(
                f'<a class="v2-diy-more" href="{esc(u)}"{_link_attrs(u)}>专栏解读 · '
                f'{esc(by_url[u]["name"].split("：")[0][:22])} →</a>'
                for u in extra_urls if u in by_url)
            if not links:
                return base
            return base.replace(
                '<span class="v2-src">DIY 专栏</span>',
                '<span class="v2-src">DIY 专栏</span>'
                f'<span class="v2-diy-mores">{links}</span>', 1)

        # 分组头 + 卡片：每组一段，分类依据直接可见
        groups = []
        for i, c in enumerate(DIY_APP_CATS):
            cards = "".join(_card2(by_url[u], extras.get(u))
                            for u in c["apps"] if u in by_url)
            groups.append(
                f'<div class="v2-diy-cat" id="diy-cat-{i}">'
                f'<div class="v2-diy-cat-head">'
                f'<h3 class="v2-diy-cat-name">{esc(c["name"])}'
                f'<span class="v2-diy-cat-n">{len(c["apps"])} 个</span></h3>'
                f'<p class="v2-diy-cat-basis">{esc(c["basis"])}</p>'
                f'<p class="v2-diy-cat-note">{esc(c["note"])}</p>'
                f'</div><div class="v2-links">{cards}</div></div>')

        # 分类总览表（分类名称 / 依据 / 应用数 / 备注）
        ov_rows = "".join(
            "<tr><th>" + esc(c["name"]) + "</th>"
            "<td>" + esc(c["basis"]) + "</td>"
            "<td>" + str(len(c["apps"])) + "</td>"
            "<td>" + esc(c["note"]) + "</td></tr>" for c in DIY_APP_CATS)
        overview = (
            '<details class="v2-diy-detail"><summary>分类总览（'
            + str(len(DIY_APP_CATS)) + ' 类 · ' + str(len(primary)) + ' 个应用）</summary>'
            '<div class="v2-diy-table-wrap"><table class="v2-diy-table">'
            '<thead><tr><th>分类名称</th><th>分类依据（核心功能 → 典型场景）</th>'
            '<th>应用数</th><th>备注</th></tr></thead>'
            '<tbody>' + ov_rows + '</tbody></table></div></details>')
        bd_items = "".join(
            "<li><strong>" + esc(t) + "</strong>：" + esc(x) + "</li>"
            for t, x in DIY_APP_BOUNDARY)
        boundary = (
            '<details class="v2-diy-detail"><summary>归类边界与重复项合并说明</summary>'
            '<ul class="v2-diy-bd">' + bd_items + '</ul>'
            '<p class="v2-diy-bd-foot">整体按「核心功能 → 典型使用场景」两级维度归类，'
            '共 %d 类、%d 个应用，每个应用只计入一个主类别；名称均照抄专栏卡片原文。</p>'
            % (len(DIY_APP_CATS), len(primary))
            + '</details>')

        apps_style = (
            '<style>#server-diy-apps .v2-block-head{position:relative}'
            '#server-diy-apps .v2-block-head::before{content:"";position:absolute;'
            'left:0;top:2px;bottom:2px;width:3px;border-radius:2px;'
            'background:linear-gradient(180deg,var(--v2-accent),transparent)}'
            '#server-diy-apps .v2-links .v2-link{border-left:3px solid var(--v2-accent)}'
            '#server-diy-apps .v2-links .v2-link:hover{border-left-color:var(--v2-accent)}'
            '#server-diy-apps .v2-chip{color:var(--v2-accent);'
            'background:color-mix(in srgb,var(--v2-accent) 12%,transparent);'
            'border-color:color-mix(in srgb,var(--v2-accent) 35%,transparent)}'
            '#server-diy-apps .v2-app-ico{width:44px;height:44px;border-radius:12px;'
            'display:flex;align-items:center;justify-content:center;color:var(--v2-accent);'
            'background:color-mix(in srgb,var(--v2-accent) 14%,transparent);'
            'border:1px solid color-mix(in srgb,var(--v2-accent) 30%,transparent);'
            'flex:none}#server-diy-apps .v2-app-ico svg{width:26px;height:26px}'
            '#server-diy-apps .v2-app-head{display:flex;align-items:center;gap:10px}'
            '#server-diy-apps .v2-app-head-r{display:flex;align-items:center;flex:1}'
            '#server-diy-apps .v2-app-head-r .v2-chip{margin-bottom:0}'
            '#server-diy-apps .v2-link .v2-meta{margin-top:auto}'
            # --- 9 类分组样式（深浅色沿用 --v2-* 令牌） ---
            '#server-diy-apps .v2-diy-cat{margin:22px 0 8px}'
            '#server-diy-apps .v2-diy-cat-head{border-left:3px solid var(--v2-accent);'
            'padding:2px 0 2px 12px;margin-bottom:12px}'
            '#server-diy-apps .v2-diy-cat-name{font-size:17px;font-weight:700;'
            'margin:0 0 5px;color:var(--v2-text,var(--text))}'
            '#server-diy-apps .v2-diy-cat-n{font-size:12px;font-weight:600;'
            'margin-left:9px;padding:2px 9px;border-radius:999px;'
            'color:var(--v2-accent);'
            'background:color-mix(in srgb,var(--v2-accent) 13%,transparent)}'
            '#server-diy-apps .v2-diy-cat-basis{font-size:12.5px;line-height:1.6;'
            'margin:0 0 4px;color:var(--v2-text2,var(--text2))}'
            '#server-diy-apps .v2-diy-cat-note{font-size:11.5px;line-height:1.5;'
            'margin:0;opacity:.72;color:var(--v2-text2,var(--text2))}'
            '#server-diy-apps .v2-diy-mores{display:flex;flex-wrap:wrap;gap:6px;'
            'margin-left:auto}'
            '#server-diy-apps .v2-diy-more{font-size:11px;text-decoration:none;'
            'color:var(--v2-accent);border:1px solid color-mix(in srgb,var(--v2-accent) 32%,transparent);'
            'border-radius:6px;padding:2px 7px}'
            '#server-diy-apps .v2-diy-more:hover{background:color-mix(in srgb,var(--v2-accent) 12%,transparent)}'
            '#server-diy-apps .v2-diy-detail{margin:10px 0 4px;border:1px solid var(--v2-border,var(--border));'
            'border-radius:10px;padding:10px 14px}'
            '#server-diy-apps .v2-diy-detail>summary{cursor:pointer;font-size:13px;'
            'font-weight:600;min-height:44px;display:flex;align-items:center}'
            '#server-diy-apps .v2-diy-table-wrap{overflow-x:auto}'
            '#server-diy-apps .v2-diy-table{border-collapse:collapse;width:100%;font-size:12px}'
            '#server-diy-apps .v2-diy-table th,#server-diy-apps .v2-diy-table td{'
            'border:1px solid var(--v2-border,var(--border));padding:7px 9px;'
            'text-align:left;vertical-align:top;line-height:1.55}'
            '#server-diy-apps .v2-diy-table thead th{background:var(--v2-card,var(--card));font-weight:700}'
            '#server-diy-apps .v2-diy-bd{margin:6px 0;padding-left:20px;font-size:12px;line-height:1.75}'
            '#server-diy-apps .v2-diy-bd li{margin-bottom:7px}'
            '#server-diy-apps .v2-diy-bd-foot{font-size:11.5px;opacity:.8;margin:8px 0 2px}'
            '#server-diy-apps .v2-diy-full{margin:16px 0 4px;font-size:13px;line-height:1.7}'
            '#server-diy-apps .v2-diy-full a{color:var(--v2-accent);text-decoration:none;'
            'border-bottom:1px dashed color-mix(in srgb,var(--v2-accent) 50%,transparent)}'
            '#server-diy-apps .v2-diy-full a:hover{border-bottom-style:solid}'
            '</style>')
        # 全景目录入口：区块头放一份（实测该区高 16894px，若只放末尾，
        # 入口落在 26003px、用户要滚约 20 屏才看得到），列表末尾再放一份
        # 供看完清单的用户直接跳转。
        _full_link = ('<p class="v2-diy-full"><a href="/web/ai-apps.html">'
                      '查看「AI 应用全景目录」（13 类 · 含 AI 编程工具 / 模型网关 / '
                      '模型与视觉服务 / 第三方提及）→</a> · <a href="/web/apps-all.html">全部 74 个自建应用 →</a></p>')
        out.append('<section class="v2-block" id="server-diy-apps">'
                   + apps_style
                   + render_block_head("AI 应用", "按核心功能分 %d 类 · 单文件 · 零外链 · 共 %d 个"
                                       % (len(DIY_APP_CATS), len(primary)))
                   + _full_link
                   + overview + boundary
                   + "".join(groups)
                   + _full_link
                   + '</section>')
    return "".join(out)
