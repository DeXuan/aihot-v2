const c = require('/opt/aihot-v2/_qa/cdp_util.js');
(async () => {
  const chrome = await c.launchChrome({ port: 9700, profile: '/opt/aihot-v2/_qa/_c_dbg_' + Date.now() });
  const t = await c.openTarget(chrome.port, 'about:blank');
  const page = await c.attach(chrome.port, t);
  await page.setViewport(1440, 900, 1, false);
  await page.goto('https://localhost:9006/web/', 4000);
  await new Promise(r => setTimeout(r, 1200));
  await page.eval(`document.documentElement.setAttribute('data-theme','light')`);
  await new Promise(r => setTimeout(r, 400));
  await page.eval(`(function(){var b=[].slice.call(document.querySelectorAll('.v2-seg-btn')).filter(x=>x.getAttribute('data-pane')==='cats')[0];if(b)b.click();})()`);
  await new Promise(r => setTimeout(r, 900));
  const r = await page.eval(`(function(){
    var el = document.querySelector('.v2-nav-cnt');
    if (!el) return 'no .v2-nav-cnt';
    var chain = [];
    var p = el;
    while (p && chain.length < 10) {
      var cs = getComputedStyle(p);
      chain.push({
        tag: p.tagName.toLowerCase() + (p.id?'#'+p.id:'') + (typeof p.className==='string'&&p.className?'.'+p.className.trim().split(/\\s+/).slice(0,2).join('.'):''),
        bgc: cs.backgroundColor,
        bgi: (cs.backgroundImage||'').slice(0,60),
        color: cs.color,
        disp: cs.display
      });
      p = p.parentElement;
    }
    return JSON.stringify({txt: el.textContent, chain: chain}, null, 1);
  })()`);
  process.stdout.write(r + "\n");
  await chrome.close();
})().catch(e => { process.stdout.write("ERR " + e.stack + "\n"); process.exit(1); });
