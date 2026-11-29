// chk_newtab_vis.js — 诊断宽屏首页可见文章链接的分布与坐标
const cdp = (() => {
  const c = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const x of c) { try { return require(x); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const HOME = ORIGIN + '/web/index.html';

(async () => {
  let t = null;
  try {
    t = await cdp.open(HOME, {
      port: 9971, profile: '/tmp/_ntv_' + Date.now(),
      viewport: { width: 1360, height: 850, dsf: 1 }, settleMs: 2000,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    await page.goto(HOME, 3500);
    await new Promise(r => setTimeout(r, 2000));

    const diag = await page.eval(`(function(){
      var out = { total: 0, visible: 0, samples: [] };
      var as = document.querySelectorAll('a[href^="/web/mp-"]');
      for (var i = 0; i < as.length; i++) {
        var h = as[i].getAttribute('href') || '';
        if (!/\\.html(\\?|#|$)/.test(h)) continue;
        out.total++;
        var r = as[i].getBoundingClientRect();
        if (r.width > 4 && r.height > 4) {
          out.visible++;
          if (out.samples.length < 5) out.samples.push({ href: h, x: Math.round(r.x + r.width/2), y: Math.round(r.y + r.height/2), w: Math.round(r.width), h: Math.round(r.height) });
        }
      }
      var pane = document.querySelector('.v2-pane:not([hidden])') || document.querySelector('[data-pane]:not([hidden])');
      out.activePane = pane ? (pane.id || pane.getAttribute('data-pane') || ('cls:' + (pane.className||'').toString().slice(0,40))) : null;
      out.hiddenPaneCount = document.querySelectorAll('.v2-pane[hidden]').length;
      var stage = document.querySelector('.v2-grid-stage');
      out.stageKids = stage ? stage.children.length : -1;
      out.stageBox = stage ? { w: Math.round(stage.getBoundingClientRect().width), h: Math.round(stage.getBoundingClientRect().height) } : null;
      out.docH = document.documentElement.scrollHeight;
      out.winH = window.innerHeight;
      return out;
    })()`);
    console.log(JSON.stringify(diag, null, 2));
  } catch (e) { console.log('ERR:', String(e && e.stack || e).slice(0, 300)); }
  finally { if (t && t.chrome) { try { t.chrome.close(); } catch (e) {} } }
})();