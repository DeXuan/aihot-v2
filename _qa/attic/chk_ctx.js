// chk_ctx.js — 检查 v2gridfix script 元素是否处于「不执行」上下文
// <template> 内的 script 不会执行；type 非 JS 也不执行；parser 处于 escaped 状态同样不执行。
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
  const out = {};
  try {
    t = await cdp.open(ORIGIN + '/web/index.html', {
      port: 9911, profile: '/tmp/_ctx_' + Date.now(),
      viewport: { width: 360, height: 900, deviceScaleFactor: 2 }, settleMs: 900,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    await page.goto(ORIGIN + P, 2500);
    await new Promise(r => setTimeout(r, 1200));

    out.scan = await page.eval(`(function(){
      var ss=document.querySelectorAll('script');
      var res=[];
      for(var i=0;i<ss.length;i++){
        var el=ss[i], txt=el.textContent||'';
        if(txt.indexOf('v2gridfix')<0) continue;
        // 祖先链，找 template
        var anc=[], e=el.parentElement;
        while(e&&e!==document.documentElement){ anc.push(e.tagName+(e.id?'#'+e.id:'')+((e.className||'').toString().trim().split(/\\s+/)[0]?'.'+(e.className||'').toString().trim().split(/\\s+/)[0]:'')); e=e.parentElement; }
        res.push({ idx:i, type:el.type||'(none)', src:el.src||'', async:!!el.async,
                   len:txt.length, anc:anc.slice(0,6),
                   head: txt.slice(0,26) });
      }
      return res;
    })()`);

    // 检查所有 script 中是否有含 "<!--" 的（会让后续进入 escaped 状态）
    out.suspicious = await page.eval(`(function(){
      var ss=document.querySelectorAll('script'), hits=[];
      for(var i=0;i<ss.length;i++){
        var txt=ss[i].textContent||'';
        if(txt.indexOf('<!--')>=0) hits.push({i:i, head:txt.slice(0,60)});
      }
      return hits.slice(0,6);
    })()`);

    // 关键对照：页面里其它内联脚本是否执行成功？
    out.othersRan = await page.eval(`(function(){
      return {
        readInited: !!window.__v2ReadInited,      // READ 层设置
        darkRan: document.documentElement.getAttribute('data-theme')||'(none)',
        gridfix: !!window.__v2gf,
        title: document.title.slice(0,40)
      };
    })()`);
  } catch (e) { out.err = String(e && e.stack || e); }
  finally {
    try { if (t && t.close) await t.close(); } catch (e) {}
    fs.writeFileSync('/tmp/chk_ctx.json', JSON.stringify(out, null, 1));
    console.log(JSON.stringify(out, null, 1).slice(0, 2600));
    process.exit(0);
  }
})();
