#!/usr/bin/env node
/*
 * 优化后交互验证（首访性能回归补充）：
 * 1. mp 折叠 details 存在、可展开、836 条都在
 * 2. 搜索按钮点击 → 拉索引 → 输出命中（验证索引瘦身后仍可搜）
 * 3. hover 搜索按钮触发预取（不点击也能搜）
 */
const { open, wait } = require('./cdp_util');

const BASE = process.env.AIHOT_BASE || 'https://xn--888-vw3e05fxyzc07e.cn:9006/web/index.html';

async function main() {
  const { chrome, page } = await open(null, {
    profile: '/tmp/_perf_profile2',
    viewport: { width: 1440, height: 900, dsf: 1, mobile: false },
    settleMs: 50,
  });

  await page.goto(BASE, 3000);
  await wait(500);

  // 1. 折叠存在 + 展开
  const fold = await page.eval(`(() => {
    var d = document.getElementById('mp-fold');
    if (!d) return { exists: false };
    var items = d.querySelectorAll('.v2-fold-item').length;
    d.open = true;   // 展开
    var visAfter = d.querySelectorAll('.v2-fold-item').length;
    return { exists: true, items, visAfter, summary: (d.querySelector('summary')||{}).textContent || '' };
  })()`);
  console.log('1. mp 折叠:', JSON.stringify(fold));

  // 2. 点击搜索按钮 → 输入关键词 → 命中
  const s = await page.eval(`(async () => {
    try {
      var btn = document.getElementById('v2searchbtn');
      if (!btn) return { err: 'no-btn' };
      btn.click();
      await new Promise(r => setTimeout(r, 1200));  // 等索引 fetch+parse
      var inp = document.getElementById('v2searchinput');
      if (!inp) return { err: 'no-input' };
      inp.value = 'Armbian';
      inp.dispatchEvent(new Event('input', { bubbles: true }));
      await new Promise(r => setTimeout(r, 800));   // 等防抖搜索
      var list = document.getElementById('v2searchlist');
      var items = list ? list.querySelectorAll('.v2-search-item').length : 0;
      var foot = document.querySelector('#v2searchfoot') || {};
      return { items: items, footText: (foot.textContent || '').slice(0, 60),
               hit0: items ? (list.querySelector('.v2-search-item-title')||{}).textContent || '' : '' };
    } catch (e) { return { err: String(e && e.stack || e) }; }
  })()`);
  console.log('2. 搜索功能:', JSON.stringify(s));

  // 3. 刷新后 hover 搜索按钮 → 是否触发索引请求
  await page.goto(BASE, 2500);
  const hover = await page.eval(`(async () => {
    var btn = document.getElementById('v2searchbtn');
    var before = performance.getEntriesByType('resource').length;
    btn.dispatchEvent(new MouseEvent('mouseenter', { bubbles: true }));
    await new Promise(r => setTimeout(r, 2500));
    var res = performance.getEntriesByType('resource').map(r => r.name);
    var hit = res.filter(n => n.indexOf('search-index') >= 0);
    return { totalBefore: before, totalAfter: res.length, indexFetched: hit.length > 0,
             idxSizeKB: hit.length ? Math.round(performance.getEntriesByName(hit[0])[0].transferSize / 1024) : 0 };
  })()`);
  console.log('3. hover 预取:', JSON.stringify(hover));

  await chrome.close();
  process.exit(0);
}
main().catch(e => { console.error('FATAL', (e && e.stack) || e); process.exit(2); });