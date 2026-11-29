// chk_newtab_vis3.js — 看 36 个文章链接的具体元素状态与祖先链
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
      port: 9973, profile: '/tmp/_ntv3_' + Date.now(),
      viewport: { width: 1360, height: 850, dsf: 1 }, settleMs: 2000,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    await page.goto(HOME, 3500);
    await new Promise(r => setTimeout(r, 2500));

    const diag = await page.eval(`(function(){
      var out = { links: [] };
      var as = document.querySelectorAll('a[href^="/web/mp-"]');
      for (var i = 0; i < as.length && i < 6; i++) {
        var a = as[i];
        var r = a.getBoundingClientRect();
        var cs = getComputedStyle(a);
        // 祖先链前 4 层
        var anc = [], e = a.parentElement;
        for (var k = 0; e && k < 5; k++, e = e.parentElement) {
          var rc = e.getBoundingClientRect();
          var ecs = getComputedStyle(e);
          anc.push({ tag: e.tagName, cls: (e.className||'').toString().slice(0, 45),
                     disp: ecs.display, vis: ecs.visibility, op: ecs.opacity,
                     w: Math.round(rc.width), h: Math.round(rc.height) });
        }
        out.links.push({
          href: a.getAttribute('href'),
          tag: a.tagName, cls: (a.className||'').toString().slice(0, 50),
          rect: { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height) },
          disp: cs.display, vis: cs.visibility, op: cs.opacity,
          offsetParent: a.offsetParent ? a.offsetParent.tagName : null,
          anc: anc
        });
      }
      return out;
    })()`);
    console.log(JSON.stringify(diag, null, 2));
  } catch (e) { console.log('ERR:', String(e && e.stack || e).slice(0, 300)); }
  finally { if (t && t.chrome) { try { t.chrome.close(); } catch (e) {} } }
})();