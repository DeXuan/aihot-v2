// chk_newtab_diag.js — 诊断真实点击为什么没触发委托
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const HOME = ORIGIN + '/web/index.html';

(async () => {
  let t = null;
  try {
    t = await cdp.open(HOME, {
      port: 9970, profile: '/tmp/_ntd_' + Date.now(),
      viewport: { width: 1360, height: 850, dsf: 1 }, settleMs: 1800,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    await page.goto(HOME, 3000);
    await new Promise(r => setTimeout(r, 1500));

    // 第 1 次定位
    const pos1 = await page.eval(`(function(){
      var as = document.querySelectorAll('a[href^="/web/mp-"]');
      var target = null;
      for (var i = 0; i < as.length; i++) {
        var h = as[i].getAttribute('href') || '';
        if (/\\.html(\\?|#|$)/.test(h)) { target = as[i]; break; }
      }
      if (!target) return null;
      target.scrollIntoView({ block: 'center' });
      var r = target.getBoundingClientRect();
      var cx = Math.round(r.x + r.width / 2), cy = Math.round(r.y + r.height / 2);
      var hit = document.elementFromPoint(cx, cy);
      var hitTag = hit ? hit.tagName : null;
      var hitCls = hit ? (hit.className || '').toString().slice(0, 60) : null;
      var hitHref = hit && hit.closest ? (hit.closest('a') || {}).getAttribute ? hit.closest('a').getAttribute('href') : null : null;
      return { cx, cy, w: Math.round(r.width), h: Math.round(r.height), hitTag, hitCls, hitHref, scrollY: window.scrollY };
    })()`);
    console.log('pos1:', JSON.stringify(pos1));
    await new Promise(r => setTimeout(r, 600));

    // 第 2 次：重新取 rect + elementFromPoint（布局可能已变）
    const pos2 = await page.eval(`(function(){
      var as = document.querySelectorAll('a[href^="/web/mp-"]');
      var target = null;
      for (var i = 0; i < as.length; i++) {
        var h = as[i].getAttribute('href') || '';
        if (/\\.html(\\?|#|$)/.test(h)) { target = as[i]; break; }
      }
      if (!target) return null;
      var r = target.getBoundingClientRect();
      var cx = Math.round(r.x + r.width / 2), cy = Math.round(r.y + r.height / 2);
      var hit = document.elementFromPoint(cx, cy);
      var a = hit && hit.closest ? hit.closest('a') : null;
      return { cx, cy, hitTag: hit ? hit.tagName : null, hitCls: hit ? (hit.className||'').toString().slice(0,60) : null, aHref: a ? a.getAttribute('href') : null, aTarget: a ? (a.getAttribute('target')||'(none)') : null, scrollY: window.scrollY };
    })()`);
    console.log('pos2:', JSON.stringify(pos2));
    if (!pos2) { console.log('NO LINK'); process.exit(1); }

    // 真实点击
    const before = (await cdp.httpJson('http://127.0.0.1:9970/json/list')).filter(x => x.type === 'page').length;
    await page.cdp('Input.dispatchMouseEvent', { type: 'mouseMoved', x: pos2.cx, y: pos2.cy });
    await page.cdp('Input.dispatchMouseEvent', { type: 'mousePressed', x: pos2.cx, y: pos2.cy, button: 'left', clickCount: 1 });
    await page.cdp('Input.dispatchMouseEvent', { type: 'mouseReleased', x: pos2.cx, y: pos2.cy, button: 'left', clickCount: 1 });
    await new Promise(r => setTimeout(r, 3500));
    const after = (await cdp.httpJson('http://127.0.0.1:9970/json/list')).filter(x => x.type === 'page').length;

    let state = null;
    try {
      state = await page.eval(`(function(){
        var as = document.querySelectorAll('a[href^="/web/mp-"]');
        for (var i = 0; i < as.length; i++) {
          var h = as[i].getAttribute('href') || '';
          if (/\\.html(\\?|#|$)/.test(h)) return { t: as[i].getAttribute('target') || '(none)', path: location.pathname, title: document.title.slice(0, 30) };
        }
        return { t: '(none)', path: location.pathname, title: document.title.slice(0, 30) };
      })()`);
    } catch (e) { state = { evalErr: String(e).slice(0, 80) }; }

    console.log('pagesBefore=' + before + ' pagesAfter=' + after);
    console.log('state:', JSON.stringify(state));
  } catch (e) {
    console.log('ERR:', String(e && e.stack || e).slice(0, 300));
  } finally {
    if (t && t.chrome) { try { t.chrome.close(); } catch (e) {} }
  }
})();