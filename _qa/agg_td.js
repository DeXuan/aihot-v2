const c = require('/opt/aihot-v2/_qa/cdp_util.js');
const fs = require('fs');
const PROBE = fs.readFileSync('/opt/aihot-v2/_qa/probe_contrast.js', 'utf8');
(async () => {
  const chrome = await c.launchChrome({ port: 9930, profile: '/opt/aihot-v2/_qa/_c_agg_' + Date.now() });
  const t = await c.openTarget(chrome.port, 'about:blank');
  const page = await c.attach(chrome.port, t);
  await page.setViewport(1440, 900, 1, false);
  await page.goto('https://localhost:9006/web/token-dashboard.html', 5000);
  await new Promise(r => setTimeout(r, 2000));
  await page.eval(`document.documentElement.setAttribute('data-theme','light')`);
  await new Promise(r => setTimeout(r, 700));
  const res = await page.eval(PROBE);
  const fails = res.filter(x => !x.pass);
  const agg = {};
  fails.forEach(f => {
    const k = f.fg + ' on ' + f.bg;
    if (!agg[k]) agg[k] = { n: 0, min: 99, sel: f.sel, fs: f.fs, need: f.need, txt: f.txt };
    agg[k].n++; agg[k].min = Math.min(agg[k].min, f.ratio);
  });
  process.stdout.write('total fails: ' + fails.length + ' / ' + res.length + '\n');
  Object.keys(agg).sort((a,b)=>agg[a].min-agg[b].min).forEach(k => {
    const a = agg[k];
    process.stdout.write('  ' + a.min.toFixed(2) + '(需' + a.need + ') x' + a.n + ' [' + a.fs + 'px] ' + k + ' | ' + a.sel.slice(0,40) + ' | ' + JSON.stringify(a.txt) + '\n');
  });
  await chrome.close();
})().catch(e => { process.stdout.write("ERR " + e.stack + "\n"); process.exit(1); });
