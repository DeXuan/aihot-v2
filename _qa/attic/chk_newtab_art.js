// chk_newtab_art.js — 定位文章页宽屏为什么点推荐链接不开新标签
const cdp = (() => {
  const c = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const x of c) { try { return require(x); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const P = '/web/mp-20261014-d11-complete-guide.html';

(async () => {
  let t = null;
  try {
    t = await cdp.open(ORIGIN + P, {
      port: 9990, profile: '/tmp/_nta_' + Date.now(),
      viewport: { width: 1360, height: 850, dsf: 1 }, settleMs: 2500,
    });
    const page = t.page;
    await page.goto(ORIGIN + P, 3500);
    await new Promise(r => setTimeout(r, 2000));
    const info = await page.eval(`(function(){
      var o = {
        innerWidth: window.innerWidth,
        newtabInited: !!window.__v2NewTabInited,
        newTabBound: !!window.__v2NewTabBound,
        scripts: []
      };
      var ss = document.querySelectorAll('script');
      for (var i = 0; i < ss.length; i++) {
        var txt = ss[i].textContent || '';
        if (txt.indexOf('v2newtab') >= 0) o.scripts.push({ i: i, hasVarT: txt.indexOf('var t=ev.target') >= 0, head: txt.slice(txt.indexOf('v2newtab'), txt.indexOf('v2newtab') + 80) });
      }
      // 找推荐链接
      var as = document.querySelectorAll('a[href^="/web/mp-"]');
      var vis = [];
      for (var j = 0; j < as.length && vis.length < 3; j++) {
        var r = as[j].getBoundingClientRect();
        if (r.width > 4 && r.height > 4) vis.push({ href: as[j].getAttribute('href'), x: Math.round(r.x + r.width/2), y: Math.round(r.y + r.height/2), vis: getComputedStyle(as[j]).visibility, disp: getComputedStyle(as[j]).display });
      }
      o.visibleLinks = vis;
      return o;
    })()`);
    console.log(JSON.stringify(info, null, 2));
  } catch (e) { console.log('ERR:', String(e && e.stack || e).slice(0, 300)); }
  finally { if (t && t.chrome) { try { t.chrome.close(); } catch (e) {} } }
})();