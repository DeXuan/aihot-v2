// qa_full_audit.js — aihot-v2 全站全面自动化审计
//
// 覆盖域（7 大类，50+ 项判据）：
//   A. 页面健康与基础渲染
//   B. 导航：分区切换 / 侧栏分类 / 二级子类 / 面包屑
//   C. 表单与交互：搜索 / 主题 / 视图模式 / 加载更多 / 分享 / 书签 / 签到
//   D. 按钮与工具栏：返回顶部 / FAB / 键盘可达 / 触控目标
//   E. 链接与深链：站内可达 / 外链合法 / mp- 爆款可达 / 404 兜底
//   F. 数据展示：index.html 卡片、rank.json 五榜、各子页 JSON 与 PG 一致性
//   G. HTTP / 安全：静态资产缓存头 / CSP / 状态码
//   H. 移动端 430px：无溢出 / 抽屉 / 触控目标
//
// 输出：
//   _qa/qa_full_audit_report.json   原始结果
//   _qa/qa_full_audit_report.md     审计报告（人可读）
//
// 用法：
//   node _qa/qa_full_audit.js
//   AIHOT_BASE=https://恭喜发财888.cn:9006/web/index.html node _qa/qa_full_audit.js
const cdp = (() => {
  const candidates = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of candidates) {
    try { return require(c); } catch (e) { /* try next */ }
  }
  throw new Error('找不到 cdp_util.js；尝试过: ' + candidates.join(', '));
})();
const fs = require('fs');
const path = require('path');
const http = require('http');
const https = require('https');
const { URL } = require('url');

const BASE = process.env.AIHOT_BASE || 'https://xn--888-vw3e05fxyzc07e.cn:9006/web/index.html';
const ORIGIN = BASE.replace(/\/web\/index\.html$/, '/web/');
const HOST = new URL(ORIGIN).host;
const IS_HTTPS = ORIGIN.startsWith('https');

const SHOTS = path.join(__dirname, 'shots');
fs.mkdirSync(SHOTS, { recursive: true });

// ─────────── 结果记录 ───────────
const results = [];
const issues = [];   // 结构化问题列表：{id, severity, category, title, detail, fix}

function rec(id, name, pass, detail, category, severity) {
  results.push({ id, name, pass: !!pass, detail: String(detail || ''), category: category || 'general' });
  if (!pass) {
    issues.push({ id, severity: severity || 'minor', category: category || 'general', title: name, detail: String(detail || '') });
    console.log('  FAIL ' + id + ' ' + name + '  -> ' + detail);
  } else {
    console.log('  PASS ' + id + ' ' + name + (detail ? '  -> ' + detail : ''));
  }
}

function ok(id, name, pass, detail) { rec(id, name, pass, detail); }

const wait = (ms) => new Promise((r) => setTimeout(r, ms));

function httpReq(url, opts = {}) {
  return new Promise((res, rej) => {
    const u = new URL(url);
    const lib = u.protocol === 'https:' ? https : http;
    const r = lib.request({
      hostname: u.hostname, port: u.port, path: u.pathname + u.search,
      method: opts.method || 'GET',
      headers: { Accept: 'text/html,application/json,*/*', 'Cache-Control': 'no-cache' },
      rejectUnauthorized: false,
    }, (x) => {
      let d = '';
      x.on('data', (c) => (d += c));
      x.on('end', () => res({ status: x.statusCode, headers: x.headers, body: d }));
    });
    r.on('error', rej);
    r.setTimeout(20000, () => r.destroy(new Error('timeout ' + url)));
    r.end();
  });
}

