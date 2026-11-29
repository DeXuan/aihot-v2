const c = require('/opt/aihot-v2/_qa/cdp_util.js');
(async () => {
  const chrome = await c.launchChrome({ port: 9950, profile: '/opt/aihot-v2/_qa/_c_bm2_' + Date.now() });
  const t = await c.openTarget(chrome.port, 'about:blank');
  const page = await c.attach(chrome.port, t);
  await page.setViewport(1440, 900, 1, false);
  await page.goto('https://localhost:9006/web/bookmarks.html', 4000);
  await new Promise(r => setTimeout(r, 1200));
  await page.eval(`document.documentElement.setAttribute('data-theme','dark')`);
  await new Promise(r => setTimeout(r, 900));
  const r = await page.eval(`(function(){
    var b=document.getElementById('styleBtn');
    var cs=getComputedStyle(b);
    return JSON.stringify({theme:document.documentElement.getAttribute('data-theme'),
      color:cs.color, bg:cs.backgroundColor,
      attr:(b.getAttribute('style')||'').slice(0,200),
      wcag:b.getAttribute('data-wcag'), wcprev:b.getAttribute('data-wcprev'),
      outer:b.outerHTML.slice(0,260)}, null, 1);
  })()`);
  process.stdout.write(r + "\n");
  await chrome.close();
})().catch(e => { process.stdout.write("ERR " + e.stack + "\n"); process.exit(1); });
