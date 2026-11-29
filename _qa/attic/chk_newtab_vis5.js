// chk_newtab_vis5.js — 看可见 pane(cat-news) 的内容与链接类型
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
      port: 9975, profile: '/tmp/_ntv5_' + Date.now(),
      viewport: { width: 1360, height: 850, dsf: 1 }, settleMs: 2000,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    await page.goto(HOME, 3500);
    await new Promise(r => setTimeout(r, 2500));

    const diag = await page.eval(`(function(){
      var out = {};
      var panes = document.querySelectorAll('.v2-pane');
      for (var i = 0; i < panes.length; i++) {
        var p = panes[i];
        var cs = getComputedStyle(p);
        if (cs.display === 'none') continue;
        var links = p.querySelectorAll('a[href]');
        var hrefs = [];
        for (var j = 0; j < links.length && j < 8; j++) {
          var h = links[j].getAttribute('href') || '';
          var r = links[j].getBoundingClientRect();
          hrefs.push({ h: h.slice(0, 60), vis: r.width > 4 && r.height > 4 });
        }
        out['pane' + i] = {
          id: p.id || '', cls: (p.className || '').toString().slice(0, 40),
          kids: p.children.length,
          totalLinks: links.length,
          sampleHrefs: hrefs
        };
      }
      return out;
    })()`);
    console.log(JSON.stringify(diag, null, 2));
  } catch (e) { console.log('ERR:', String(e && e.stack || e).slice(0, 300)); }
  finally { if (t && t.chrome) { try { t.chrome.close(); } catch (e) {} } }
})();