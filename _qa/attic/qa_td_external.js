// QA: token-dashboard.html 数据外置回归验证 v2
const c = require('/opt/aihot-v2/_qa/cdp_util.js');
(async () => {
  const chrome = await c.launchChrome({ port: 9934, profile: '/opt/aihot-v2/_qa/_c_td_' + Date.now() });
  const t = await c.openTarget(chrome.port, 'about:blank');
  const page = await c.attach(chrome.port, t);
  await page.setViewport(1440, 900, 1, false);
  await page.goto('https://localhost:9006/web/token-dashboard.html', 8000);
  await new Promise(r => setTimeout(r, 2500));
  const res = await page.eval(`(() => {
    const out = {};
    out.hasD = typeof window.D !== 'undefined' && !!window.D;
    out.gen = window.D ? (window.D.gen || '') : null;
    out.nsess = window.D && Array.isArray(window.D.sess) ? window.D.sess.length : -1;
    out.kpiCount = document.querySelectorAll('#kpis .kpi').length;
    out.heatCells = document.querySelectorAll('#heatCard .hcell').length;
    out.cardCount = document.querySelectorAll('.card').length;
    out.genAt = (document.querySelector('#genAt') || {}).textContent || '';
    out.title = document.title;
    out.jsErrs = (window.__errs || []).slice(0, 5);
    out.tot = (document.querySelector('#kpis .kpi .v') || {}).textContent || '';
    return JSON.stringify(out);
  })()`);
  console.log('RESULT:', res);
  await chrome.close();
})().catch(e => { console.log('ERR', e.stack); process.exit(1); });
