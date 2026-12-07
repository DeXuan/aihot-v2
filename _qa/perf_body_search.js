#!/usr/bin/env node
/*
 * 索引瘦身回归验证：
 * 1. 正文关键词搜索（body 字段瘦身后仍可命中）
 * 2. 移动端折叠交互
 */
const { open, wait } = require('./cdp_util');

const BASE = process.env.AIHOT_BASE || 'https://xn--888-vw3e05fxyzc07e.cn:9006/web/index.html';

async function main() {
  const { chrome, page } = await open(null, {
    profile: '/tmp/_perf_profile3',
    viewport: { width: 1440, height: 900, dsf: 1, mobile: false },
    settleMs: 50,
  });
  await page.goto(BASE, 2500);

  // 正文关键词：找个只出现在正文的词（从索引里找 body 含但 title/summary 不含的）
  const probe = await page.eval(`(async () => {
    try {
      var r = await fetch('/web/data/search-index.json');
      var j = await r.json();
      var items = (j && (j.i || j.items)) || [];
      // 找 title/summary 都没有但 body 有的高频词
      var cand = null;
      for (var i = 0; i < items.length && !cand; i++) {
        var t = (items[i].title || '') + (items[i].summary || '');
        var b = items[i].body || '';
        if (b.length > 50 && t.indexOf('Docker') < 0 && b.indexOf('Docker') >= 0) { cand = { word: 'Docker', item: items[i] }; break; }
        if (b.length > 50 && t.indexOf('nginx') < 0 && b.indexOf('nginx') >= 0) { cand = { word: 'nginx', item: items[i] }; break; }
        if (b.length > 50 && t.indexOf('GPU') < 0 && b.indexOf('GPU') >= 0) { cand = { word: 'GPU', item: items[i] }; break; }
        if (b.length > 50 && t.indexOf('华为') < 0 && b.indexOf('华为') >= 0) { cand = { word: '华为', item: items[i] }; break; }
      }
      return cand ? { word: cand.word, title: cand.item.title.slice(0, 40),
                      bodyLen: cand.item.body.length, bodyHead: cand.item.body.slice(0, 60) }
                  : { word: null };
    } catch (e) { return { err: String(e && e.message || e) }; }
  })()`);
  console.log('1. 索引采样:', JSON.stringify(probe));

  if (probe.word) {
    // 用该正文关键词搜索
    const sr = await page.eval(`(async () => {
      try {
        document.getElementById('v2searchbtn').click();
        await new Promise(r => setTimeout(r, 1200));
        var inp = document.getElementById('v2searchinput');
        inp.value = '${probe.word}';
        inp.dispatchEvent(new Event('input', { bubbles: true }));
        await new Promise(r => setTimeout(r, 800));
        var list = document.getElementById('v2searchlist');
        var items = list ? list.querySelectorAll('.v2-search-item').length : 0;
        var first = items ? (list.querySelector('.v2-search-item-title')||{}).textContent || '' : '';
        return { items, first: first.slice(0, 60) };
      } catch (e) { return { err: String(e && e.stack || e) }; }
    })()`);
    console.log('2. 正文关键词搜索「' + probe.word + '」:', JSON.stringify(sr));
  } else {
    console.log('2. 未找到正文关键词样本，跳过');
  }

  // 3. 移动端折叠
  await page.setViewport(390, 844, 3, true);
  await page.goto(BASE, 2500);
  const m = await page.eval(`(() => {
    var d = document.getElementById('mp-fold');
    if (!d) return { err: 'no-fold' };
    d.open = true;
    var items = d.querySelectorAll('.v2-fold-item').length;
    return { exists: true, items: items, hasSummary: !!d.querySelector('summary') };
  })()`);
  console.log('3. 移动端折叠:', JSON.stringify(m));

  await chrome.close();
  process.exit(0);
}
main().catch(e => { console.error('FATAL', (e && e.stack) || e); process.exit(2); });