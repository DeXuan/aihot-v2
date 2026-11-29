const c = require('/opt/aihot-v2/_qa/cdp_util.js');
(async () => {
  const chrome = await c.launchChrome({ port: 9900, profile: '/opt/aihot-v2/_qa/_c_bd_' + Date.now() });
  const t = await c.openTarget(chrome.port, 'about:blank');
  const page = await c.attach(chrome.port, t);
  await page.setViewport(1440, 900, 1, false);
  await page.goto('https://localhost:9006/web/ai-news-daily-20261013.html', 4500);
  await new Promise(r => setTimeout(r, 1200));
  const r = await page.eval(`(function(){
    var b=document.querySelector('.v2-pv-badge');
    if(!b) return 'no badge';
    var cs=getComputedStyle(b);
    var chain=[]; var p=b;
    while(p&&chain.length<6){var s=getComputedStyle(p);chain.push({tag:p.tagName.toLowerCase()+(p.id?'#'+p.id:'')+(typeof p.className==='string'&&p.className?'.'+p.className.trim().split(/\\s+/)[0]:''),bgc:s.backgroundColor,color:s.color});p=p.parentElement;}
    return JSON.stringify({inline:b.getAttribute('style'),computed:{bg:cs.backgroundColor,color:cs.color},chain:chain},null,1);
  })()`);
  process.stdout.write(r + "\n");
  await chrome.close();
})().catch(e => { process.stdout.write("ERR " + e.stack + "\n"); process.exit(1); });
