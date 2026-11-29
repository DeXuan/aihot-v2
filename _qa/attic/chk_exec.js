// chk_exec.js — 用原始 HTML 文本判断注入层脚本是否真的不被浏览器执行
// 方法：对比「页面加载后 window 上的标志」与「新增一个同形态脚本是否执行」，
// 并检查是否有 parser 提前进入 escaped 状态（`<!--` 未配对会让后续脚本被跳过）。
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
      port: 9913, profile: '/tmp/_ex_' + Date.now(),
      viewport: { width: 360, height: 900, deviceScaleFactor: 2 }, settleMs: 900,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });

    // 用原始 HTML 抓取（绕过 DOM 解析），数 <!-- 出现次数
    const raw = await page.eval(`(async function(){
      var r = await fetch(${JSON.stringify(P)}, {cache:'no-store'});
      var txt = await r.text();
      return { len: txt.length,
               htmlCommentOpen: (txt.match(/<!--/g)||[]).length,
               htmlCommentClose: (txt.match(/-->/g)||[]).length,
               scriptOpen: (txt.match(/<script/g)||[]).length,
               scriptClose: (txt.match(/<\\/script>/g)||[]).length,
               gridfix: (txt.match(/v2gridfix/g)||[]).length,
               head: txt.slice(0, 160) };
    })()`);
    out.raw = raw;

    // 加载页面并检查
    await page.goto(ORIGIN + P, 2500);
    await new Promise(r => setTimeout(r, 1500));
    out.runtime = await page.eval(`(function(){
      return {v2gf:!!window.__v2gf, readInited:!!window.__v2ReadInited,
              marked:document.querySelectorAll('[data-v2gf="1"]').length};
    })()`);

    // 注入一个同形态的新脚本，看是否执行（判断是否整体 script 被 block）
    out.injectionTest = await page.eval(`(function(){
      try{
        var s=document.createElement('script');
        s.textContent='window.__probeOK=1;';
        document.body.appendChild(s);
        return {ok:!!window.__probeOK};
      }catch(e){return {err:String(e.message).slice(0,120)};}
    })()`);
  } catch (e) { out.err = String(e && e.stack || e); }
  finally {
    try { if (t && t.close) await t.close(); } catch (e) {}
    fs.writeFileSync('/tmp/chk_exec.json', JSON.stringify(out, null, 1));
    console.log(JSON.stringify(out, null, 1).slice(0, 2200));
    process.exit(0);
  }
})();
