// chk_newtab_real.js — 用 CDP Input.dispatchMouseEvent 真实点击，验证是否真的开新标签
// 判据：宽屏(1360)真实点击站内文章卡 → CDP page 数 +1（新标签真打开）
//       窄屏(360) 真实点击 → page 数不变（同标签，白闪修复保住）
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const HOME = ORIGIN + '/web/index.html';

async function pageCount(port) {
  const list = await cdp.httpJson('http://127.0.0.1:' + port + '/json/list');
  return (list || []).filter(x => x.type === 'page').length;
}

async function run(width, height, label) {
  const port = 9960 + (width >= 720 ? 1 : 2);
  let t = null;
  try {
    t = await cdp.open(HOME, {
      port, profile: '/tmp/_ntr_' + label + '_' + Date.now(),
      viewport: { width, height, dsf: 1 }, settleMs: 1800,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    await page.goto(HOME, 3000);
    await new Promise(r => setTimeout(r, 1500));

    const pos = await page.eval(`(function(){
      var as = document.querySelectorAll('a[href^="/web/mp-"]');
      var target = null;
      for (var i = 0; i < as.length; i++) {
        var h = as[i].getAttribute('href') || '';
        if (/\\.html(\\?|#|$)/.test(h)) { target = as[i]; break; }
      }
      if (!target) return null;
      target.scrollIntoView({ block: 'center' });
      var r = target.getBoundingClientRect();
      return { x: Math.round(r.x + r.width / 2), y: Math.round(r.y + r.height / 2), href: target.getAttribute('href') };
    })()`);
    if (!pos) return { label, width, err: 'no article link found', pass: false };
    await new Promise(r => setTimeout(r, 400));

    const pagesBefore = await pageCount(port);
    await page.cdp('Input.dispatchMouseEvent', { type: 'mouseMoved', x: pos.x, y: pos.y });
    await page.cdp('Input.dispatchMouseEvent', { type: 'mousePressed', x: pos.x, y: pos.y, button: 'left', clickCount: 1 });
    await page.cdp('Input.dispatchMouseEvent', { type: 'mouseReleased', x: pos.x, y: pos.y, button: 'left', clickCount: 1 });
    await new Promise(r => setTimeout(r, 3000));
    const pagesAfter = await pageCount(port);

    let attr = '(navigated-away)';
    try {
      attr = await page.eval(`(function(){
        var as = document.querySelectorAll('a[href^="/web/mp-"]');
        for (var i = 0; i < as.length; i++) {
          var h = as[i].getAttribute('href') || '';
          if (/\\.html(\\?|#|$)/.test(h)) return as[i].getAttribute('target') || '(none)';
        }
        return '(none)';
      })()`);
    } catch (e) {}

    const shouldNewTab = width >= 720;
    const ok = shouldNewTab ? pagesAfter > pagesBefore : pagesAfter === pagesBefore;
    return { label, width, href: pos.href, pagesBefore, pagesAfter, targetAttr: attr, pass: ok };
  } catch (e) {
    return { label, width, err: String(e && e.stack || e).slice(0, 200), pass: false };
  } finally {
    if (t && t.chrome) { try { t.chrome.close(); } catch (e) {} }
  }
}

(async () => {
  const results = [];
  results.push(await run(1360, 850, 'wide'));
  results.push(await run(360, 900, 'narrow'));
  console.log(JSON.stringify(results, null, 2));
  const fails = results.filter(r => !r.pass);
  console.log('\nTOTAL=' + results.length + ' PASS=' + (results.length - fails.length) + ' FAIL=' + fails.length);
  process.exit(fails.length ? 1 : 0);
})();