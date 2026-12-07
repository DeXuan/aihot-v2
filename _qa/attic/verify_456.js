#!/usr/bin/env node
/* #456 专项验证：
 * 1. 分类 pane 翻页到第 2 页 → lite 卡渲染正常（有标题链接、可点击）
 * 2. archive-fold 折叠可展开
 * 3. 首访传输体积对比（慢网 3Mbps 模拟，统计关键指标）
 */
const CDP = require('/opt/aihot-v2/_qa/cdp_util.js');
const HOST = process.env.HOST || 'https://127.0.0.1:9006';

(async () => {
  let chrome;
  try {
    const { chrome: ch, page } = await CDP.open('about:blank', {
      port: 9422, profile: '/tmp/_qa_profile_456',
    });
    chrome = ch;

    await page.cdp('Network.enable');
    await page.cdp('Page.enable');

    // ---- 1. 分类 pane 翻页 lite 卡 ----
    await page.goto(HOST + '/web/', { settleMs: 3000 });
    await new Promise(r => setTimeout(r, 1000));
    const r1 = await page.eval(`(async () => {
      // 找第一个有分页的分类（research/tools 等）
      const pane = document.querySelector('.v2-pane[data-cat="tools"]') ||
                   document.querySelector('.v2-pane[data-cat="research"]');
      if (!pane) return { ok: false, err: 'no pane' };
      pane.classList.add('is-on');
      // 点击第 2 页
      const nav = pane.querySelector('.v2-pager');
      if (!nav) return { ok: false, err: 'no pager' };
      const page2 = nav.querySelector('.v2-page[data-page="2"]');
      if (!page2) return { ok: false, err: 'no page2 btn, total=' + nav.getAttribute('data-total') };
      page2.click();
      await new Promise(r => setTimeout(r, 300));
      // 检查第 2 页 grid 是否显示 & lite 卡
      const grid2 = pane.querySelector('.v2-grid[data-page="2"]');
      const liteCards = grid2 ? grid2.querySelectorAll('.v2-card-lite').length : -1;
      const fullCards = grid2 ? grid2.querySelectorAll('.v2-card:not(.v2-card-lite)').length : -1;
      const links = grid2 ? grid2.querySelectorAll('.v2-title a').length : -1;
      const hidden = grid2 ? grid2.hidden : true;
      return { ok: true, liteCards, fullCards, links, hidden, grid2Len: grid2 ? grid2.children.length : -1 };
    })()`);
    console.log('=== C4b 翻页 lite 卡验证 ===');
    console.log(JSON.stringify(r1, null, 1));

    // ---- 2. archive-fold 展开 ----
    const r2 = await page.eval(`(async () => {
      const det = document.getElementById('archive-fold');
      if (!det) return { ok: false, err: 'no archive-fold' };
      const itemsBefore = det.querySelectorAll('.v2-fold-item').length;
      det.open = true;
      await new Promise(r => setTimeout(r, 100));
      const itemsAfter = det.querySelectorAll('.v2-fold-item').length;
      return { ok: true, itemsBefore, itemsAfter, open: det.open };
    })()`);
    console.log('=== archive-fold 展开验证 ===');
    console.log(JSON.stringify(r2, null, 1));

    // ---- 3. 首访传输统计（慢网）----
    await page.cdp('Network.emulateNetworkConditions', {
      offline: false, latency: 100, downloadThroughput: 3 * 1024 * 1024 / 8,
      uploadThroughput: 1.5 * 1024 * 1024 / 8,
    });
    page.events.length = 0;
    await page.cdp('Page.reload', { ignoreCache: true });
    await new Promise((r) => setTimeout(r, 5000));
    let total = 0, nReq = 0, htmlTotal = 0;
    const seen = new Set();
    const urlByReq = {};
    const sample = [];
    for (const m of page.events) {
      if (m.method === 'Network.requestWillBeSent' && m.params && m.params.request) {
        const u = m.params.request.url || '';
        if (u.includes('/web/')) urlByReq[m.params.requestId] = u;
      } else if (m.method === 'Network.responseReceived' && m.params && m.params.response) {
        const u = m.params.response.url || '';
        if (u.includes('/web/') && !seen.has(u)) { seen.add(u); nReq++; }
      } else if (m.method === 'Network.dataReceived' && m.params) {
        const by = m.params.dataLength || m.params.encodedDataLength || 0;
        total += by;
        if (sample.length < 3) sample.push({ req: m.params.requestId, enc: m.params.encodedDataLength, dl: m.params.dataLength });
      }
    }
    console.log('=== 首访传输（慢网 3Mbps 模拟）===');
    console.log(JSON.stringify({ totalBytes: total, MB: (total / 1048576).toFixed(2), nReq, sample }, null, 1));

    await chrome.close();
  } catch (e) {
    console.error('FATAL:', e);
    try { if (chrome) await chrome.close(); } catch (_) {}
    process.exit(1);
  }
})();