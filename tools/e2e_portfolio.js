#!/usr/bin/env node
/**
 * e2e_portfolio.js — 74 个应用的 live DOM 全量冒烟。
 *
 * 与 portfolio_health.py 的分工：
 *   - health：HTTP/结构静态检查，可在 CI 离线跑；
 *   - 本脚本：真实 Chrome 导航，验证 title/h1/正文/未捕获异常，必须在本机跑。
 *
 * 用法：CHROME_BIN=/usr/bin/google-chrome node tools/e2e_portfolio.js [--app=metro3d] [--settle=2500]
 * 输出：build-reports/portfolio-dom.json；任一应用硬失败则 exit 1。
 */
'use strict';

const fs = require('fs');
const path = require('path');
const cdp = require('../_qa/cdp_util');

const ROOT = '/var/www/aihot-v2';
const OUT = path.join(__dirname, '..', 'build-reports', 'portfolio-dom.json');
const args = process.argv.slice(2);
const opt = (name, def) => {
  const hit = args.find((a) => a.startsWith('--' + name + '='));
  return hit ? hit.split('=').slice(1).join('=') : def;
};
const SETTLE = Number(opt('settle', '2500'));
const ONLY = opt('app', '');

const apps = fs.readdirSync(ROOT)
  .filter((d) => {
    try { return fs.statSync(path.join(ROOT, d, 'index.html')).isFile(); } catch (e) { return false; }
  })
  .filter((d) => !ONLY || d === ONLY)
  .sort();

(async () => {
  const { chrome, page } = await cdp.open('about:blank', {
    port: 9455,
    profile: '/tmp/cdp-e2e-' + Date.now(),
    viewport: { width: 1280, height: 800 },
  });

  const results = [];
  try {
    // CSP 收紧回归：任何 securitypolicyviolation 都视为失败。
    await page.cdp('Page.addScriptToEvaluateOnNewDocument', {
      source: "window.__csp=[];document.addEventListener('securitypolicyviolation',function(e){try{window.__csp.push((e.violatedDirective||'')+' '+(e.blockedURI||''))}catch(x){}});",
    });
    for (const app of apps) {
      const err0 = page.pageErrors.length;
      const con0 = page.consoleErrors.length;
      const req0 = page.requests.length;
      const started = Date.now();
      let rec = { app, ok: false };
      try {
        await page.goto('https://xn--888-vw3e05fxyzc07e.cn:9006/web/' + app + '/', SETTLE);
        const dom = await page.eval(`(() => {
          const hs = [...document.querySelectorAll('h1')];
          return {
            title: (document.title || '').trim(),
            h1: hs.length,
            h1Text: hs.map((h) => (h.textContent || '').trim().slice(0, 30)).slice(0, 6),
            bodyText: (document.body.innerText || '').trim().length,
            ready: document.readyState,
            buttons: document.querySelectorAll('button').length,
            csp: (window.__csp || []).slice(0, 5),
          };
        })()`);
        page.harvest();
        rec = {
          ...rec,
          ...dom,
          pageErrors: page.pageErrors.slice(err0, err0 + 3),
          consoleErrors: page.consoleErrors.slice(con0, con0 + 3),
          requests: page.requests.length - req0,
          elapsedMs: Date.now() - started,
        };
        rec.ok = !!rec.title && rec.h1 >= 1 && rec.bodyText > 20 &&
          rec.ready === 'complete' && rec.pageErrors.length === 0 && rec.csp.length === 0;
        if (!rec.ok) {
          rec.reason = [
            !rec.title && 'empty title',
            rec.h1 < 1 && 'no h1',
            rec.bodyText <= 20 && 'empty body',
            rec.ready !== 'complete' && ('readyState=' + rec.ready),
            rec.pageErrors.length && 'pageErrors',
            rec.csp.length && 'cspViolations',
          ].filter(Boolean).join(', ');
        }
      } catch (e) {
        rec.error = String(e && e.message || e).slice(0, 200);
        rec.elapsedMs = Date.now() - started;
      }
      results.push(rec);
      console.log('[%s] %s h1=%s body=%s %sms%s',
        rec.ok ? 'PASS' : 'FAIL', app, rec.h1, rec.bodyText, rec.elapsedMs,
        rec.reason ? ' — ' + rec.reason : (rec.error ? ' — ' + rec.error : ''));
    }
  } finally {
    try { await page.close(); } catch (e) {}
    try { await chrome.close(); } catch (e) {}
  }

  const failed = results.filter((r) => !r.ok);
  const summary = {
    generated_at: new Date().toISOString(),
    total: results.length,
    passed: results.length - failed.length,
    failed: failed.length,
    failed_apps: failed.map((r) => r.app),
    multi_h1: results.filter((r) => r.h1 > 1).map((r) => ({ app: r.app, h1: r.h1 })),
    csp_violations: results.filter((r) => (r.csp || []).length).map((r) => ({ app: r.app, csp: r.csp })),
    slowest: [...results].sort((a, b) => (b.elapsedMs || 0) - (a.elapsedMs || 0)).slice(0, 5)
      .map((r) => ({ app: r.app, ms: r.elapsedMs })),
  };
  fs.mkdirSync(path.dirname(OUT), { recursive: true });
  fs.writeFileSync(OUT, JSON.stringify({ summary, results }, null, 1));
  console.log('[summary] total=%d pass=%d fail=%d', summary.total, summary.passed, summary.failed);
  if (summary.failed_apps.length) console.log('[failed]', summary.failed_apps.join(', '));
  console.log('[report]', OUT);
  process.exit(summary.failed ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(2); });