const c = require('/opt/aihot-v2/_qa/cdp_util.js');
const fs = require('fs');
const PROBE = fs.readFileSync('/opt/aihot-v2/_qa/probe_contrast.js','utf8');
const PAGES = ['mp-20261014-d11-complete-guide.html','mp-20261014-affairs-complete-guide.html',
               'mp-20261014-ai-office-guide.html','mp-20261014-eldercare-guide.html'];
(async () => {
  for (const p of PAGES) {
    let chrome;
    try {
      chrome = await c.launchChrome({port: 9980+Math.floor(Math.random()*15), profile:'/opt/aihot-v2/_qa/_c_n_'+Date.now()});
      const t = await c.openTarget(chrome.port,'about:blank');
      const page = await c.attach(chrome.port,t);
      await page.setViewport(1440,900,1,false);
      await page.goto('https://localhost:9006/web/'+p, 4500);
      await new Promise(r=>setTimeout(r,1200));
      const out=[];
      for (const th of ['light','dark']) {
        await page.eval(`document.documentElement.setAttribute('data-theme','${th}')`);
        await new Promise(r=>setTimeout(r,700));
        const res = await page.eval(PROBE);
        const f = (res||[]).filter(x=>!x.pass);
        out.push(th+':'+f.length);
        if (f.length && th==='light') f.slice(0,3).forEach(x=>
          process.stdout.write('     '+x.ratio+' '+x.sel.slice(0,36)+' | '+JSON.stringify(x.txt)+'\n'));
      }
      process.stdout.write(p.replace('mp-20261014-','').replace('.html','')+' -> '+out.join(' / ')+'\n');
    } catch(e){ process.stdout.write(p+' ERR '+e.message+'\n'); }
    finally { if(chrome) await chrome.close(); }
  }
})().catch(e=>process.stdout.write('ERR '+e.stack+'\n'));
