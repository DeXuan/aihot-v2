// 挖搜索索引就绪链路：大小/加载时机/就绪判定
const cdp = require('./cdp_util');
const BASE = process.env.AIHOT_BASE || 'https://xn--888-vw3e05fxyzc07e.cn:9006/web/index.html';

(async () => {
  const b = await cdp.open(BASE, { width: 1440, height: 900 });
  const r = await b.page.eval(`(async () => {
    const S = ms => new Promise(s => setTimeout(s, ms));
    const out = {};
    // 索引请求时序（从 performance API 反推）
    await S(2000);
    const res = performance.getEntriesByType('resource').filter(e => /search-index/.test(e.name));
    out.indexRes = res.map(e => ({ name: e.name.split('/').pop(), start: Math.round(e.startTime), dur: Math.round(e.duration), size: e.encodedBodySize, dec: e.decodedBodySize }));
    // 当前就绪态
    out.idx = (typeof window.__searchIndexReady === 'function') ? 'fn' : (window.__searchIndexReady || 'n/a');
    // 打开搜索面板看空态提示
    const tg = document.querySelector('[data-v2-search-btn], .v2-search-btn, #v2search, button[aria-label*="搜索"]');
    out.tgFound = !!tg;
    if (tg) { tg.click(); await S(300); }
    const panel = document.querySelector('.v2-search-panel, #v2-search, [data-v2-search]');
    out.panelFound = !!panel;
    if (panel) {
      const input = panel.querySelector('input');
      out.hasInput = !!input;
      if (input) {
        input.value = 'AI';
        input.dispatchEvent(new Event('input', { bubbles: true }));
        await S(500);
        const list = panel.querySelector('.v2-search-list, [data-v2-search-list]');
        out.listItems = list ? list.children.length : -1;
        out.listHtml = list ? list.innerHTML.slice(0, 150) : null;
      }
    }
    // search.js 里就绪相关全局
    out.globals = Object.keys(window).filter(k => /search|idx|SEARCH/i.test(k)).slice(0, 10);
    return out;
  })()`);
  console.log(JSON.stringify(r, null, 1));
  await b.chrome.close();
})().catch((e) => { console.error('FATAL', e); process.exit(1); });
