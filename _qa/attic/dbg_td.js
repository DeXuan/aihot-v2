const c = require('/opt/aihot-v2/_qa/cdp_util.js');
(async () => {
  const chrome = await c.launchChrome({ port: 9920, profile: '/opt/aihot-v2/_qa/_c_td_' + Date.now() });
  const t = await c.openTarget(chrome.port, 'about:blank');
  const page = await c.attach(chrome.port, t);
  await page.setViewport(1440, 900, 1, false);
  await page.goto('https://localhost:9006/web/token-dashboard.html', 5000);
  await new Promise(r => setTimeout(r, 2000));
  for (const th of ['light','dark']) {
    await page.eval(`document.documentElement.setAttribute('data-theme','${th}')`);
    await new Promise(r => setTimeout(r, 700));
    const r = await page.eval(`(function(){
      var tx=document.querySelector('svg text');
      var body=document.body;
      var wrap=document.querySelector('.macos-window')||document.querySelector('.wrap');
      function info(e,n){if(!e)return null;var s=getComputedStyle(e);return {n:n,bgc:s.backgroundColor,bgi:(s.backgroundImage||'').slice(0,50),color:s.color}}
      return JSON.stringify({
        theme: document.documentElement.getAttribute('data-theme'),
        bodyCls: body.className,
        svgTextFill: tx?getComputedStyle(tx).fill:null,
        svgTextColor: tx?getComputedStyle(tx).color:null,
        chain:[info(body,'body'),info(wrap,'wrap'),info(tx?tx.parentElement:null,'svgparent')]
      });
    })()`);
    process.stdout.write(th + " => " + r + "\n");
  }
  await chrome.close();
})().catch(e => { process.stdout.write("ERR " + e.stack + "\n"); process.exit(1); });
