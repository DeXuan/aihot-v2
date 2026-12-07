// chk_d11_linkage.js — 验证首页「购物-双11专题」入口链路（用 _qa/cdp_util）
// 1. 首页加载后 cat-shopping 是否已 clone（懒加载）
// 2. 点击购物 nav → 点「双11 专题」tab → 卡片是否渲染
// 3. 20 卡片链接逐个请求，排查死链
// 4. topic-d11.html 是否从首页可达
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();

const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const HOST = process.env.AIHOT_HOST || '恭喜发财888.cn';

function httpReq(url) {
  return new Promise((resolve, reject) => {
    const u = new URL(url);
    const http = u.protocol === 'http:' ? require('http') : require('https');
    const opts = { hostname: u.hostname, port: u.port, path: u.pathname + u.search,
      method: 'GET', headers: { Host: 'xn--888-vw3e05fxyzc07e.cn' },
      rejectUnauthorized: false, timeout: 8000 };
    const req = http.request(opts, (res) => {
      resolve({ status: res.statusCode, final: res.headers['location'] || null });
      res.resume();
    });
    req.on('error', (e) => reject(e));
    req.on('timeout', () => { req.destroy(new Error('timeout')); });
    req.end();
  });
}

(async () => {
  const t0 = Date.now();
  let t = null;
  try {
    t = await cdp.open(ORIGIN + '/web/', {
      port: 9887, profile: '/tmp/_d11_' + Date.now(),
      viewport: { width: 430, height: 1000, dsf: 2 },
      settleMs: 2500,
    });
    const page = t.page;

    // 主题预置 + reload
    await page.eval(`(function(){ try{ localStorage.setItem('aihot_theme_v3','dark'); }catch(e){} })()`);
    await page.goto(ORIGIN + '/web/', 2500);

    const init = await page.eval(`(function(){
      var out = { width: innerWidth };
      var shopping = document.getElementById('cat-shopping');
      out.shoppingExists = !!shopping;
      out.shoppingLazy = shopping ? shopping.getAttribute('data-lazy') : null;
      out.shoppingLoaded = shopping ? shopping.getAttribute('data-loaded') : null;
      out.navSubExists = !!document.querySelector('a[href="#shopping-d11"]');
      out.tabExists = !!document.querySelector('button[data-sub="d11"]');
      var sec = document.getElementById('shopping-d11');
      out.secExists = !!sec;
      if (sec) {
        out.secCards = sec.querySelectorAll('.v2-grid .v2-card').length;
        out.secStageKids = sec.querySelector('.v2-grid-stage') ? sec.querySelector('.v2-grid-stage').children.length : -1;
        out.secTemplates = sec.querySelectorAll('template').length;
        out.secVisible = !!(sec.offsetParent !== null || sec.getBoundingClientRect().width > 0);
      }
      out.navBtnExists = !!document.querySelector('a.v2-nav-link[href="#cat-shopping"]');
      return out;
    })()`);
    console.log('[1] INIT:', JSON.stringify(init));

    // 点 nav「购物」→ 等 600ms → 点 tab「双11 专题」
    await page.eval(`(function(){
      var nav = document.querySelector('a.v2-nav-link[href="#cat-shopping"]');
      if (nav) nav.click();
    })()`);
    await new Promise(r => setTimeout(r, 700));
    await page.eval(`(function(){
      var tab = document.querySelector('button[data-sub="d11"]');
      if (tab) tab.click();
      else console.log('NO-TAB');
    })()`);
    await new Promise(r => setTimeout(r, 2000));

    const after = await page.eval(`(function(){
      var out = {};
      var sec = document.getElementById('shopping-d11');
      if (sec) {
        out.secCards = sec.querySelectorAll('.v2-grid .v2-card').length;
        out.secStageKids = sec.querySelector('.v2-grid-stage') ? sec.querySelector('.v2-grid-stage').children.length : -1;
        out.secTemplates = sec.querySelectorAll('template').length;
        out.secVisible = !!(sec.offsetParent !== null || sec.getBoundingClientRect().width > 0);
        out.secDisplay = getComputedStyle(sec).display;
        out.links = Array.prototype.slice.call(sec.querySelectorAll('.v2-title a')).map(function(a){
          return { href: a.getAttribute('href'), text: a.textContent.trim().slice(0, 36) };
        });
      } else { out.secExists = false; }
      var shopping = document.getElementById('cat-shopping');
      if (shopping) out.shoppingLoaded = shopping.getAttribute('data-loaded');
      var sx = document.getElementById('shopping-xianyu');
      out.xianyuVisible = sx ? !!(sx.offsetParent !== null) : null;
      return out;
    })()`);
    console.log('[2] AFTER-CLICK:', JSON.stringify({
      cards: after.secCards, stageKids: after.secStageKids,
      templates: after.secTemplates, visible: after.secVisible,
      display: after.secDisplay, xianyuVisible: after.xianyuVisible,
      shoppingLoaded: after.shoppingLoaded,
    }, null, 1));
    if (after.links) {
      const links = after.links;
      console.log('[3] LINKS(' + links.length + '):');
      // 死链探测：顺序请求，限并发 6
      let bad = 0;
      const q = links.map((l, i) => ({ l, i }));
      for (let i = 0; i < q.length; i += 6) {
        const batch = q.slice(i, i + 6);
        const res = await Promise.all(batch.map(x => httpReq(ORIGIN + x.l.href).catch(e => ({ status: 'ERR:' + e.message }))));
        res.forEach((r, j) => {
          const x = q[i + j];
          const ok = r.status === 200;
          if (!ok) bad++;
          console.log(`   ${ok ? 'OK ' : 'BAD'} ${x.l.href}  [${r.status}]  ${x.l.text}`);
        });
      }
      console.log('[3] 死链数:', bad + ' / ' + links.length);
    }

    // topic-d11 首页入口
    const tEntry = await page.eval(`(function(){
      var links = Array.prototype.slice.call(document.querySelectorAll('a[href*="topic-d11"]'));
      return { topicD11Links: links.length, texts: links.map(function(a){return a.textContent.trim().slice(0,30);}) };
    })()`);
    console.log('[4] TOPIC-D11-ENTRY:', JSON.stringify(tEntry));

    // 直接请求 topic-d11 与全部 20 个 d11 mp 页面（同域都验一遍）
    const all = [ '/web/topic-d11.html' ].concat((after.links || []).map(l => l.href));
    let badAll = 0;
    console.log('[5] 全量可达性（' + all.length + ' 页）:');
    for (let i = 0; i < all.length; i += 6) {
      const batch = all.slice(i, i + 6);
      const res = await Promise.all(batch.map(p => httpReq(ORIGIN + p).catch(e => ({ status: 'ERR:' + e.message }))));
      res.forEach((r, j) => {
        const p = batch[j];
        const ok = r.status === 200;
        if (!ok) { badAll++; console.log(`   BAD ${p} [${r.status}]`); }
        else console.log(`   OK  ${p}`);
      });
    }
    console.log('[5] 不可达数:', badAll + ' / ' + all.length);

    console.log('耗时(s):', ((Date.now() - t0) / 1000).toFixed(1));
  } catch (e) {
    console.error('FATAL:', e.stack || e.message);
  } finally {
    if (t && t.chrome) { try { await t.chrome.close(); } catch (e) {} }
  }
  process.exit(0);
})();