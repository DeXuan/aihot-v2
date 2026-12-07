const cdp = (() => { const c= ['./cdp_util','../tests/cdp_util','../_qa/cdp_util']; for (const x of c) { try { return require(x); } catch(e){} } throw new Error('no cdp_util'); })();
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
(async () => {
  const t = await cdp.open(ORIGIN + '/web/', { port: 9930, profile: '/tmp/_b_diag_' + Date.now(), viewport: { width: 1440, height: 900 }, settleMs: 2000 });
  const page = t.page;
  await new Promise(r => setTimeout(r, 2500));
  const out = await page.eval(`(function(){
    var r = {};
    var btns = document.querySelectorAll('[data-v2-style-btn]');
    r.btnCount = btns.length;
    r.initRan = typeof window.AIHOT_STYLE_CLOSE_PANELS === 'function';
    r.readInited = document.documentElement.getAttribute('data-style');
    r.bodyScripts = Array.from(document.querySelectorAll('script[src]')).map(s=>s.getAttribute('src')).filter(s=>s&&s.indexOf('style')>=0);
    if (btns.length) {
      var b = btns[0];
      r.btnHtml = b.outerHTML.slice(0, 200);
      b.click();
      r.panelCount = document.querySelectorAll('.v2-style-panel').length;
      r.opts = document.querySelectorAll('[data-style-opt]').length;
      r.expanded = b.getAttribute('aria-expanded');
      r.panelsHidden = Array.from(document.querySelectorAll('.v2-style-panel')).map(p=>p.hidden);
    }
    // 尝试直接调用内部函数不可行（IIFE），改为查 LIST 是否注入
    r.anyStyle = typeof window.AIHOT_STYLE_CLOSE_PANELS;
    return r;
  })()`);
  console.log(JSON.stringify(out, null, 2));
  try { await t.close(); } catch(e) {}
  process.exit(0);
})().catch(e => { console.log('FATAL', e.message); process.exit(2); });