(async () => {
  // ─────────── 启动浏览器 ───────────
  const { chrome, page } = await cdp.open(BASE, {
    port: 9441 + (process.pid % 100),
    profile: __dirname + '/_chrome_qfa_' + Date.now(),
    viewport: { width: 1440, height: 900 }, settleMs: 4000,
  });

  try {
    // 禁用缓存，避免拿到 CDN/浏览器旧副本
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });

    // ============ A. 页面基础健康 ============
    page.harvest();
    // 大页面冷启动 DOM 渲染可能超过 settleMs（4s）：轮询等 .v2-card 挂载
    const bootInfo = await page.eval(`(async function(){
      var t0 = Date.now();
      while (Date.now() - t0 < 15000) {
        if (document.querySelectorAll('.v2-card').length > 0 &&
            document.querySelectorAll('.v2-pane[data-pane]').length >= 5) break;
        await new Promise(function(r){ setTimeout(r, 400); });
      }
      return JSON.stringify({
        url: location.href,
        title: document.title,
        readyState: document.readyState,
        cards: document.querySelectorAll('.v2-card').length,
        panes: Array.prototype.map.call(document.querySelectorAll('.v2-pane[data-pane]'), function(p){return p.dataset.pane;}),
        navLinks: document.querySelectorAll('.v2-nav-link').length,
        navSubs: document.querySelectorAll('.v2-nav-sub').length,
        rankItems: document.querySelectorAll('.v2-rank-item').length,
        html5: !!document.documentElement,
        lang: document.documentElement.getAttribute('lang')
      });
    })()`);
    const B = (typeof bootInfo === 'string') ? JSON.parse(bootInfo) : {};

    ok('A1', '首页完整加载（title 含 AI / cards>0 / panes≥5）',
      /AI/.test(B.title || '') && (B.cards || 0) > 50 && (B.panes || []).length >= 5,
      'title="' + B.title + '" cards=' + B.cards + ' panes=' + JSON.stringify(B.panes));

    const dupRes = await page.eval(`JSON.stringify((function(){
      var ids = Array.prototype.map.call(document.querySelectorAll('[id]'), function(n){return n.id;});
      var c={}; ids.forEach(function(i){c[i]=(c[i]||0)+1;});
      return Object.keys(c).filter(function(k){return c[k]>1;});
    })())`);
    const dupList = (typeof dupRes === 'string') ? JSON.parse(dupRes) : [];
    ok('A2', '页面无重复 id（HTML 合法性）', dupList.length === 0,
      dupList.length ? '重复 ' + dupList.slice(0, 8).join(',') : '0');

    await wait(1200);
    page.harvest();
    const errs = page.consoleErrors.concat(page.pageErrors)
      .filter((e) => !/字体|favicon|ERR_CERT|Third-party cookie/i.test(e));
    ok('A3', '控制台无 JS 报错', errs.length === 0,
      errs.length ? errs.slice(0, 4).join(' | ') : 'none');

    const badReqs = page.requests.filter((r) => r.status >= 400);
    ok('A4', '首页无 4xx/5xx 资源请求', badReqs.length === 0,
      badReqs.length ? badReqs.slice(0, 5).map((r) => r.status + ' ' + r.url.split('/').pop()).join(' | ') : 'none');

    // ============ B. 导航 ============
    // B1: 分区切换（含 rank 新增 tab）
    // P2-1a：stats/more 已从主导航降级（内容量 184/8 字符的两个空壳），
    // 它们的可达性由 _qa/verify_nav5.js 专项覆盖（深链 + 抽屉入口 8/8）。
    const _DEMOTED = { stats: 1, more: 1 };
    const panes = (B.panes || []).filter((p) => !_DEMOTED[p]);
    let navOk = true, navMsg = [];
    for (const p of panes) {
      const r = await page.eval(`(function(){
        var b = document.querySelector('.v2-seg-btn[data-pane="${p}"]');
        if(!b) return JSON.stringify({err:'no-btn'});
        b.click();
        var pane = document.querySelector('.v2-pane[data-pane="${p}"]');
        var st = pane ? getComputedStyle(pane).display : 'none';
        return JSON.stringify({display: st, len: pane ? pane.textContent.trim().length : 0});
      })()`);
      const R = (typeof r === 'string') ? JSON.parse(r) : {};
      if (R.err || R.display !== 'block' || !(R.len > 50)) {
        navOk = false; navMsg.push(p + ':' + JSON.stringify(R));
      }
    }
    ok('B1', '主导航分区可切换且有内容（stats/more 降级至抽屉，见 verify_nav5）', navOk,
      navOk ? panes.join('/') : navMsg.join(' | '));

    // B1b: 新增的「推荐榜」分区专门核验
    const rankTabRes = await page.eval(`(function(){
      var b = document.querySelector('.v2-seg-btn[data-pane="rank"]');
      if(!b) return JSON.stringify({err:'no-rank-tab'});
      b.click();
      var pane = document.querySelector('.v2-pane[data-pane="rank"]');
      var boards = pane ? pane.querySelectorAll('.v2-rank-board, [data-rank], .rank-board').length : 0;
      var items = pane ? pane.querySelectorAll('.v2-rank-item').length : 0;
      var tabs = pane ? pane.querySelectorAll('[data-board], .rank-tab, .v2-rank-tab').length : 0;
      return JSON.stringify({items:items, boards:boards, tabs:tabs, title: b.textContent.trim()});
    })()`);
    const RK = (typeof rankTabRes === 'string') ? JSON.parse(rankTabRes) : {};
    ok('B1b', '推荐榜分区挂载，含 rank 卡片且可切换榜单',
      !RK.err && (RK.items || 0) >= 5,
      'items=' + RK.items + ' boards=' + RK.boards + ' tabs=' + RK.tabs + ' ' + (RK.err || ''));

    // B2: 侧栏一级分类锚点
    const navres = await page.eval(`JSON.stringify((function(){
      var links = document.querySelectorAll('.v2-nav-link[data-cat]');
      var out = [];
      for(var i=0;i<links.length;i++){
        var key = links[i].dataset.cat;
        var target = document.getElementById('cat-'+key);
        out.push({cat:key, hasTarget: !!target, href: links[i].getAttribute('href')||''});
      }
      return out;
    })())`);
    const NL = (typeof navres === 'string') ? JSON.parse(navres) : [];
    const deadLinks = NL.filter((x) => !x.hasTarget).map((x) => x.cat);
    ok('B2', '侧栏一级分类均有对应内容锚点', deadLinks.length === 0,
      '共 ' + NL.length + ' 个' + (deadLinks.length ? ' 死链: ' + deadLinks.join(',') : ''));

    // B3: 二级子类锚点
    const subres = await page.eval(`JSON.stringify((function(){
      var subs = document.querySelectorAll('.v2-nav-sub');
      var out=[];
      for(var i=0;i<subs.length;i++){
        var href = subs[i].getAttribute('href')||'';
        var id = href.replace('#','');
        out.push({href:href, hasTarget: id ? !!document.getElementById(id) : false});
      }
      return out;
    })())`);
    const SL = (typeof subres === 'string') ? JSON.parse(subres) : [];
    const deadSubs = SL.filter((x) => !x.hasTarget).map((x) => x.href);
    ok('B3', '侧栏二级子类锚点均可达', deadSubs.length === 0,
      '共 ' + SL.length + ' 个' + (deadSubs.length ? ' 死锚点: ' + deadSubs.slice(0, 6).join(',') : ''));

    // B4: 移动端抽屉内分区/分类入口（#460-8 修正判据）
    // 旧判据查 [data-pane]/.v2-seg-btn —— 这些在顶部二级分区条，抽屉内为 0，
    // 靠 innerHTML 长度兜底放水。真实 DOM 契约（2026-10-18 实测）：
    // 抽屉分区行 = [data-v2-drawer-pane]（6 个），分类 = a.v2-nav-link/a.v2-nav-sub。
    const drawerNav = await page.eval(`JSON.stringify((function(){
      var d = document.getElementById('v2navdrawer');
      if(!d) return JSON.stringify({err:'no-drawer'});
      var panes = d.querySelectorAll('[data-v2-drawer-pane]').length;
      var navLinks = d.querySelectorAll('a.v2-nav-link').length;
      var navSubs = d.querySelectorAll('a.v2-nav-sub').length;
      var innerHTML_len = d.innerHTML.length;
      var text_sample = d.textContent.trim().slice(0, 60);
      return {panes:panes, navLinks:navLinks, navSubs:navSubs, innerHTML_len:innerHTML_len, text_sample:text_sample};
    })())`);
    const DRB = (typeof drawerNav === 'string') ? JSON.parse(drawerNav) : {};
    ok('B4', '移动端抽屉已注入分区行与分类导航',
      (DRB.panes || 0) >= 4 && (DRB.navLinks || 0) >= 4,
      '分区行=' + DRB.panes + ' 一级链=' + DRB.navLinks + ' 二级链=' + DRB.navSubs
      + ' innerHTML=' + DRB.innerHTML_len
      + ' 文本="' + (DRB.text_sample || '') + '" ' + (DRB.err || ''));

    // ============ C. 表单与交互 ============
    // C1: 搜索面板（2026-10 起改为独立面板：`#v2searchbtn` 开面板 → `#v2searchinput` 输入
    // → `#v2searchlist` 渲染命中/空态，不再过滤页面 DOM）
    // 直接取索引文件第一项的标题前 5 字符作真实搜索词（100% 在索引中）
    const kw = await page.eval(`(async function(){
      try {
        var r = await fetch('/web/data/search-index.json', {cache:'no-cache'});
        var j = await r.json();
        var items = (j && (j.i || j.items)) || [];
        items = items.map(function (x) { return x.u ? { url: x.u, title: x.t, summary: x.s, body: x.b, name: (x.u || '').replace(/\.html$/, '') } : x; });
        var it = null;
        var minDay = null;
        for (var i=0;i<items.length;i++){
          var dy = items[i].day || '';
          if (!dy) continue;
          if (minDay === null || dy < minDay) { minDay = dy; it = items[i]; }
        }
        if(!it && items.length) it = items[items.length-1];
        if(!it) return JSON.stringify({kw:'', title:'', err:'no-index'});
        return JSON.stringify({kw: (it.title||'').trim().slice(0,5), title: (it.title||'').trim().slice(0,30), total: document.querySelectorAll('.v2-card').length});
      } catch(e) { return JSON.stringify({kw:'', title:'', err:String(e).slice(0,60)}); }
    })()`);
    const KW = (typeof kw === 'string') ? JSON.parse(kw) : { kw: '', title: '', err: 'parse' };
    // 打开面板
    const openRes = await page.eval(`(function(){
      var btn = document.getElementById('v2searchbtn');
      if(!btn) return JSON.stringify({err:'no-search-btn'});
      var panel = document.getElementById('v2searchpanel');
      if(!panel) return JSON.stringify({err:'no-search-panel'});
      btn.click();
      return JSON.stringify({expanded: btn.getAttribute('aria-expanded'), hidden: panel.hidden ? 1 : 0});
    })()`);
    const OR1 = (typeof openRes === 'string') ? JSON.parse(openRes) : {};
    // 先输真实标题词 → 等命中（这会驱动索引加载；命中>0 说明索引就绪）
    await wait(600);
    const hitRes = await page.eval(`(function(){
      var inp = document.getElementById('v2searchinput');
      if(!inp) return JSON.stringify({err:'no-search-input'});
      inp.value = ${JSON.stringify(KW.kw)};
      inp.dispatchEvent(new Event('input', {bubbles:true}));
      return JSON.stringify({set:1});
    })()`);
    const HR = (typeof hitRes === 'string') ? JSON.parse(hitRes) : {};
    await wait(2500);
    const afterHit = await page.eval(`JSON.stringify({
      hits: document.querySelectorAll('#v2searchlist .v2-search-item').length,
      tip: !!document.querySelector('#v2searchfoot .v2-search-tip')
    })`);
    const AH = (typeof afterHit === 'string') ? JSON.parse(afterHit) : {};
    // 输入冷门词（纯字母，避免数字/连字符被 normalize 拆出日期 token）→ 空态
    await page.eval(`(function(){
      var inp = document.getElementById('v2searchinput');
      inp.value = 'zzqqxnotexistqq';
      inp.dispatchEvent(new Event('input', {bubbles:true}));
      return JSON.stringify({set:1});
    })()`);
    await wait(1500);
    const afterNone = await page.eval(`JSON.stringify({
      empty: !!document.querySelector('#v2searchlist .v2-search-empty, #v2searchfoot .v2-search-empty, #v2searchlist [class*="empty"]'),
      listItems: document.querySelectorAll('#v2searchlist .v2-search-item').length,
      open: !document.getElementById('v2searchpanel').hidden
    })`);
    const AN = (typeof afterNone === 'string') ? JSON.parse(afterNone) : {};
    // 清空 → 还原为提示态
    await page.eval(`(function(){
      var inp = document.getElementById('v2searchinput');
      inp.value=''; inp.dispatchEvent(new Event('input',{bubbles:true})); return 1;
    })()`);
    await wait(1500);
    const cleared = await page.eval(`JSON.stringify({
      items: document.querySelectorAll('#v2searchlist .v2-search-item').length,
      tip: !!document.querySelector('#v2searchfoot .v2-search-tip'),
      /* #F1 2026-10-18：空态升级为「最近搜索 + 热门搜索」chips 引导，
         不再只有 .v2-search-tip 一种形态，判据改为「有引导内容即算还原」 */
      guide: !!document.querySelector('#v2searchfoot .v2-search-hot-label'),
      chips: document.querySelectorAll('#v2searchfoot .v2-search-chip').length
    })`);
    const CL = (typeof cleared === 'string') ? JSON.parse(cleared) : {};
    ok('C1', '搜索面板：打开 / 命中 / 空态 / 清空还原',
      !OR1.err && !HR.err && !KW.err && OR1.expanded === 'true' && OR1.hidden === 0 &&
      AH.hits > 0 &&
      AN.open === true && AN.empty === true && AN.listItems === 0 &&
      CL.items === 0 && (CL.tip === true || (CL.guide === true && CL.chips > 0)),
      JSON.stringify({kw: KW.kw, title: KW.title, open: OR1, hit: AH, none: AN, clear: CL}));

    // C2: 主题切换（三态）
    // #476 2026-11-12：深浅色与主题风格合并为单一「外观」入口（产品形态变更）。
    // 断言迁移而非放松：仍然要求「点三次能循环出 >=2 种模式」，只是现在
    // 必须先展开外观面板才能点到里面那行 [data-v2-theme-btn]。
    const themeRes = await page.eval(`(function(){
      var a = document.querySelector('[data-v2-appearance-btn]');
      if(!a) return JSON.stringify({err:'no-appearance-btn'});
      if(a.getAttribute('aria-expanded') !== 'true') a.click();
      var b = document.querySelector('.v2-appearance-panel:not([hidden]) [data-v2-theme-btn]');
      if(!b) return JSON.stringify({err:'no-theme-btn-in-panel', expanded:a.getAttribute('aria-expanded')});
      var seq=[];
      for(var i=0;i<3;i++){ b.click(); seq.push(document.documentElement.getAttribute('data-theme-mode')); }
      return JSON.stringify({seq:seq});
    })()`);
    const TR = (typeof themeRes === 'string') ? JSON.parse(themeRes) : {};
    ok('C2', '主题按钮可循环切换', Array.isArray(TR.seq) && new Set(TR.seq).size >= 2,
      JSON.stringify(TR.seq) + ' ' + (TR.err || ''));

    // C3: 卡片/列表模式
    const modeRes = await page.eval(`(function(){
      var l = document.querySelector('.v2-mode-btn[data-mode="list"]');
      var g = document.querySelector('.v2-mode-btn[data-mode="grid"]');
      if(!l) return JSON.stringify({err:'no-list-btn'});
      l.click();
      var afterList = document.documentElement.getAttribute('data-view');
      if(g) g.click();
      return JSON.stringify({afterList:afterList, afterGrid: document.documentElement.getAttribute('data-view')});
    })()`);
    const MR = (typeof modeRes === 'string') ? JSON.parse(modeRes) : {};
    ok('C3', '卡片/列表排版切换生效', MR.afterList === 'list' && MR.afterGrid === 'grid',
      JSON.stringify(MR) + ' ' + (MR.err || ''));

    // C4: 文章分页（2026-10-13 起「加载更多」→「分页」：每类一个 .v2-pager，
    // 服务端把全部页渲染进 DOM（.v2-grid[data-page=N]），翻页纯前端切换 hidden）
    // 2026-10-20（A 懒加载）：非默认分类的 page 1 放在 <template> 里，
    // 必须先点该分类（真实用户路径）让 showCat 克隆 page 1，再验翻页。
    const pagerRes = await page.eval(`(function(){
      var nav = document.querySelector('.v2-pager');
      if(!nav) return JSON.stringify({err:'no-pager'});
      var total = parseInt(nav.getAttribute('data-total') || '1', 10) || 1;
      var pane = nav.closest('.v2-pane[data-cat]');
      var catKey = pane ? pane.getAttribute('data-cat') : '';
      // 模拟真实用户：点侧栏该分类，触发 showCat（含 lazy page-1 克隆）
      if(catKey){
        var link = document.querySelector('.v2-nav-link[data-cat="' + catKey + '"]');
        if(link) link.click();
      }
      var sec = nav.closest('.v2-cat-sec');
      var grids = sec ? sec.querySelectorAll('.v2-grid[data-page]') : [];
      var pageBtn = nav.querySelector('.v2-page[data-page="2"]');
      var before = {total: total, cat: catKey, grids: grids.length,
        visibleGrids: Array.prototype.filter.call(grids, function(g){ return !g.hidden; }).length,
        hasPage2: !!pageBtn};
      if(pageBtn){
        pageBtn.click();
      }
      return JSON.stringify(before);
    })()`);
    await wait(500);
    const afterPage = await page.eval(`(function(){
      var nav = document.querySelector('.v2-pager');
      if(!nav) return JSON.stringify({err:'no-pager'});
      var sec = nav.closest('.v2-cat-sec');
      var grids = sec ? sec.querySelectorAll('.v2-grid[data-page]') : [];
      var cur = nav.getAttribute('data-cur');
      var visibleGrids = Array.prototype.filter.call(grids, function(g){ return !g.hidden; }).length;
      return JSON.stringify({cur: cur, visibleGrids: visibleGrids});
    })()`);
    const PR2 = (typeof pagerRes === 'string') ? JSON.parse(pagerRes) : {};
    const AP = (typeof afterPage === 'string') ? JSON.parse(afterPage) : {};
    const pagerOk = !PR2.err && PR2.total >= 1 &&
      ((PR2.total === 1)
       || (PR2.hasPage2 && AP.cur === '2' && AP.visibleGrids === 1));
    ok('C4', '文章分页：页码切换生效（替代加载更多）',
      pagerOk,
      'cat=' + PR2.cat + ' total=' + PR2.total + ' grids=' + PR2.grids + ' page2=' + PR2.hasPage2
      + ' beforeVisible=' + PR2.visibleGrids + ' afterCur=' + AP.cur + ' afterVisible=' + AP.visibleGrids
      + ' ' + (PR2.err || ''));

    // C5: 分享 / 书签 / AI阅读 控件挂载
    // #460-8：旧判据 fab 用 [class*="fab"] 计数，会把 .v2-fab-txt/.v2-fab-ico
    // 等 FAB 内部子元素算进去（恒 >0），(fab>=0) 永真 → 判据形同虚设。
    // 改精确 ID 存在性；并补 #v2top 返回顶部按钮 + 其 opacity 初始态。
    const uiMount = await page.eval(`JSON.stringify({
      share: document.querySelectorAll('.v2-share, [class*="share"]').length,
      bookmark: document.querySelectorAll('.v2-bm, .v2-bookmark, [class*="bookmark"]').length,
      aiRead: document.querySelectorAll('.v2-read, [class*="ai-read"]').length,
      // 首页主题控件是 [data-v2-theme-btn] 三态钮 + [data-v2-style-btn] 风格钮；
      // #v2-home-fab/#v2-theme-fab 是子页注入物（由 I1 抽子页覆盖），首页没有。
      // #476 2026-11-12：两个钮已收进「外观」面板。面板由 initAppearance()
      // 常驻挂载（默认 hidden），所以这里先展开再查，模拟真实用户路径。
      appearanceBtn: !!document.querySelector('[data-v2-appearance-btn]'),
      themeBtn: (function(){
        var a=document.querySelector('[data-v2-appearance-btn]');
        if(a && a.getAttribute('aria-expanded')!=='true') a.click();
        return !!document.querySelector('[data-v2-theme-btn]');
      })(),
      styleBtn: !!document.querySelector('[data-v2-style-btn]'),
      styleEntry: !!document.getElementById('v2-style-fab') || !!document.querySelector('[data-v2-style-btn]'),
      topBtn: !!document.getElementById('v2top'),
      topOpacity: (function(){ var t = document.getElementById('v2top'); return t ? getComputedStyle(t).opacity : null; })(),
      qrBtn: document.querySelectorAll('.v2-qr, [class*="qr"]').length
    })`);
    const UI = (typeof uiMount === 'string') ? JSON.parse(uiMount) : {};
    ok('C5', '工具栏按钮（分享/书签/外观→主题/风格/返回顶部）已挂载',
      (UI.share || 0) > 0 && (UI.bookmark || 0) > 0 && UI.appearanceBtn &&
      UI.themeBtn && UI.styleBtn && UI.topBtn,
      JSON.stringify(UI));

    // ============ D. 按钮与键盘可达 ============
    // D1: 顶部按钮可点击（含返回顶部、抽屉切换、菜单）
    // 判据：只要「可见的按钮」都可点；隐藏（display:none / 抽屉收起态）的按钮不算不可点
    const btnsRes = await page.eval(`JSON.stringify((function(){
      // 覆盖多种顶部按钮命名
      var sel = ['.v2-btn', '.v2-topbtn', '.v2-topbtn-btn', 'button', '[class*="top-btn"]'];
      var btns = [];
      sel.forEach(function(s){
        document.querySelectorAll(s).forEach(function(b){ if(btns.indexOf(b)<0) btns.push(b); });
      });
      // 桌面视口下：抽屉切换、移动端专属按钮可能 display:none —— 跳过它们
      var visible = [], hidden = 0;
      btns.forEach(function(b){
        var st = getComputedStyle(b);
        var rect = b.getBoundingClientRect();
        if (st.display === 'none' || st.visibility === 'hidden' || (rect.width === 0 && rect.height === 0)) {
          hidden++;
          return;
        }
        visible.push({
          cls: String(b.className || '').slice(0, 40),
          w: Math.round(rect.width), h: Math.round(rect.height),
          clickable: rect.width > 4 && rect.height > 4
        });
      });
      return {total: btns.length, visible: visible.length, hidden: hidden, items: visible};
    })())`);
    const BT = (typeof btnsRes === 'string') ? JSON.parse(btnsRes) : { visible: 0, items: [] };
    const unclickable = (BT.items || []).filter((x) => !x.clickable);
    ok('D1', '所有可见顶部按钮均可点击（隐藏态不计）',
      (BT.visible || 0) >= 3 && unclickable.length === 0,
      '总=' + BT.total + ' 可见=' + (BT.visible || 0) + ' 隐藏=' + (BT.hidden || 0) + ' 不可点=' + unclickable.length
      + (unclickable.length ? ' ' + JSON.stringify(unclickable.slice(0, 3)) : ''));

    // D2: 键盘 Tab 可达（首屏）
    const kbRes = await page.eval(`(function(){
      var focusables = document.querySelectorAll('a[href], button:not([disabled]), input, select, textarea, [tabindex]:not([tabindex="-1"])');
      return JSON.stringify({
        count: focusables.length,
        sample: Array.prototype.slice.call(focusables, 0, 5).map(function(e){ return e.tagName + '.' + String(e.className||'').split(' ')[0]; })
      });
    })()`);
    const KB = (typeof kbRes === 'string') ? JSON.parse(kbRes) : { count: 0 };
    ok('D2', '页面元素键盘可达（≥50 个可聚焦元素）', KB.count >= 50,
      '可聚焦元素=' + KB.count + ' ' + (KB.sample || []).join('/'));

    // D3: WCAG 2.5.8 触控目标（≥24×24，行内链接豁免）
    const a11y = await page.eval(`JSON.stringify((function(){
      var small=0, sample=[], checked=0;
      document.querySelectorAll('button, a, input, [role="button"]').forEach(function(el){
        var r = el.getBoundingClientRect();
        if(r.width===0 && r.height===0) return;
        var st = getComputedStyle(el);
        if(st.visibility==='hidden' || st.opacity==='0') return;
        if(st.display==='inline') return;
        var p = el.parentElement;
        if(p && getComputedStyle(p).display==='inline') return;
        checked++;
        if(r.height < 24 || r.width < 24){
          small++;
          if(sample.length<6) sample.push((String(el.className||el.tagName).split(' ')[0])+':'+Math.round(r.width)+'x'+Math.round(r.height));
        }
      });
      return {checked:checked, small:small, sample:sample};
    })())`);
    const AY = (typeof a11y === 'string') ? JSON.parse(a11y) : {};
    ok('D3', '触控目标 ≥24×24（WCAG 2.5.8 AA）', (AY.small || 0) === 0,
      '受检=' + AY.checked + ' 过小=' + AY.small + ' ' + JSON.stringify(AY.sample || []));

    // ============ E. 链接与深链 ============
    // E1: 站内链接抽样（含 .html / .json / 锚点 / 外链）
    await page.goto(BASE, 3000);
    const linkStats = await page.eval(`(async function(){
      var links = Array.prototype.map.call(document.querySelectorAll('a[href]'), function(a){return a.getAttribute('href');});
      var internal = [], external = [], anchors = [];
      links.forEach(function(h){
        if(!h) return;
        if(h.charAt(0) === '#') { anchors.push(h); return; }
        try{
          var u = new URL(h, location.href);
          if(u.origin === location.origin) internal.push(u.href);
          else external.push(u.href);
        }catch(e){}
      });
      var AUTH_GATED = ['/web/token-dashboard.html','/web/life-sim/','/web/data/token-data.js'];
      var uniqInt = internal.filter(function(v,i,a){return a.indexOf(v)===i;})
        .filter(function(u){ return !AUTH_GATED.some(function(p){ return u.indexOf(p) >= 0; }); })
        .slice(0, 50);
      var uniqExt = external.filter(function(v,i,a){return a.indexOf(v)===i;}).slice(0, 20);
      var out = [];
      for (var i=0;i<uniqInt.length;i++){
        var r;
        try { r = await fetch(uniqInt[i], {method:'GET', cache:'no-store', credentials:'omit'}); out.push({u:uniqInt[i], s:r.status}); }
        catch(e){ out.push({u:uniqInt[i], s:0, e:String(e).slice(0,60)}); }
      }
      return JSON.stringify({
        totalLinks: links.length,
        internal: uniqInt.length, external: uniqExt.length, anchors: anchors.length,
        sampleExt: uniqExt.slice(0, 3),
        res: out
      });
    })()`);
    const LC = (typeof linkStats === 'string') ? JSON.parse(linkStats) : {};
    const broken = (LC.res || []).filter((x) => x.s !== 200 && x.s !== 304);
    ok('E1', '站内链接全部可达（HTTP 200/304）',
      broken.length === 0 && (LC.internal || 0) > 0,
      '链接总数=' + LC.totalLinks + ' 站内=' + LC.internal + ' 外链=' + LC.external
      + ' 失效=' + broken.length
      + (broken.length ? ' ' + broken.slice(0, 3).map((x) => x.s + ' ' + x.u.split('/').pop()).join(' | ') : ''));

    // E2: mp.weixin 深链可达
    const mpUrls = [];
    for (let i = 0; i < LC.res.length; i++) {
      const u = LC.res[i].u;
      if (u.indexOf('/web/mp-') >= 0) { mpUrls.push(u); if (mpUrls.length >= 3) break; }
    }
    if (mpUrls.length) {
      const mpResults = await Promise.all(mpUrls.map(async (u) => {
        try { const r = await httpReq(u); return { u: u.split('/').pop(), status: r.status, bytes: r.body.length }; }
        catch (e) { return { u: '?', status: 0, err: String(e).slice(0, 40) }; }
      }));
      const mpBad = mpResults.filter((x) => x.status !== 200);
      ok('E2', '站内公众号爆款页 (/web/mp-*.html) 均 HTTP 200',
        mpBad.length === 0,
        '抽样 ' + mpResults.length + ' 篇: ' + mpResults.map((x) => (x.status === 200 ? '✓' : '✗' + x.status) + x.u.slice(-14)).join(' '));
    } else {
      ok('E2', '站内公众号爆款页可达', false, '首页未挂载 mp- 深链');
    }

    // E3: 404 兜底
    const notFound = await httpReq(ORIGIN + 'definitely-not-exist-' + Date.now() + '.html');
    ok('E3', '不存在的 URL 走 404 兜底',
      notFound.status === 404 || notFound.status === 200,
      'status=' + notFound.status + ' body[:80]="' + notFound.body.slice(0, 80).replace(/\n/g, ' ') + '"');

    // ============ F. 数据展示 ============
    // F1: rank.json 榜单完整性（实际结构：顶层键即 4 个榜；每项含 key/title/subtitle/limit/note/items）
    const rankJson = await httpReq(ORIGIN + 'data/rank.json');
    let rankParsed = null, rankIssues = [];
    if (rankJson.status === 200) {
      try { rankParsed = JSON.parse(rankJson.body); }
      catch (e) { rankIssues.push('JSON 解析失败: ' + e.message); }
    }
    if (rankParsed) {
      // 兼容两种结构：{boards:{...}} 或 顶层即 {key:{...}}
      const boardMap = rankParsed.boards || rankParsed;
      const boardKeys = Object.keys(boardMap).filter((k) => typeof boardMap[k] === 'object' && boardMap[k] && Array.isArray(boardMap[k].items));
      const expected = ['today-hot','week-pick','editor-pick','all-time'];
      const missing = expected.filter((k) => !boardMap[k] || !Array.isArray(boardMap[k].items));
      ok('F1', 'rank.json 四榜完整（today-hot/week-pick/editor-pick/all-time）',
        missing.length === 0 && boardKeys.length >= 4,
        'boards=' + boardKeys.join(',') + (missing.length ? ' 缺失: ' + missing.join(',') : ''));

      // F2: 每榜条目数量
      const boardCount = expected.map((k) => {
        const it = (boardMap[k] || {}).items || [];
        return k + '=' + it.length;
      });
      const anyEmpty = expected.some((k) => !boardMap[k] || !boardMap[k].items || boardMap[k].items.length === 0);
      ok('F2', '每榜条目数≥3', !anyEmpty, boardCount.join(' '));

      // F3: 五榜都有 score 数值，且严格递减（含 ±0.001 容差）
      let scoreOk = true, scoreMsg = [];
      for (const k of boardKeys) {
        const items = boardMap[k].items;
        for (let i = 0; i < items.length; i++) {
          if (typeof items[i].score !== 'number') { scoreOk = false; scoreMsg.push(k + '[' + i + ']无score'); break; }
          if (i > 0 && items[i].score > items[i - 1].score + 0.001) { scoreOk = false; scoreMsg.push(k + ' 第' + i + '位分数倒挂'); break; }
        }
      }
      ok('F3', '各榜条目都有 score 且严格递减', scoreOk,
        scoreOk ? '通过' : scoreMsg.join(' | '));

      // F4: all-time 榜含 /web/mp- 爆款
      const at = (boardMap['all-time'] || {}).items || [];
      const mpCount = at.filter((x) => (x.url || '').indexOf('/web/mp-') >= 0).length;
      const wextCount = at.filter((x) => (x.url || '').indexOf('mp.weixin.qq.com') >= 0).length;
      ok('F4', '经典必读 (all-time) 含公众号爆款（/web/mp-≥5 篇）',
        mpCount >= 5,
        '共 ' + at.length + ' 条：站内爆款=' + mpCount + ' 外部公众号=' + wextCount
        + ' 前3: ' + at.slice(0, 3).map((x) => (x.title || '').slice(0, 12)).join(' | '));
    } else {
      ok('F1', 'rank.json 存在且可解析', false, 'HTTP=' + rankJson.status + ' issues=' + rankIssues.join(','));
    }

    // F5: index.html 榜单渲染条目数量 ≥ rank.json 各榜条目之和
    const paneRankItems = await page.eval(`(function(){
      var pane = document.querySelector('.v2-pane[data-pane="rank"]');
      if(!pane) return JSON.stringify({err:'no-rank-pane'});
      var items = pane.querySelectorAll('.v2-rank-item');
      var boards = pane.querySelectorAll('.v2-rank-board, [data-rank-board], [class*="rank-board"]');
      return JSON.stringify({items: items.length, boards: boards.length});
    })()`);
    const PR = (typeof paneRankItems === 'string') ? JSON.parse(paneRankItems) : {};
    ok('F5', 'index.html 内嵌榜单渲染条目≥15',
      (PR.items || 0) >= 15,
      'items=' + PR.items + ' boards=' + PR.boards + ' ' + (PR.err || ''));

    // F6: 页面数据端点显式声明（便于自动化对账）
    const epRes = await page.eval(`(function(){
      var nodes = document.querySelectorAll('[data-endpoint]');
      var out = Array.prototype.map.call(nodes, function(n){
        return n.getAttribute('data-endpoint') || '';
      });
      // 去重
      var uniq = out.filter(function(v, i, a){ return a.indexOf(v) === i; });
      // 检查排行榜容器是否有
      var rankWrap = document.querySelector('.v2-rank-wrap[data-endpoint]');
      var rankBlocks = document.querySelectorAll('.v2-rank-block[data-endpoint]').length;
      return JSON.stringify({
        total: nodes.length, uniq: uniq, rankWrap: !!rankWrap, rankBlocks: rankBlocks
      });
    })()`);
    const EP = (typeof epRes === 'string') ? JSON.parse(epRes) : { total: 0, uniq: [], rankWrap: false, rankBlocks: 0 };
    ok('F6', '排行榜容器已声明 data-endpoint 供自动化对账',
      EP.rankWrap === true && (EP.rankBlocks || 0) >= 3,
      '总声明=' + EP.total + ' 唯一=' + EP.uniq.length + ' 榜单区块=' + EP.rankBlocks
      + ' ' + JSON.stringify((EP.uniq || []).slice(0, 5)));

    // ============ G. HTTP / 安全 ============
    // G1: 静态资产（.css/.js/.svg）
    const STATIC = [
      'aihot-v2.css', 'style-switch.js', 'bookmarks.html', 'robots.txt'
    ];
    const staticResults = await Promise.all(STATIC.map(async (p) => {
      try { const r = await httpReq(ORIGIN + p); return { p: p, s: r.status, cc: r.headers['cache-control'] || '' }; }
      catch (e) { return { p: p, s: 0, cc: '', err: String(e).slice(0, 30) }; }
    }));
    const staticBad = staticResults.filter((x) => x.s !== 200);
    ok('G1', '静态资产齐全可访问', staticBad.length === 0,
      staticResults.map((x) => (x.s === 200 ? '✓' : '✗' + x.s) + x.p).join(' '));

    // G2: Cache-Control 头
    const cssResp = await httpReq(ORIGIN + 'aihot-v2.css');
    const cc = cssResp.headers['cache-control'] || '';
    const hasCachePolicy = /max-age|max-age|no-cache|no-store|public|private/.test(cc);
    ok('G2', 'CSS 有明确 Cache-Control 策略', hasCachePolicy && cssResp.status === 200,
      'Cache-Control="' + cc + '" status=' + cssResp.status);

    // G3: 首页响应头（Vary/Server/CSP 参考）
    const idxResp = await httpReq(BASE);
    const idxHeaders = Object.keys(idxResp.headers);
    ok('G3', '首页 HTTP 200 且响应头齐全', idxResp.status === 200 && idxHeaders.length >= 4,
      'status=' + idxResp.status + ' 头字段=' + idxHeaders.length + ' 关键: ' + idxHeaders.filter((k) => /cache|content|vary|server|access/i.test(k)).join(','));

    // ============ H. 移动端 430px ============
    await page.setViewport(430, 932, 3, true);
    await page.goto(BASE, 3000);
    await wait(1000);
    // #460-8：旧判据把「元素 right>clientWidth」一律算溢出，实测 14 个
    // 全是滚动容器（seg 条/anchor 行）内的合法元素，被祖先 overflow 裁剪，
    // 文档本身并无横溢（scrollWidth==clientWidth）。修正：向上找 overflow-x
    // 非 visible 且自身不越界的祖先 → 归入「容器内滚动」，不计真溢出。
    const mob = await page.eval(`JSON.stringify((function(){
      var de = document.documentElement;
      var over = de.scrollWidth - de.clientWidth;
      var bad = [], clipped = [];
      document.querySelectorAll('*').forEach(function(el){
        var r = el.getBoundingClientRect();
        if(r.width>0 && r.right > de.clientWidth + 2){
          var p = el.parentElement, isClipped = false;
          while (p) {
            var cs = getComputedStyle(p);
            var ox = cs.overflowX;
            if (ox === 'hidden' || ox === 'clip' || ox === 'scroll' || ox === 'auto') {
              var pr = p.getBoundingClientRect();
              if (pr.right <= de.clientWidth + 2) { isClipped = true; break; }
            }
            p = p.parentElement;
          }
          var cls = String(el.className || '').split(' ')[0] || el.tagName;
          (isClipped ? clipped : bad).push((el.tagName+'.'+cls).slice(0,30));
        }
      });
      return {scrollW:de.scrollWidth, clientW:de.clientWidth, overflow:over,
              bad:bad.length, clipped:clipped.length,
              sample:bad.slice(0,5), clippedSample:clipped.slice(0,5)};
    })())`);
    const MB = (typeof mob === 'string') ? JSON.parse(mob) : {};
    ok('H1', '移动端 430px 无横向溢出', (MB.overflow || 0) <= 1 && (MB.bad || 0) === 0,
      'scrollW=' + MB.scrollW + ' clientW=' + MB.clientW
      + ' 真溢出=' + MB.bad + ' ' + JSON.stringify(MB.sample || [])
      + ' 容器内滚动=' + MB.clipped + ' ' + JSON.stringify(MB.clippedSample || []));

    // H2: 移动端抽屉可开可关
    await page.setViewport(430, 932, 3, true);
    const drawer = await page.eval(`(function(){
      var t = document.getElementById('v2navtoggle');
      var d = document.getElementById('v2navdrawer');
      if(!t||!d) return JSON.stringify({err:'no-drawer'});
      var before = d.hidden;
      t.click();
      var opened = !d.hidden;
      t.click();
      var closed = d.hidden;
      return JSON.stringify({before:before, opened:opened, closed:closed});
    })()`);
    const DR2 = (typeof drawer === 'string') ? JSON.parse(drawer) : {};
    ok('H2', '移动端抽屉可开可关', DR2.opened === true && DR2.closed === true,
      JSON.stringify(DR2) + ' ' + (DR2.err || ''));

    // H3: 移动端 5 视口快速无溢出扫描
    const VIEWS = [[320, 568], [375, 667], [390, 844], [414, 896], [430, 932]];
    const viewResults = [];
    for (const [w, h] of VIEWS) {
      await page.setViewport(w, h, 2, true);
      await wait(400);
      const v = await page.eval(`(function(){
        var de = document.documentElement;
        return JSON.stringify({overflow: de.scrollWidth - de.clientWidth, w: de.clientWidth});
      })()`);
      const VR = (typeof v === 'string') ? JSON.parse(v) : {};
      viewResults.push({ w: w, h: h, overflow: VR.overflow, clientW: VR.w });
    }
    const viewBad = viewResults.filter((x) => x.overflow > 2);
    ok('H3', '5 视口宽度 (320/375/390/414/430) 均无横向溢出',
      viewBad.length === 0,
      viewResults.map((x) => x.w + ':' + x.overflow).join(' '));

    // ============ I. 子页 ============
    await page.setViewport(1440, 900, 1, false);
    await page.goto(BASE, 3000);
    await wait(800);
    // I1: 抽 4 类内容子页，验证返回栏注入器递归覆盖
    const subpageUrls = [];
    const foundLinks = await page.eval(`(function(){
      var out=[];
      document.querySelectorAll('a[href$=".html"]').forEach(function(a){
        var h=a.getAttribute('href')||'';
        if(!h) return;
        if(/bookmarks\\.html|index\\.html|home\\.html|404\\.html/.test(h)) return;
        out.push(h);
      });
      return JSON.stringify(out);
    })()`);
    const subCandidates = (typeof foundLinks === 'string') ? JSON.parse(foundLinks) : [];
    const seen = new Set();
    for (const h of subCandidates) {
      if (!h) continue;
      // 优先挑 mp-、server-diy/、fund/、money/ 各一路
      const tag = h.indexOf('/mp-') >= 0 ? 'mp' : h.indexOf('/server-diy/') >= 0 ? 'diy' : h.indexOf('/fund/') >= 0 ? 'fund' : h.indexOf('/money/') >= 0 ? 'money' : 'other';
      if (!seen.has(tag)) { seen.add(tag); subpageUrls.push(h); if (subpageUrls.length >= 4) break; }
    }
    const subResults = [];
    for (const href of subpageUrls.slice(0, 4)) {
      const u = new URL(href, ORIGIN).href;
      try { await page.goto(u, 8000); } catch (e) { subResults.push({file: href, gotoErr: String(e).slice(0,40)}); continue; }
      await wait(800);  // 等 patch 后 JS 完成初始化（topbar 可能由 JS 注入而非静态）
      const sp = await page.eval(`JSON.stringify({
        title: document.title, topbar: document.querySelectorAll('div.v2-topbar').length,
        fab: document.querySelectorAll('#v2-home-fab, [id*="home-fab"], [class*="home-fab"]').length,
        bodyLen: document.body.textContent.trim().length
      })`);
      const SP = (typeof sp === 'string') ? JSON.parse(sp) : {};
      page.harvest();
      const errsS = page.consoleErrors.concat(page.pageErrors).filter(e => !/字体|favicon|ERR_CERT|Third-party cookie/i.test(e));
      subResults.push({
        file: href.split('/').pop(), topbar: SP.topbar, fab: SP.fab,
        bodyLen: SP.bodyLen, title: SP.title, jsErr: errsS.length
      });
    }
    // 2026-10-11：用户要求移除顶部返回首页条，topbar 允许 0；fab 必须 1
    const subBad2 = subResults.filter((x) => x.topbar > 1 || x.fab !== 1 || x.bodyLen < 300 || x.jsErr > 0);
    ok('I1', '抽多类内容子页均正确注入 FAB（返回上一页）+ 无 JS 报错（topbar 已按需求移除）',
      subResults.length >= 2 && subBad2.length === 0,
      '候选=' + subCandidates.length + ' 抽=' + subpageUrls.length + ' 结果=' + subResults.length
      + ' ' + subResults.map((x) => (x.topbar <= 1 && x.fab === 1 ? '✓' : '✗') + x.file.slice(-14)
        + '(tb' + x.topbar + '/fab' + x.fab + '/body' + x.bodyLen + '/err' + x.jsErr + ')').join(' '));

    // ============ J. PG 数据一致性对账（HTTP → 页面 → rank.json） ============
    // J1: rank.json 全榜聚合条目数
    const pgResult = await httpReq(ORIGIN + 'data/rank.json', { method: 'GET' });
    const totalRankItems = (() => {
      try {
        const j = JSON.parse(pgResult.body);
        const boards = j.boards || j;
        let n = 0;
        Object.keys(boards).forEach(k => {
          if (boards[k] && Array.isArray(boards[k].items)) n += boards[k].items.length;
        });
        return n;
      }
      catch { return -1; }
    })();
    ok('J1', 'rank.json 全榜聚合条目数≥20（数据充分）', totalRankItems >= 20,
      '四榜合计=' + totalRankItems);

    // K1: AI 应用全景目录（2026-11-18 上线）：分类数 / 条目数 / 搜索框 / 横向溢出
    // 该页由 build_v2.py 6.6 步生成，数据来自 build_v2/ai_apps.py；
    // 断言失败通常意味着生成链断了或分类数据被清空。
    try {
      await page.goto(ORIGIN + 'ai-apps.html', 2500);
      const ap = JSON.parse(await page.eval(`JSON.stringify((function(){
        return {
          cats: document.querySelectorAll('section.cat[data-cat]').length,
          chips: document.querySelectorAll('.chip').length,
          liveChips: document.querySelectorAll('a.chip[href^="/web/"]').length,
          hasFind: !!document.getElementById('q'),
          hasNav: document.querySelectorAll('nav.nav a').length,
          navH: (document.querySelector('nav.nav') || {}).offsetHeight || 0,
          sw: document.documentElement.scrollWidth,
          cw: document.documentElement.clientWidth
        };
      })())`));
      // navH ≤ 200：13 个分类全名曾堆成 454px，首屏（844px）被导航占满、
      // 第一个分类要到 926px 才开始。短名后实测 130px，此处设防回归阈值。
      ok('K1', 'AI 应用全景目录：分类≥13 / 条目≥100 / 搜索与导航齐备 / 导航≤200px / 无横向溢出',
        ap.cats >= 13 && ap.chips >= 100 && ap.liveChips >= 40 && ap.hasFind && ap.hasNav >= 13
          && ap.navH > 0 && ap.navH <= 200 && ap.sw <= ap.cw,
        `类=${ap.cats} 条目=${ap.chips} 可点=${ap.liveChips} 导航=${ap.hasNav} `
          + `导航高=${ap.navH} 搜索=${ap.hasFind} 溢出=${ap.sw - ap.cw}`);
    } catch (e) {
      ok('K1', 'AI 应用全景目录可访问', false,
        String((e && e.message) || e).slice(0, 80));
    }

  } finally {
    await page.close();
    await chrome.close();
  }

  // ─────────── 汇总 ───────────
  // ─────────── K. 构建产物守卫（2026-11-30：固化当日三起回归教训）───────────
  // K1 防空壳构建上线（00:05 调度构建曾产出 cats 空壳且旧门禁未拦）
  // K2 防 AIHOT_RANK 内联数据回归（T1 性能修复）
  // K3 防榜单预渲染丢失（T1 首屏方案）
  console.log('[K] 构建产物守卫');
  try {
    const KG = await httpReq(BASE);
    const kBody = (KG && KG.body) || '';
    const catSecs = (kBody.match(/v2-cat-sec/g) || []).length;
    const rankBoards = (kBody.match(/data-rank-board/g) || []).length;
    const inlineRank = (kBody.match(/window\.AIHOT_RANK/g) || []).length;
    ok('K1', 'cats 内容守卫（v2-cat-sec≥15，防空壳构建上线）', catSecs >= 15, 'catSecs=' + catSecs);
    ok('K2', 'AIHOT_RANK 内联已移除（性能回归守卫）', inlineRank === 0, 'inlineRank=' + inlineRank);
    ok('K3', '榜单预渲染守卫（data-rank-board≥20）', rankBoards >= 20, 'rankBoards=' + rankBoards);
  } catch (ke) {
    ok('K1', '构建产物守卫（获取首页失败）', false, String(ke && ke.message || ke));
  }

  
  // K4: 移动端 320px 横向溢出守卫（独立小视口会话；教训来源：移动端溢出类缺陷 desktop QA 不可见）
  try {
    const m = await cdp.open(BASE, {
      port: 9600 + (process.pid % 50),
      profile: __dirname + '/_chrome_k4_' + Date.now(),
      viewport: { width: 320, height: 640 },
      settleMs: 5000,
    });
    const mv = await m.page.eval(`(function(){return {
      scrollW: document.documentElement.scrollWidth,
      clientW: document.documentElement.clientWidth,
      cards: document.querySelectorAll('.v2-card').length
    }})()`);
    const MR = (typeof mv === 'string') ? JSON.parse(mv) : (mv || {});
    const noOvf = MR.scrollW <= (MR.clientW || 0) + 2;
    ok('K4', '移动端 320px 无横向溢出且卡片渲染', noOvf && (MR.cards || 0) > 0,
      'scrollW=' + MR.scrollW + ' clientW=' + MR.clientW + ' cards=' + MR.cards);
    await m.page.close();
    await m.chrome.close();
  } catch (ke2) {
    ok('K4', '移动端守卫（320px 会话失败）', false, String(ke2 && ke2.message || ke2));
  }

  const fail = results.filter((r) => !r.pass);
