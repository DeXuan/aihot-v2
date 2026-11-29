// chk_newtab.js — 验证「宽屏站内文章链接开新标签、窄屏保持同标签」
// 适配 /opt/aihot-v2/_qa/cdp_util.js 真实 API：open() -> { chrome, page }，page.eval / page.goto / page.cdp
//
// 判据：
//   1. 宽屏(1360) 点击 /web/mp-*.html 卡片链接 → 该 <a> 被注入 target="_blank" + rel
//   2. 窄屏(719)  点击同一链接 → 无 target（保住 10/16 白闪修复）
//   3. 窄屏(360)  同上
//   4. 宽屏 点外链(http) → 不动（原本已有 target）
//   5. 宽屏 点 /web/ 首页或功能性页 → 不动
//   6. 宽屏 Ctrl+点击 → 不干预
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const HOME = ORIGIN + '/web/index.html';
const results = [];

async function probe(label, width, href, opts) {
  opts = opts || {};
  const port = 9931 + results.length;
  let t = null;
  try {
    t = await cdp.open(HOME, {
      port, profile: '/tmp/_nt_' + results.length + '_' + Date.now(),
      viewport: { width, height: 900, dsf: 1 },
      settleMs: 1800,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    await page.goto(HOME, 3000);
    await new Promise(r => setTimeout(r, 1500));

    const out = await page.eval(`(function(){
      var sel = 'a[href="${href}"]';
      var a = document.querySelector(sel);
      if (!a) return { err: 'no-element', sel: sel, total: document.querySelectorAll('a[href^="/web/"]').length };
      var before = a.getAttribute('target');
      var ev = new MouseEvent('click', {
        bubbles: true, cancelable: true, view: window,
        ctrlKey: ${!!opts.ctrl}, metaKey: ${!!opts.meta},
        shiftKey: ${!!opts.shift}, button: ${opts.button === undefined ? 0 : opts.button}
      });
      a.dispatchEvent(ev);
      return { before: before, after: a.getAttribute('target'), rel: a.getAttribute('rel') };
    })()`);
    results.push({ label, width, href, out });
  } catch (e) {
    results.push({ label, width, href, err: String(e && e.stack || e).slice(0, 160) });
  } finally {
    if (t && t.chrome) { try { t.chrome.close(); } catch (e) {} }
  }
}

(async () => {
  // 1. 先抓一个真实站内文章链接与一个外链
  let artHref = null, extHref = null;
  {
    const t0 = await cdp.open(HOME, { port: 9940, profile: '/tmp/_nt_find_' + Date.now(), viewport: { width: 1360, height: 900, dsf: 1 }, settleMs: 2000 });
    const page = t0.page;
    await page.goto(HOME, 3000);
    await new Promise(r => setTimeout(r, 1800));
    const found = await page.eval(`(function(){
      var art = null, ext = null, functional = null;
      var as = document.querySelectorAll('a[href]');
      for (var i = 0; i < as.length; i++) {
        var h = as[i].getAttribute('href') || '';
        if (!art && /^\\/web\\/mp-[^\\/]+\\.html(\\?|#|$)/.test(h)) art = h;
        if (!ext && /^https?:\\/\\//.test(h) && h.indexOf('xn--') < 0 && h.indexOf('9006') < 0) ext = h;
        if (!functional && (h.indexOf('/web/bookmarks.html') === 0 || h === '/web/' || h === '/web')) functional = h;
      }
      return { art: art, ext: ext, functional: functional };
    })()`);
    artHref = found.art; extHref = found.ext;
    console.log('站内文章链接: ' + artHref);
    console.log('外链: ' + extHref);
    try { t0.chrome.close(); } catch (e) {}
    if (!artHref) { console.log('ABORT: 找不到站内文章链接'); process.exit(1); }
  }

  // 2. 各用例
  await probe('宽屏 站内文章', 1360, artHref);
  await probe('窄屏719 站内文章', 719, artHref);
  await probe('窄屏360 站内文章', 360, artHref);
  if (extHref) await probe('宽屏 外链', 1360, extHref);
  await probe('宽屏 Ctrl+点击', 1360, artHref, { ctrl: true });
  await probe('宽屏 中键点击', 1360, artHref, { button: 1 });

  console.log('');
  console.log('=== 结果 ===');
  for (const x of results) {
    const o = x.out || {};
    console.log('  %-18s w=%-4d %-42s before=%-6s after=%-6s rel=%-18s %s',
      x.label, x.width, x.href, String(o.before), String(o.after), String(o.rel),
      x.err ? 'ERR:' + x.err.slice(0, 80) : '');
  }

  const g = {};
  results.forEach(x => { g[x.label] = x.out || {}; });
  let pass = 0, fail = 0;
  function chk(name, cond) {
    if (cond) { pass++; console.log('  PASS ' + name); }
    else { fail++; console.log('  FAIL ' + name); }
  }
  chk('宽屏 站内文章 → target=_blank', g['宽屏 站内文章'] && g['宽屏 站内文章'].after === '_blank');
  chk('宽屏 站内文章 → rel 补齐 noopener', g['宽屏 站内文章'] && /noopener/.test(String(g['宽屏 站内文章'].rel)));
  chk('窄屏719 → 无 target（白闪修复保住）', g['窄屏719 站内文章'] && !g['窄屏719 站内文章'].after);
  chk('窄屏360 → 无 target', g['窄屏360 站内文章'] && !g['窄屏360 站内文章'].after);
  if (extHref) chk('宽屏 外链 → 不干预(保持原样)', g['宽屏 外链'] && String(g['宽屏 外链'].before) === String(g['宽屏 外链'].after));
  chk('宽屏 Ctrl+点击 → 不干预', g['宽屏 Ctrl+点击'] && !g['宽屏 Ctrl+点击'].after);
  chk('宽屏 中键点击 → 不干预', g['宽屏 中键点击'] && !g['宽屏 中键点击'].after);

  console.log('');
  console.log('TOTAL=' + (pass + fail) + ' PASS=' + pass + ' FAIL=' + fail);
  process.exit(fail ? 1 : 0);
})();