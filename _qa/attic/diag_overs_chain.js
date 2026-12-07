// diag_overs_chain.js — 对 overs 问题页深挖成因链
// 目标：给出「元素 → 祖先链」的 width/display/overflow/min-width/grid-template，
// 判断到底是 ① 固定宽度 ② 不可断长串 ③ flex/grid 子项未 min-width:0
const cdp = (() => {
  const cands = ['./cdp_util', '../tests/cdp_util', '../_qa/cdp_util'];
  for (const c of cands) { try { return require(c); } catch (e) {} }
  throw new Error('no cdp_util');
})();
const fs = require('fs');
const ORIGIN = process.env.AIHOT_ORIGIN || 'https://xn--888-vw3e05fxyzc07e.cn:9006';
const THEME = 'dark';
const W = 360;

const PAGES = (process.env.PAGES || '').split(',').map(s => s.trim()).filter(Boolean);

(async () => {
  const out = [];
  let t = null;
  try {
    t = await cdp.open(ORIGIN + '/web/index.html', {
      port: 9887, profile: '/tmp/_doc_' + Date.now(),
      viewport: { width: W, height: 900, deviceScaleFactor: 2 }, settleMs: 1200,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    await page.eval(`(function(){ try{ localStorage.setItem('aihot_theme_v3', ${JSON.stringify(THEME)}); }catch(e){} })()`);

    for (const p of PAGES) {
      try {
        await page.goto(ORIGIN + p, 1200);
        await page.eval(`(function(){
          document.documentElement.setAttribute('data-theme', ${JSON.stringify(THEME)});
        })()`);
        await new Promise(r => setTimeout(r, 300));
        const d = await page.eval(`(function(){
          var de = document.documentElement, vw = de.clientWidth;
          function sel(el){
            var s = el.tagName.toLowerCase();
            if (el.id) s += '#' + el.id;
            var cls = (el.className||'').toString().trim().split(/\\s+/).filter(Boolean).slice(0,2);
            if (cls.length) s += '.' + cls.join('.');
            return s;
          }
          function clipped(el){
            var e = el.parentElement;
            while (e && e !== document.body){
              var o = getComputedStyle(e).overflowX;
              if (o==='hidden'||o==='auto'||o==='scroll') return true;
              e = e.parentElement;
            }
            return false;
          }
          var res = [];
          var all = document.querySelectorAll('body *');
          for (var i=0;i<all.length;i++){
            var el = all[i], cs = getComputedStyle(el);
            if (cs.display==='none'||cs.visibility==='hidden'||cs.position==='fixed') continue;
            var r = el.getBoundingClientRect();
            if (r.width<=0||r.height<=0) continue;
            if (!(r.right > vw+2 || r.left < -2)) continue;
            if (clipped(el)) continue;
            if (res.length >= 4) break;
            // 祖先链（最多 5 层）
            var chain = [];
            var e2 = el;
            for (var k=0;k<5 && e2 && e2!==document.body;k++){
              var c2 = getComputedStyle(e2), r2 = e2.getBoundingClientRect();
              chain.push({
                s: sel(e2), w: Math.round(r2.width), right: Math.round(r2.right),
                disp: c2.display, ovx: c2.overflowX,
                minw: c2.minWidth, ws: c2.whiteSpace,
                gtc: c2.gridTemplateColumns ? c2.gridTemplateColumns.slice(0,40) : '',
                disp2: c2.flexDirection ? c2.flexDirection : ''
              });
              e2 = e2.parentElement;
            }
            res.push({
              s: sel(el), w: Math.round(r.width), right: Math.round(r.right),
              ws: cs.whiteSpace, minw: cs.minWidth, wStyle: cs.width,
              txt: (el.textContent||'').trim().slice(0,70),
              chain: chain
            });
          }
          return { vw: vw, sw: de.scrollWidth, items: res };
        })()`);
        out.push({ p: p, vw: d.vw, sw: d.sw, items: d.items });
      } catch (e) {
        out.push({ p: p, err: String(e && e.message || e).slice(0, 120) });
      }
    }
  } catch (e) {
    out.push({ fatal: String(e && e.stack || e) });
  } finally {
    try { if (t && t.close) await t.close(); } catch (e) {}
    fs.writeFileSync('/tmp/diag_overs.json', JSON.stringify(out, null, 1));
    console.log('wrote /tmp/diag_overs.json  pages=' + out.length);
    process.exit(0);
  }
})();