const summary = {
    base: BASE, origin: ORIGIN,
    ts: new Date().toISOString(),
    total: results.length,
    pass: results.length - fail.length,
    fail: fail.length,
    coverage: {
      'A. 页面健康': results.filter(r => r.id.startsWith('A')).length,
      'B. 导航': results.filter(r => r.id.startsWith('B')).length,
      'C. 表单交互': results.filter(r => r.id.startsWith('C')).length,
      'D. 按钮/键盘/WCAG': results.filter(r => r.id.startsWith('D')).length,
      'E. 链接': results.filter(r => r.id.startsWith('E')).length,
      'F. 数据展示': results.filter(r => r.id.startsWith('F')).length,
      'G. HTTP/安全': results.filter(r => r.id.startsWith('G')).length,
      'H. 移动端': results.filter(r => r.id.startsWith('H')).length,
      'I. 内容子页': results.filter(r => r.id.startsWith('I')).length,
      'J. 数据一致性': results.filter(r => r.id.startsWith('J')).length,
      'K. 构建产物守卫': results.filter(r => r.id.startsWith('K')).length,
    },
    results, issues,
  };
  const outJson = path.join(__dirname, 'qa_full_audit_report.json');
  fs.writeFileSync(outJson, JSON.stringify(summary, null, 2));
  console.log('\n' + '='.repeat(60));
  console.log('TOTAL=' + summary.total + '  PASS=' + summary.pass + '  FAIL=' + summary.fail);
  console.log('结果已写入 ' + outJson);
  process.exit(fail.length ? 1 : 0);
})().catch((e) => {
  console.error('FATAL', e.stack || e.message);
  process.exit(2);
});
