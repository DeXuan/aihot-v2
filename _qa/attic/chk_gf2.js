// chk_gf2.js — 深查 coremark 页 GRIDFIX 未运行的原因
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
    t = await cdp.open(ORIGIN + P, {
      port: 9903, profile: '/tmp/_gf2c_' + Date.now(),
      viewport: { width: 360, height: 900, deviceScaleFactor: 2 }, settleMs: 2000,
    });
    const page = t.page;
    await page.cdp('Network.setCacheDisabled', { cacheDisabled: true });
    await new Promise(r => setTimeout(r, 1500));

    res.manual = await page.eval(`(function(){
      var out={};
      out.hasScriptTag = !!document.querySelector('script:not([src])');
      // 数一下有多少 <script> 含 v2gridfix
      var ss=document.querySelectorAll('script');
      var n=0;
      for(var i=0;i<ss.length;i++){ if((ss[i].textContent||'').indexOf('v2gridfix')>=0) n++; }
      out.gridfixScripts=n;
      out.v2gfFlag=!!window.__v2gf;
      // 用 innerWidth 判断（代码里用的是 window.innerWidth）
      out.innerWidth=window.innerWidth;
      out.documentElementClientWidth=document.documentElement.clientWidth;
      // 手动跑一遍相同逻辑看会不会标记
      var grids=[];
      function isGrid(el){var d=getComputedStyle(el).display;return d.indexOf('grid')===0&&d.indexOf('inline')<0;}
      (function walk(e){
        for(var i=0;i<e.children.length;i++){
          var c=e.children[i];
          if(c.tagName==='STYLE'||c.tagName==='SCRIPT'||c.tagName==='TEMPLATE') continue;
          if(isGrid(c)) grids.push(c);
          walk(c);
        }
      })(document.body);
      out.gridCount=grids.length;
      var detail=[];
      for(var g=0;g<grids.length;g++){
        var el=grids[g], cs=getComputedStyle(el);
        var gtc=cs.gridTemplateColumns;
        if(!gtc||gtc==='none') continue;
        var parts=gtc.split(/\\s+/).filter(Boolean);
        if(parts.length<=1) continue;
        var gr=el.getBoundingClientRect();
        var padR=parseFloat(cs.paddingRight)||0;
        var limit=gr.right-padR+2;
        var over=false, deepSeen=-1;
        (function scan(e,d){
          if(over||d>4) return;
          for(var i=0;i<e.children.length;i++){
            var ch=e.children[i];
            if(ch.tagName==='STYLE'||ch.tagName==='SCRIPT'||ch.tagName==='TEMPLATE') continue;
            var ccs=getComputedStyle(ch);
            if(ccs.display==='none'||ccs.visibility==='hidden'||ccs.position==='fixed') continue;
            var r=ch.getBoundingClientRect();
            if(r.width>0&&r.height>0&&r.right>limit){
              var anc=ch.parentElement, clipped=false;
              while(anc&&anc!==el){var o=getComputedStyle(anc).overflowX;
                if(o==='hidden'||o==='auto'||o==='scroll'){clipped=true;break;}anc=anc.parentElement;}
              if(!clipped){over=true;deepSeen=d;return;}
            }
            scan(ch,d+1); if(over)return;
          }
        })(el,0);
        if(over&&detail.length<6) detail.push({cls:(el.className||'').toString().slice(0,24),
          gtc:gtc.slice(0,24), w:Math.round(gr.width), limit:Math.round(limit), deep:deepSeen});
      }
      out.wouldMark=detail;
      return out;
    })()`);
  } catch (e) { res.err = String(e && e.stack || e); }
  finally {
    try { if (t && t.close) await t.close(); } catch (e) {}
    fs.writeFileSync('/tmp/chk_gf2.json', JSON.stringify(res, null, 1));
    console.log(JSON.stringify(res, null, 1));
    process.exit(0);
  }
})();
