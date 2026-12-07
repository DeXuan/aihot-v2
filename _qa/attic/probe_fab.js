const c = require('/opt/aihot-v2/_qa/cdp_util.js');
(async () => {
  const chrome = await c.launchChrome({ port: 9452, profile: '/opt/aihot-v2/_qa/_c_p6_' + Date.now() });
  const t = await c.openTarget(chrome.port, 'about:blank');
  const page = await c.attach(chrome.port, t);
  await page.setViewport(430, 932, 2, true);
  await page.goto('https://localhost:9006/web/token-dashboard.html', 5000);
  await new Promise(r => setTimeout(r, 3000));
  const r = await page.eval(`JSON.stringify({
    v2StyleFabInHTML: document.getElementById('v2-style-fab')!==null,
    queryStyleFab: document.querySelector('#v2-style-fab')!==null,
    allButtonsIds: [...document.querySelectorAll('button')].map(b=>b.id).filter(x=>x),
    styleBtnsAll: [...document.querySelectorAll('[data-v2-style-btn]')].length,
    v2StyleFabInStyleTags: [...document.querySelectorAll('style')].filter(s=>s.textContent.indexOf('#v2-style-fab')>=0).length,
    hasV5: [...document.querySelectorAll('style')].some(s=>s.textContent.indexOf('MOBILE_ADAPT_20261012v5')>=0)
  })`);
  process.stdout.write("RESULT " + r + "\n");
  await chrome.close();
})().catch(e => { process.stdout.write("ERR " + e.stack + "\n"); process.exit(1); });
