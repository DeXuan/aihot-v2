# vb-board-refresh — 码上创看板刷新管线

每周自动刷新「码上创 · 投稿项目价值创意看板」（/web/vb-board/）：
拉取官方接口 → 建互动快照 → 全量链接体检 → 重建单文件 HTML（原子写 + .bak 备份，页面不空窗）

## 手动执行
    cd /opt/aihot-v2/vb-board-refresh
    python3 build_board.py --refetch --out /var/www/aihot-v2/vb-board/index.html

## 定时
systemd timer `vb-board-refresh.timer`（周一 07:33 Asia/Shanghai，Persistent=true）

## 数据文件
- products_raw.json   官方接口全量投稿
- stats_raw.json      站点统计
- link_status.json    链接体检结果（date + codes）
- history/snap-*.json 周互动快照（保留 12 期），两期以上自动在卡片显示周环比 ▲/▼

## 评分与体检口径
- 价值分 = 2·ln浏览 + 3·ln分享 + 2·ln评论 + 1·ln票数（防刷：票数权重最低）
- 票数 > 浏览×1.5 且 ≥50 票 → 标注 ⚠ 拉票嫌疑（仅口径提示）
- 链接体检：GET + Range 只取状态码，16 并发 / 6s 超时；无响应(0)或 ≥400 判失效，标注 ⛔
- 编辑榜单（创意榜/黑马榜/风向）以项目名为键，新上榜项目自动回退官方简介

## v9 实时模式（2026-11-18）
- 看板页「⚡ 实时刷新」按钮：浏览器经站内代理 /web/vb-board/api/ 拉取 vb.csdn.net 官方接口
  （nginx location 代理仅放行 products/stats 两个只读端点，缓存 120s）
- 浏览器端重算价值分（与 Python 同口径）并重渲：价值榜 / 四象限 / 双料冠军 / KPI / 全项目浏览器
- 创意榜 / 黑马榜为编辑榜，不随实时数据抖动；失败自动回退静态快照；sessionStorage 缓存 10 分钟
- 链接体检与周环比仍走每周 cron（页面为静态体检结果，实时模式不重复探测）

## v10 决策台（2026-11-18）
- AI 洞察面板：规则引擎（确定性、无外部依赖、可复现）——榜首摘要 / 低曝光高价值黑马 / 赛道集中度 / 工具首位 / 异常汇总 / 创意覆盖
  随数据重算（实时模式与赛道下钻均触发）；云端 LLM 路径已验证不可达（浏览器/服务器侧均超时），故采用规则引擎
- 异常侦测三类：价值-浏览背离（sc≥12 且浏览<60）、单周暴涨（≥300%）、疑似拉票（票>浏览×1.5 且≥50）
- 赛道下钻：四象限图例点击筛选，价值榜/四象限/双料冠军/洞察/异常同步聚焦；键盘可达（Enter/Space）
- 渲染架构：renderAll() 为唯一初始入口（TDZ 安全：drillCats 声明先于调用）
