const c = require('/opt/aihot-v2/_qa/cdp_util.js');
(async () => {
  const chrome = await c.launchChrome({ port: 9940, profile: '/opt/aihot-v2/_qa/_c_bm_' + Date.now() });
  const t = await c.openTarget(chrome.port, 'about:blank');
  const page = await c.attach(chrome.port, t);
  await page.setViewport(1440, 900, 1, false);
  await page.goto('https://localhost:9006/web/bookmarks.html', 4000);
  await new Promise(r => setTimeout(r, 1200));
  const r = await page.eval(`(function(){
    var b=document.getElementById('styleBtn');
    if(!b) return 'no styleBtn';
    var cs=getComputedStyle(b);
    var links=[].slice.call(document.querySelectorAll('link[rel=stylesheet]')).map(l=>l.getAttribute('href'));
    var sheets=[].slice.call(document.styleSheets).map(s=>s.href||'inline');
    var v2ink=getComputedStyle(document.documentElement).getPropertyValue('--v2-ink');
    var ink=getComputedStyle(document.documentElement).getPropertyValue('--ink');
    return JSON.stringify({theme:document.documentElement.getAttribute('data-theme'),
      color:cs.color, bg:cs.backgroundColor, v2ink:v2ink, ink:ink, links:links, sheets:sheets,
      hasWcag: document.querySelector('[data-wcag]')!==null}, null, 1);
  })()`);
  process.stdout.write(r + "\n");
  await chrome.close();
})().catch(e => { process.stdout.write("ERR " + e.stack + "\n"); process.exit(1); });
