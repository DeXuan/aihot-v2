// chk_newtab_art3.js — 修正：滚动到可视区后 CDP 真实点击文章页推荐链接
const cdp = (() => {
  const c = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const x of c) { try { return require(x); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const P = '/web/mp-20261014-d11-complete-guide.html';

async function run(width, height, label) {
  const port = 9993 + (width >= 720 ? 1 : 2);
  let t = null;
  const r = { label, width };
  try {
    t = await cdp.open(ORIGIN + P, {
      port, profile: '/tmp/_nta3_' + label + '_' + Date.now(),
      viewport: { width, height, dsf: 1 }, settleMs: 2200,
    });
    const page = t.page;
    await page.goto(ORIGIN + P, 3500);
    await new Promise(res => setTimeout(res, 2000));

    // 滚动使推荐链接可见（两次：先滚再取 rect）
    const pos = await page.eval(`(function(){
      var a = document.querySelector('a[href="/web/mp-20261013-xiaomi-pro-hackintosh-guide.html"]');
      if (!a) return null;
      a.scrollIntoView({ block: 'center' });
      var r = a.getBoundingClientRect();
      return { x: Math.round(r.x + r.width / 2), y: Math.round(r.y + r.height / 2), w: Math.round(r.width), h: Math.round(r.height), innerH: window.innerHeight };
    })()`);
    if (!pos) { r.err = 'no link'; r.pass = false; return r; }
    await new Promise(res => setTimeout(res, 500));

    const before = (await cdp.httpJson('http://127.0.0.1:' + port + '/json/list')).filter(x => x.type === 'page').length;
    await page.cdp('Input.dispatchMouseEvent', { type: 'mouseMoved', x: pos.x, y: pos.y });
    await page.cdp('Input.dispatchMouseEvent', { type: 'mousePressed', x: pos.x, y: pos.y, button: 'left', clickCount: 1 });
    await page.cdp('Input.dispatchMouseEvent', { type: 'mouseReleased', x: pos.x, y: pos.y, button: 'left', clickCount: 1 });
    await new Promise(res => setTimeout(res, 3500));
    const after = (await cdp.httpJson('http://127.0.0.1:' + port + '/json/list')).filter(x => x.type === 'page').length;

    let newUrl = null;
    try {
      const list = await cdp.httpJson('http://127.0.0.1:' + port + '/json/list');
      for (const pg of list) {
        if (pg.type === 'page' && pg.url.indexOf('mp-20261013-xiaomi') >= 0) { newUrl = pg.url.split('/').pop(); break; }
      }
    } catch (e) {}
    r.pos = pos; r.before = before; r.after = after; r.newUrl = newUrl;
    r.pass = (width >= 720) ? (after > before) : (after === before);
  } catch (e) {
    r.err = String(e && e.stack || e).slice(0, 200);
    r.pass = false;
  } finally {
    if (t && t.chrome) { try { t.chrome.close(); } catch (e) {} }
  }
  return r;
}

(async () => {
  const results = [];
  results.push(await run(1360, 850, 'article_wide'));
  results.push(await run(360, 900, 'article_narrow'));
  console.log(JSON.stringify(results, null, 2));
  const fails = results.filter(r => !r.pass);
  console.log('\nTOTAL=' + results.length + ' PASS=' + (results.length - fails.length) + ' FAIL=' + fails.length);
  process.exit(fails.length ? 1 : 0);
})();