#!/usr/bin/env node
/*
 * 慢网限速测试（CDP Network.emulateNetworkConditions）
 * 模拟移动网络 3Mbps 下行 / 1.5Mbps 上行 / 100ms RTT
 * 对比：首访（冷）不悬停搜索 vs 悬停预取 vs 二次访问（热）
 */
const { open, wait } = require('./cdp_util');

const BASE = process.env.AIHOT_BASE || 'https://xn--888-vw3e05fxyzc07e.cn:9006/web/index.html';

async function run(profile, label, opt = {}) {
  const { chrome, page } = await open(null, { profile, settleMs: 50, viewport: { width: 390, height: 844, dsf: 2, mobile: true } });
  // 3Mbps 下行 / 1.5Mbps 上行 / 100ms RTT
  await page.cdp('Network.emulateNetworkConditions', {
    offline: false, latency: 100, downloadThroughput: 3 * 1024 * 1024 / 8, uploadThroughput: 1.5 * 1024 * 1024 / 8,
  });
  await page.cdp('Network.enable');

  const t0 = Date.now();
  await page.goto(BASE, 3000);
  await wait(3000);

  const d = await page.eval(`(() => {
    var n = performance.getEntriesByType('navigation')[0] || {};
    var res = performance.getEntriesByType('resource').map(r => ({ n: r.name.split('?')[0], size: r.transferSize }));
    var lcp = 0;
    try { new PerformanceObserver(function(l){ l.getEntries().forEach(function(e){ lcp = Math.max(lcp, e.startTime); }); }).observe({type:'largest-contentful-paint', buffered:true}); } catch(e){}
    return { ttfb: Math.round(n.responseStart), domInt: Math.round(n.domInteractive),
             dcl: Math.round(n.domContentLoadedEventEnd), load: Math.round(n.loadEventEnd),
             lcp: Math.round(lcp), res: res,
             idx: res.filter(r => r.n.indexOf('search-index') >= 0).length };
  })()`);
  const wall = Date.now() - t0;
  // 等索引请求完成再统计（若触发）
  await wait(2000);
  const d2 = await page.eval(`(() => {
    var res = performance.getEntriesByType('resource').filter(r => r.name.indexOf('search-index') >= 0);
    return res.length ? { size: res[0].transferSize, dur: Math.round(res[0].duration) } : null;
  })()`);

  console.log(`[${label}] wall=${wall}ms ttfb=${d.ttfb}ms dcl=${d.dcl}ms load=${d.load}ms lcp=${d.lcp}ms idx=${d2 ? (d2.size/1024).toFixed(0)+'KB/'+d2.dur+'ms' : '未拉取'} 资源=${d.res.length} 总传输=${(d.res.reduce((s,r)=>s+r.size,0)/1024).toFixed(0)}KB`);
  await chrome.close();
}

async function main() {
  const prof = '/tmp/_slow_profile';
  try { require('fs').rmSync(prof, { recursive: true, force: true }); } catch (e) {}
  await run(prof, '首访(冷,不悬停)');
  await run(prof, '二次访问(热)');
  process.exit(0);
}
main().catch(e => { console.error('FATAL', (e && e.stack) || e); process.exit(2); });