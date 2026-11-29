// chk_newtab_final.js — 最终验证：真实点击 + topic 裸链接 + 宽/窄分流
const cdp = (() => {
  const c = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const x of c) { try { return require(x); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const ORIGIN = 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const RESULTS = [];

// 在指定页面按宽度点击指定 href 的第一个可见链接，统计 page 数变化
async function clickTest(port, path, width, height, hrefRe, label, clickMods) {
  clickMods = clickMods || {};
  let t = null;
  const r = { label, width, path, hrefRe };
  try {
    t = await cdp.open(ORIGIN + path, {
      port, profile: '/tmp/_ntf_' + label + '_' + Date.now(),
      viewport: { width, height, dsf: 1 }, settleMs: 2000,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    await page.goto(ORIGIN + path, 3000);
    await new Promise(res => setTimeout(res, 1800));

    // 找到第一个可见的匹配链接
    const pos = await page.eval(`(function(){
      var re = ${JSON.stringify(hrefRe)};
      var as = document.querySelectorAll('a[href]');
      for (var i = 0; i < as.length; i++) {
        var h = as[i].getAttribute('href') || '';
        if (new RegExp(re).test(h)) {
          var r = as[i].getBoundingClientRect();
          if (r.width > 4 && r.height > 4) {
            as[i].scrollIntoView({ block: 'center' });
            return { href: h, x: Math.round(r.x + r.width / 2), y: Math.round(r.y + r.height / 2) };
          }
        }
      }
      return null;
    })()`);
    if (!pos) { r.err = 'no visible link matched'; r.pass = false; return r; }
    await new Promise(res => setTimeout(res, 400));

    const before = (await cdp.httpJson('http://127.0.0.1:' + port + '/json/list')).filter(x => x.type === 'page').length;
    await page.cdp('Input.dispatchMouseEvent', { type: 'mouseMoved', x: pos.x, y: pos.y });
    await page.cdp('Input.dispatchMouseEvent', { type: 'mousePressed', x: pos.x, y: pos.y, button: 'left', clickCount: 1 });
    await page.cdp('Input.dispatchMouseEvent', { type: 'mouseReleased', x: pos.x, y: pos.y, button: 'left', clickCount: 1 });
    await new Promise(res => setTimeout(res, 3500));
    const after = (await cdp.httpJson('http://127.0.0.1:' + port + '/json/list')).filter(x => x.type === 'page').length;

    let targetAttr = '(navigated)';
    let newPageUrl = null;
    try {
      // 看是否新标签里打开了文章
      const list = await cdp.httpJson('http://127.0.0.1:' + port + '/json/list');
      for (const pg of list) {
        if (pg.type === 'page' && pg.url.indexOf('/web/mp-') >= 0) {
          newPageUrl = pg.url.split('/').pop();
          break;
        }
      }
      targetAttr = await page.eval(`(function(){
        var a = document.querySelector('a[href="${pos.href}"]');
        return a ? (a.getAttribute('target') || '(none)') : '(gone)';
      })()`);
    } catch (e) {}

    r.pagesBefore = before; r.pagesAfter = after;
    r.targetAttr = targetAttr; r.newPageUrl = newPageUrl;
    r.pass = (width >= 720) ? (after > before) : (after === before);
    if (width >= 720 && after > before && !newPageUrl) {
      r.pass = false; r.err = 'new tab opened but not an article';
    }
  } catch (e) {
    r.err = String(e && e.stack || e).slice(0, 200);
    r.pass = false;
  } finally {
    if (t && t.chrome) { try { t.chrome.close(); } catch (e) {} }
  }
  return r;
}

(async () => {
  // 1. topic-d11 页宽屏点文章链接（裸链接，靠增强 NEWTAB 兜底）→ 开新标签
  RESULTS.push(await clickTest(9981, '/web/topic-d11.html', 1360, 850, '^/web/mp-[^\"]*\\.html', 'topic宽屏'));
  // 2. topic-d11 页窄屏 → 同标签
  RESULTS.push(await clickTest(9982, '/web/topic-d11.html', 360, 900, '^/web/mp-[^\"]*\\.html', 'topic窄屏'));
  // 3. 注入文章页宽屏点「阅读原文」→ 开新标签
  RESULTS.push(await clickTest(9983, '/web/mp-20261014-d11-complete-guide.html', 1360, 850, '^/web/mp-[^\"]*\\.html', 'article宽屏'));
  // 4. 注入文章页窄屏 → 同标签
  RESULTS.push(await clickTest(9984, '/web/mp-20261014-d11-complete-guide.html', 360, 900, '^/web/mp-[^\"]*\\.html', 'article窄屏'));

  console.log(JSON.stringify(RESULTS, null, 2));
  const fails = RESULTS.filter(r => !r.pass);
  console.log('\nTOTAL=' + RESULTS.length + ' PASS=' + (RESULTS.length - fails.length) + ' FAIL=' + fails.length);
  process.exit(fails.length ? 1 : 0);
})();