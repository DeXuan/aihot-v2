// chk_newtab_live.js — 通过 9006 公网直接验证线上行为的单测（构建完成后跑）
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const HOME = ORIGIN + '/web/index.html';

(async () => {
  let t = null;
  const out = {};
  try {
    t = await cdp.open(HOME, {
      port: 9950, profile: '/tmp/_nt_live_' + Date.now(),
      viewport: { width: 1360, height: 900, dsf: 1 }, settleMs: 1800,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    await page.goto(HOME, 3000);
    await new Promise(r => setTimeout(r, 1600));
    out.links = await page.eval(`(function(){
      var as = document.querySelectorAll('a[href^="/web/mp-"]');
      var withBlank = 0, total = 0;
      for (var i = 0; i < as.length; i++) {
        if (!/\\.html(\\?|#|$)/.test(as[i].getAttribute('href')||'')) continue;
        total++;
        if (as[i].getAttribute('target') === '_blank') withBlank++;
      }
      return { total, withBlank };
    })()`);
    out.pass = out.links.total > 0 && out.links.total === out.links.withBlank;
  } catch (e) { out.err = String(e && e.stack || e).slice(0, 200); out.pass = false; }
  finally { if (t && t.chrome) { try { t.chrome.close(); } catch (e) {} } }
  console.log(JSON.stringify(out, null, 2));
  console.log('RESULT=' + (out.pass ? 'PASS' : 'FAIL'));
  process.exit(out.pass ? 0 : 1);
})();