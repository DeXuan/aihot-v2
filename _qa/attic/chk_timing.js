// chk_timing.js — 检查 GRIDFIX 脚本在 DOM 解析阶段的执行时序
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
      port: 9909, profile: '/tmp/_tm_' + Date.now(),
      viewport: { width: 360, height: 900, deviceScaleFactor: 2 }, settleMs: 900,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    // 在页面脚本前埋钩子，记录 __v2gf 何时被设置
    await page.goto(ORIGIN + P, 2500);
    await new Promise(r => setTimeout(r, 1200));

    // 检查脚本顺序：gridfix 出现在第几个 script，其后还有多少 script 元素
    out.order = await page.eval(`(function(){
      var ss=document.querySelectorAll('script');
      var gi=-1;
      for(var i=0;i<ss.length;i++){
        if((ss[i].textContent||'').indexOf('v2gridfix')>=0){ gi=i; break; }
      }
      return {total:ss.length, firstGridfixIdx:gi, after:gi<0?-1:ss.length-gi-1,
              docReady:document.readyState, v2gf:!!window.__v2gf};
    })()`);

    // 再检查：是否 darkfix 的 MutationObserver 触发后把标记清了？
    out.attrs = await page.eval(`(function(){
      return {marked:document.querySelectorAll('[data-v2gf]').length,
              v2gf:!!window.__v2gf,
              gridCount:(function(){
                var n=0;
                (function walk(e){for(var i=0;i<e.children.length;i++){var c=e.children[i];
                  if(c.tagName==='STYLE'||c.tagName==='SCRIPT'||c.tagName==='TEMPLATE')continue;
                  var d=getComputedStyle(c).display; if(d.indexOf('grid')===0&&d.indexOf('inline')<0)n++;
                  walk(c);};})(document.body);
                return n;
              })()};
    })()`);

    // 关键：手动 new Function 跑一遍后，看标记是否被清
    out.reRun = await page.eval(`(function(){
      window.__v2gf=false;
      var ss=document.querySelectorAll('script'), el=null;
      for(var i=0;i<ss.length;i++){ if((ss[i].textContent||'').indexOf('v2gridfix')>=0){el=ss[i];break;} }
      try{ new Function(el.textContent).call(window); }catch(e){ return {err:String(e.message).slice(0,120)}; }
      return {v2gf:!!window.__v2gf, marked:document.querySelectorAll('[data-v2gf="1"]').length};
    })()`);
  } catch (e) { out.err = String(e && e.stack || e); }
  finally {
    try { if (t && t.close) await t.close(); } catch (e) {}
    fs.writeFileSync('/tmp/chk_timing.json', JSON.stringify(out, null, 1));
    console.log(JSON.stringify(out, null, 1).slice(0, 2000));
    process.exit(0);
  }
})();
