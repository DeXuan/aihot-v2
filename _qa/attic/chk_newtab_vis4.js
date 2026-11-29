// chk_newtab_vis4.js — 列出所有 pane 的真实 display 与内容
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
      port: 9974, profile: '/tmp/_ntv4_' + Date.now(),
      viewport: { width: 1360, height: 850, dsf: 1 }, settleMs: 2000,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    await page.goto(HOME, 3500);
    await new Promise(r => setTimeout(r, 2500));

    const diag = await page.eval(`(function(){
      var panes = document.querySelectorAll('.v2-pane');
      var out = { panes: [] };
      for (var i = 0; i < panes.length && i < 16; i++) {
        var p = panes[i];
        var cs = getComputedStyle(p);
        var r = p.getBoundingClientRect();
        var links = p.querySelectorAll('a[href^="/web/mp-"]').length;
        var visLinks = 0;
        var all = p.querySelectorAll('a[href^="/web/mp-"]');
        for (var j = 0; j < all.length; j++) {
          var rr = all[j].getBoundingClientRect();
          if (rr.width > 4 && rr.height > 4) visLinks++;
        }
        out.panes.push({
          i: i,
          id: p.id || '',
          cls: (p.className || '').toString().slice(0, 50),
          display: cs.display,
          w: Math.round(r.width), h: Math.round(r.height),
          articleLinks: links, visLinks: visLinks,
          kids: p.children.length
        });
      }
      out.totalPanes = panes.length;
      return out;
    })()`);
    console.log(JSON.stringify(diag, null, 2));
  } catch (e) { console.log('ERR:', String(e && e.stack || e).slice(0, 300)); }
  finally { if (t && t.chrome) { try { t.chrome.close(); } catch (e) {} } }
})();