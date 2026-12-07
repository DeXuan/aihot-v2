# 首页全按钮 E2E 测试报告（#458）

- 时间：2026-11-29T15:12:38.121Z
- 目标：https://xn--888-vw3e05fxyzc07e.cn:9006/web/index.html
- 结果：**14/14 通过**，全部通过

| ID | 用例 | 结果 | 明细 |
|---|---|---|---|
| A | 分区导航：6 个 seg-btn 点击后面板激活+aria 同步 | ✅ | 共 6；异常 0；server-diy:101 timeline:32 rank:0 cats:26 archive:60 more:13 |
| B | 榜单切换：16 个 rank-tab 点击后选中态+aria 迁移 | ✅ | 共 16；未选中 0；boards=today-hot,week-pick,editor-pick,all-time,today-hot,week-pick,editor-pick,all-time,today-hot,week-pick,editor-pick,all-time,today-hot,week-pick,editor-pick,all-tim |
| C | 子类筛选：各分类 tab 点击后 sec 过滤+选中态 | ✅ | 覆盖 7 个分类；异常 0；news 4→1 \| research 3→1 \| shopping 2→1 \| travel 1→1 \| insight 1→1 |
| D | 排版模式：list/grid 切换 → data-view+sessionStorage+aria | ✅ | list→list(ss=list,aria=true)；grid→grid(ss=grid,aria=true) |
| E1 | 主题按钮：3 次点击循环 3 种模式 | ✅ | 序列 ["light","dark","auto"] distinct=3 |
| E2 | 主题持久化：reload 后保持点击后的模式 | ✅ | reload 后 mode=auto（末位=auto） |
| F | 搜索：打开即输入→命中；空态/清空 四态功能正常 | ✅ | {"initialOpen":false,"open":true,"hasInput":true,"busyOnOpen":"false","hits":20,"indexReadyMs":200,"tip":"共 500 条（显示前 20） · ↑↓ 选择 · Enter 打开 · Esc 关闭","busyAfterReady":"false","emp |
| G | 分页：多页 sec 点第 2 页 → data-cur=2 + 单 grid 可见 | ✅ | sec=research-macro total=3 grids=0 after(cur=2,vis=1) |
| H | 签到：点击→已签态+localStorage；重置清库；导出按钮在位 | ✅ | {"hasBtn":true,"beforeText":"签到","afterText":"今日已签 ✓","doneCls":true,"ls":true,"exportExists":true,"hasReset":true,"afterResetLs":false} |
| I | 折叠 fold：summary 点击后 open 状态翻转 | ✅ | 抽 2；异常 0；v2-diy-detail:false→true(0) v2-diy-detail:false→true(5) |
| J | 分享按钮：点击后有 toast/复制反馈 | ✅ | {"found":true,"tip":true} |
| K | 返回顶部：滚到底部后点击回到顶部 | ✅ | before=2487 after=0 docH=3387 found=true |
| L | 移动端抽屉：navtoggle 可开可关，入口已注入 | ✅ | {"tgFound":true,"drFound":true,"initialHidden":true,"afterOpenHidden":false,"ariaOpen":"true","paneEntries":7,"rowEntries":9,"afterCloseHidden":true,"ariaClose":"false"} |
| M | 锚点路由：hash 内链点击后 location.hash 更新 | ✅ | {"found":true,"href":"#cat-news","afterHash":"#cat-news"} |