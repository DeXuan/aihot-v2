#!/usr/bin/env node
/*
 * 首页加载性能基线采集（CDP 真实浏览器）
 * 用法:
 *   node _qa/perf_baseline.js --cold   # 全新 profile 模拟首访（默认）
 *   node _qa/perf_baseline.js --warm   # 复用 profile 模拟二次访问
 * 输出 JSON: TTFB/DCL/LCP/Load/资源瀑布/传输体积/DOM 规模/JS 错误
 */
const path = require('path');
const { open, wait } = require('./cdp_util');

const BASE = process.env.AIHOT_BASE || 'https://xn--888-vw3e05fxyzc07e.cn:9006/web/index.html';
const WARM = process.argv.includes('--warm');
const PROFILE = path.join('/tmp', '_perf_profile');

async function main() {
  if (!WARM) {
    // 冷缓存：删除旧 profile（SW 缓存/HTTP 缓存一起清）
    try { require('fs').rmSync(PROFILE, { recursive: true, force: true }); } catch (e) {}
  }
  const { chrome, page } = await open(null, {
    profile: PROFILE,
    viewport: { width: 1440, height: 900, dsf: 1, mobile: false },
    settleMs: 50,
  });

  // 注入性能采集器（每个新文档生效）：LCP observer + 全局错误捕获
  await page.cdp('Page.addScriptToEvaluateOnNewDocument', {
    source: `(function(){
      window.__p = { lcp: 0, jsErr: null };
      try {
        new PerformanceObserver(function(list){
          var es = list.getEntries();
          for (var i=0;i<es.length;i++){
            if (es[i].entryType==='largest-contentful-paint' && es[i].startTime > window.__p.lcp) window.__p.lcp = es[i].startTime;
          }
        }).observe({ type: 'largest-contentful-paint', buffered: true });
      } catch(e){}
      window.addEventListener('error', function(e){ if(!window.__p.jsErr) window.__p.jsErr = String(e.message||e.type); }, true);
      window.addEventListener('unhandledrejection', function(e){ if(!window.__p.jsErr) window.__p.jsErr = 'unhandledrejection: ' + String(e.reason); }, true);
    })();`,
  });

  const t0 = Date.now();
  await page.goto(BASE, 3000);
  await wait(2500); // 等 LCP/网络稳定

  const data = await page.eval(`(() => {
    var n = performance.getEntriesByType('navigation')[0] || {};
    var res = performance.getEntriesByType('resource').map(function(r){
      return { name: r.name.split('?')[0].replace(/^https?:\\/\\/[^/]+/,''),
               type: r.initiatorType,
               ttfb: Math.round(r.responseStart - r.requestStart),
               dl: Math.round(r.duration),
               size: r.transferSize, enc: r.encodedBodySize, dec: r.decodedBodySize };
    });
    var d = document;
    return {
      url: location.href,
      nav: {
        ttfb: Math.round(n.responseStart), dcl: Math.round(n.domContentLoadedEventEnd),
        load: Math.round(n.loadEventEnd), domInt: Math.round(n.domInteractive),
        domCpl: Math.round(n.domComplete), transfer: n.transferSize,
        enc: n.encodedBodySize, dec: n.decodedBodySize
      },
      lcp: Math.round(window.__p && window.__p.lcp || 0),
      jsErr: window.__p && window.__p.jsErr || null,
      res: res,
      dom: { articles: d.querySelectorAll('article').length,
             nodes: d.getElementsByTagName('*').length,
             htmlLen: document.documentElement.outerHTML.length,
             imgs: d.images.length, css: d.styleSheets.length, scripts: d.scripts.length }
    };
  })()`);

  const out = { mode: WARM ? 'warm' : 'cold', at: new Date().toISOString(), wallMs: Date.now() - t0, ...data };
  console.log(JSON.stringify(out, null, 2));
  await chrome.close();
  process.exit(0);
}

main().catch(e => { console.error('FATAL', e && e.stack || e); process.exit(2); });
