const c = require('/opt/aihot-v2/_qa/cdp_util.js');
(async () => {
  const chrome = await c.launchChrome({ port: 9910, profile: '/opt/aihot-v2/_qa/_c_bd2_' + Date.now() });
  const t = await c.openTarget(chrome.port, 'about:blank');
  const page = await c.attach(chrome.port, t);
  await page.setViewport(1440, 900, 1, false);
  await page.goto('https://localhost:9006/web/ai-news-daily-20261013.html', 4500);
  await new Promise(r => setTimeout(r, 800));
  const r = await page.eval(`(function(){
    var b=document.querySelector('.v2-pv-badge');
    if(!b) return 'no badge';
    var rules=[];
    for (var i=0;i<document.styleSheets.length;i++){
      var ss=document.styleSheets[i];
      var rs; try{rs=ss.cssRules}catch(e){continue}
      for (var j=0;j<rs.length;j++){
        var txt=rs[j].cssText||'';
        if (txt.indexOf('pv-badge')>=0) rules.push(txt.slice(0,300));
      }
    }
    return JSON.stringify({
      attr: b.getAttribute('style'),
      outerStart: b.outerHTML.slice(0,200),
      sw: navigator.serviceWorker ? navigator.serviceWorker.controller ? 'controlled' : 'none' : 'no-sw',
      rules: rules,
      theme: document.documentElement.getAttribute('data-theme')
    }, null, 1);
  })()`);
  process.stdout.write(r + "\n");
  await chrome.close();
})().catch(e => { process.stdout.write("ERR " + e.stack + "\n"); process.exit(1); });
