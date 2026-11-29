// chk_csp.js — 检查 coremark 页 CSP 头 + 直接 eval GRIDFIX 脚本文本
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
  const res = {};
  try {
    t = await cdp.open(ORIGIN + '/web/index.html', {
      port: 9907, profile: '/tmp/_csp_' + Date.now(),
      viewport: { width: 360, height: 900, deviceScaleFactor: 2 }, settleMs: 900,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });

    const resp = [];
    if (page.on) {
      page.on('Network.responseReceived', (p) => {
        try {
          if (p.response && p.response.url && p.response.url.indexOf('coremark') >= 0) {
            resp.push({ url: p.response.url, status: p.response.status, headers: p.response.headers });
          }
        } catch (e) {}
      });
    }
    try { await page.cdp('Network.enable', {}); } catch (e) { res.netFail = String(e.message); }

    await page.goto(ORIGIN + P, 2200);
    await new Promise(r => setTimeout(r, 1500));

    res.responses = resp.slice(0, 2);

    res.probe = await page.eval(`(function(){
      var out={};
      out.v2gf=!!window.__v2gf;
      out.docReady=document.readyState;
      out.innerW=window.innerWidth;
      // 找 gridfix script 元素并取出文本
      var ss=document.querySelectorAll('script');
      var el=null;
      for(var i=0;i<ss.length;i++){
        var txt=ss[i].textContent||'';
        if(txt.indexOf('v2gridfix')>=0){ el=ss[i]; break; }
      }
      if(!el) return {err:'no gridfix script element'};
      out.scriptLen=el.textContent.length;
      out.parentTag=el.parentElement?el.parentElement.tagName:'';
      // 直接执行一遍
      try{
        var fn=new Function(el.textContent);
        fn.call(window);
        out.manualRun=true;
      }catch(e){ out.manualErr=String(e&&e.message||e).slice(0,140); }
      out.v2gfAfter=!!window.__v2gf;
      out.marked=document.querySelectorAll('[data-v2gf="1"]').length;
      return out;
    })()`);
  } catch (e) { res.err = String(e && e.stack || e); }
  finally {
    try { if (t && t.close) await t.close(); } catch (e) {}
    fs.writeFileSync('/tmp/chk_csp.json', JSON.stringify(res, null, 1));
    console.log(JSON.stringify(res, null, 1).slice(0, 2400));
    process.exit(0);
  }
})();
