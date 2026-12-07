// chk_console.js — 抓取页面 console 错误，定位 GRIDFIX 未执行原因
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const fs = require('fs');
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const P = process.env.PAGE || '/web/mp-20261012-coremark-bench.html';

(async () => {
  let t = null;
  const log = [];
  try {
    t = await cdp.open(ORIGIN + '/web/index.html', {
      port: 9905, profile: '/tmp/_cc_' + Date.now(),
      viewport: { width: 360, height: 900, deviceScaleFactor: 2 }, settleMs: 800,
    });
    const page = t.page;
    // 尝试挂监听（cdp_util 可能不支持）
    try {
      await page.cdp('Runtime.enable', {});
      await page.cdp('Log.enable', {});
      if (page.on) {
        page.on('Runtime.consoleAPICalled', (p) => {
          try { log.push('CONSOLE ' + (p.type || '') + ' ' + JSON.stringify(p.args && p.args.map(a => a.value || a.description).slice(0, 3))); } catch (e) {}
        });
        page.on('Runtime.exceptionThrown', (p) => {
          try { log.push('EXCEPTION ' + (p.exceptionDetails && p.exceptionDetails.text) + ' | ' + (p.exceptionDetails && p.exceptionDetails.exception && p.exceptionDetails.exception.description || '').slice(0, 160)); } catch (e) {}
        });
        page.on('Log.entryAdded', (p) => {
          try { log.push('LOG ' + (p.entry && p.entry.level) + ' ' + (p.entry && p.entry.text || '').slice(0, 160)); } catch (e) {}
        });
      }
    } catch (e) { log.push('LISTEN FAIL ' + e.message); }

    await page.goto(ORIGIN + P, 2200);
    await new Promise(r => setTimeout(r, 1800));

    const st = await page.eval(`(function(){
      var ss=document.querySelectorAll('script');
      var idx=[];
      for(var i=0;i<ss.length;i++){
        var t=ss[i].textContent||'';
        if(t.indexOf('v2gridfix')>=0) idx.push(i);
      }
      return {total:ss.length, gridfixIdx:idx, v2gf:!!window.__v2gf,
              hasDark: !!document.querySelector('script'),
              inlineBlocked: false};
    })()`);
    fs.writeFileSync('/tmp/chk_console.json', JSON.stringify({ st, log }, null, 1));
    console.log('state:', JSON.stringify(st));
    console.log('--- log entries:', log.length);
    log.slice(0, 25).forEach(x => console.log('  ' + x));
  } catch (e) {
    console.log('FATAL', e && e.stack || e);
  } finally {
    try { if (t && t.close) await t.close(); } catch (e) {}
    process.exit(0);
  }
})();
