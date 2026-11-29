// chk_chips4.js — 检查 research-macro 为何 y=0 不可见
const cdp = (() => {
  const c = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const x of c) { try { return require(x); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';

(async () => {
  let t = null;
  try {
    t = await cdp.open(ORIGIN + '/web/index.html', {
      port: 9996, profile: '/tmp/_chk4_' + Date.now(),
      viewport: { width: 1360, height: 850, dsf: 1 }, settleMs: 2500,
    });
    const page = t.page;
    await page.goto(ORIGIN + '/web/index.html', 3500);
    await new Promise(r => setTimeout(r, 3000));

    const info = await page.eval(`(function(){
      var out = {};
      var ids = ['news-daily', 'research-macro', 'research-diag', 'shopping-xianyu', 'tools-health'];
      out.sections = [];
      for (var i = 0; i < ids.length; i++) {
        var el = document.getElementById(ids[i]);
        if (!el) { out.sections.push({ id: ids[i], exists: false }); continue; }
        var r = el.getBoundingClientRect();
        var cs = getComputedStyle(el);
        var hidden = el.hidden;
        // 父链检查
        var anc = [];
        var e = el;
        for (var k = 0; e && k < 5; k++, e = e.parentElement) {
          var rc = e.getBoundingClientRect();
          var ecs = getComputedStyle(e);
          anc.push({ tag: e.tagName, cls: (e.className || '').toString().slice(0, 30), disp: ecs.display, vis: ecs.visibility, hidden: e.hidden, y: Math.round(rc.top), h: Math.round(rc.height) });
        }
        out.sections.push({ id: ids[i], y: Math.round(r.top), h: Math.round(r.height), display: cs.display, hidden: hidden, anc: anc.slice(0, 4) });
      }
      return out;
    })()`);
    console.log(JSON.stringify(info, null, 2));
  } catch (e) { console.log('ERR:', String(e && e.stack || e).slice(0, 300)); }
  finally { if (t && t.chrome) { try { t.chrome.close(); } catch (e) {} } }
})();