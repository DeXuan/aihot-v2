// chk_gf_run.js — 检查产物中 GRIDFIX 是否运行、标记情况、是否有 JS 报错
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const fs = require('fs');
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const PAGES = (process.env.PAGES || '').split(',').map(s => s.trim()).filter(Boolean);

(async () => {
  const out = [];
  let t = null;
  try {
    t = await cdp.open(ORIGIN + '/web/index.html', {
      port: 9901, profile: '/tmp/_gfr_' + Date.now(),
      viewport: { width: 360, height: 900, deviceScaleFactor: 2 }, settleMs: 1200,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    const errs = [];
    try {
      await page.cdp('Runtime.enable', {});
      page.cdp && page.on && page.on('Runtime.exceptionThrown', (p) => {
        errs.push(String(p && p.exceptionDetails && p.exceptionDetails.text).slice(0, 100));
      });
    } catch (e) {}

    for (const p of PAGES) {
      try {
        await page.goto(ORIGIN + p, 1800);
        await page.eval(`(function(){document.documentElement.setAttribute('data-theme','dark')})()`);
        await new Promise(r => setTimeout(r, 900));
        const d = await page.eval(`(function(){
          var de=document.documentElement, vw=de.clientWidth;
          var marked=document.querySelectorAll('[data-v2gf="1"]');
          var info=[];
          for(var i=0;i<Math.min(marked.length,6);i++){
            var m=marked[i], r=m.getBoundingClientRect();
            info.push({cls:(m.className||'').toString().slice(0,30), w:Math.round(r.width),
              gtc:getComputedStyle(m).gridTemplateColumns.slice(0,26)});
          }
          // 未标记但溢出的 grid
          var leak=[];
          var all=document.querySelectorAll('body *');
          for(var i=0;i<all.length;i++){
            var el=all[i],cs=getComputedStyle(el);
            if(cs.display==='none'||cs.visibility==='hidden'||cs.position==='fixed')continue;
            var r=el.getBoundingClientRect();
            if(r.width<=0||r.height<=0)continue;
            if(!(r.right>vw+2))continue;
            var e=el.parentElement,clip=false;
            while(e&&e!==document.body){var o=getComputedStyle(e).overflowX;
              if(o==='hidden'||o==='auto'||o==='scroll'){clip=true;break;}e=e.parentElement;}
            if(clip)continue;
            if(leak.length<5) leak.push({sel:el.tagName.toLowerCase()+(el.id?'#'+el.id:'')+
              ((el.className||'').toString().trim().split(/\\s+/)[0]?'.'+(el.className||'').toString().trim().split(/\\s+/)[0]:''),
              rt:Math.round(r.right), w:Math.round(r.width)});
          }
          return {v2gfFlag: !!window.__v2gf, markedCount: marked.length, info:info, leak:leak,
                  vw:vw, sw:de.scrollWidth};
        })()`);
        out.push({ p, ...d, errs: errs.slice(0, 3) });
      } catch (e) {
        out.push({ p, err: String(e && e.message || e).slice(0, 130) });
      }
    }
  } catch (e) { out.push({ fatal: String(e && e.stack || e) }); }
  finally {
    try { if (t && t.close) await t.close(); } catch (e) {}
    fs.writeFileSync('/tmp/chk_gf_run.json', JSON.stringify(out, null, 1));
    console.log('wrote /tmp/chk_gf_run.json');
    process.exit(0);
  }
})();
